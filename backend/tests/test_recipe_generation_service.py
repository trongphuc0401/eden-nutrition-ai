from __future__ import annotations

import unittest
from unittest.mock import patch

from app.config import settings
from app.schemas.report_schema import RecipeProposal
from app.services.recipe_generation_service import (
    RecipeGenerationError,
    blocked_ingredient_ids,
    generate_recipe_proposal,
    validate_proposal,
)
from app.services.report_data_service import resolve_ingredients


PROFILE = {
    "age": 32,
    "gender": "Nữ",
    "height_cm": 165,
    "weight_kg": 75,
    "goal": "overweight_obesity_weight_management",
    "allergies": [],
    "disliked_ingredients": [],
    "medical_notes": "",
    "health_restriction_status": "no",
}


class RecipeGenerationTests(unittest.TestCase):
    def test_mock_mode_is_explicit_in_metadata(self) -> None:
        selected, _ = resolve_ingredients(["cam", "yen-mach"])
        with patch.object(settings, "report_recipe_mode", "mock"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE,
                selected=selected,
                servings=1,
                user_prompt="ít ngọt",
                allow_suggestions=True,
                rejected_ids=[],
            )
        self.assertEqual(proposal.ai_provider, "mock")
        self.assertEqual(metadata["mode"], "mock")

    def test_zai_mode_without_key_fails_instead_of_falling_back(self) -> None:
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", None):
            with self.assertRaises(RecipeGenerationError):
                generate_recipe_proposal(
                    profile=PROFILE,
                    selected=selected,
                    servings=1,
                    user_prompt="",
                    allow_suggestions=False,
                    rejected_ids=[],
                )

    def test_validator_rejects_allergen_and_unknown_catalog_id(self) -> None:
        profile = {**PROFILE, "allergies": ["Đậu nành"]}
        proposal = RecipeProposal.model_validate(
            {
                "title": "Test",
                "ingredients": [
                    {"ingredient_id": "sua-dau-nanh", "amount": 200, "unit": "ml", "reason": "nền"},
                    {"ingredient_id": "tu-tao", "amount": 100, "unit": "g", "reason": "test"},
                ],
                "suggested_ingredient_ids": ["tu-tao"],
                "steps": ["Một", "Hai", "Ba"],
                "prep_minutes": 5,
                "rationale": "Test validator",
                "ai_provider": "test",
                "ai_model": "test",
                "prompt_version": "test",
            }
        )
        errors = validate_proposal(proposal, profile, {"sua-dau-nanh"}, True)
        self.assertTrue(any("bị chặn" in error for error in errors))
        self.assertTrue(any("catalog" in error for error in errors))

    def test_allergen_alias_maps_to_catalog_id(self) -> None:
        self.assertIn("sua-dau-nanh", blocked_ingredient_ids({**PROFILE, "allergies": ["soy"]}))

    def test_validator_rejects_step_that_mentions_unlisted_ingredient_or_amount(self) -> None:
        proposal = RecipeProposal.model_validate(
            {
                "title": "Test",
                "ingredients": [{"ingredient_id": "cam", "amount": 100, "unit": "g", "reason": "trái cây"}],
                "steps": ["Rửa cam.", "Thêm 50 g yến mạch.", "Xay đến khi mịn."],
                "prep_minutes": 5,
                "rationale": "Test validator",
                "ai_provider": "test",
                "ai_model": "test",
                "prompt_version": "test",
            }
        )
        errors = validate_proposal(proposal, PROFILE, {"cam"}, False)
        self.assertTrue(any("ngoài công thức" in error for error in errors))
        self.assertTrue(any("định lượng" in error for error in errors))

    @patch("app.services.recipe_generation_service._call_zai")
    def test_schema_error_is_repaired_within_limit(self, call_zai) -> None:
        call_zai.side_effect = [
            ({"title": "Thiếu dữ liệu"}, {}, "glm-4.7-flash"),
            (
                {
                    "title": "Sinh tố cam",
                    "ingredients": [{"ingredient_id": "cam", "amount": 120, "unit": "g", "reason": "trái cây"}],
                    "suggested_ingredient_ids": [],
                    "steps": ["Rửa cam.", "Cho cam vào máy.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 5,
                    "rationale": "Công thức đơn giản.",
                },
                {"total_tokens": 100},
                "glm-4.5-flash",
            ),
        ]
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE,
                selected=selected,
                servings=1,
                user_prompt="",
                allow_suggestions=False,
                rejected_ids=[],
            )
        self.assertEqual(proposal.repair_count, 1)
        self.assertEqual(metadata["repairs"], 1)
        self.assertEqual(proposal.ai_model, "glm-4.5-flash")

    def test_rate_limited_model_falls_back_to_next_free_model(self) -> None:
        import io
        import json as jsonlib
        import time as timelib
        from urllib.error import HTTPError

        from app.services.recipe_generation_service import _call_zai

        calls: list[str] = []

        from app.services.llm_http import LLMHTTPError

        def fake_post(**kwargs):
            model = kwargs["payload"]["model"]
            calls.append(model)
            if model == "glm-4.7-flash":
                raise LLMHTTPError(429, "HTTP 429")
            return {"choices": [{"message": {"content": '{"title": "ok"}'}}], "usage": {}}

        with patch.object(settings, "zai_api_key", "test-key"), patch.object(settings, "zai_model", "glm-4.7-flash"), \
                patch("app.services.recipe_generation_service.post_chat_completion", side_effect=fake_post):
            payload, _, model = _call_zai("prompt", timelib.monotonic() + 30)
        self.assertEqual(payload, {"title": "ok"})
        self.assertEqual(model, "glm-4.5-flash")
        self.assertEqual(calls, ["glm-4.7-flash", "glm-4.5-flash"])


if __name__ == "__main__":
    unittest.main()


class SuggestedIngredientBookkeepingTests(unittest.TestCase):
    @patch("app.services.recipe_generation_service._call_zai")
    def test_unlisted_extra_ingredients_are_filled_in_not_rejected(self, call_zai) -> None:
        call_zai.return_value = (
            {
                "title": "Sinh tố cam ổi",
                "ingredients": [
                    {"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "đã chọn"},
                    {"ingredient_id": "chuoi-tay", "amount": 80, "unit": "g", "reason": "tạo độ sánh"},
                ],
                "suggested_ingredient_ids": [],
                "steps": ["Rửa nguyên liệu.", "Cho vào máy xay.", "Xay mịn và dùng ngay."],
                "prep_minutes": 5,
                "rationale": "Thêm chuối cho mịn.",
            },
            {},
            "glm-4.5-flash",
        )
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE, selected=selected, servings=1, user_prompt="", allow_suggestions=True, rejected_ids=[],
            )
        self.assertEqual(proposal.suggested_ingredient_ids, ["chuoi-tay"])
        self.assertEqual(metadata["repairs"], 0)

    def test_more_than_four_extra_ingredients_is_an_error(self) -> None:
        extras = ["chuoi-tay", "buoi", "ca-rot", "dao", "dau-tay"]
        proposal = RecipeProposal.model_validate({
            "title": "Quá nhiều",
            "ingredients": [{"ingredient_id": i, "amount": 50, "unit": "g", "reason": "x"} for i in ["cam", *extras]],
            "suggested_ingredient_ids": [],
            "steps": ["Rửa nguyên liệu.", "Cho vào máy xay.", "Xay mịn và dùng ngay."],
            "prep_minutes": 5,
            "rationale": "x",
            "ai_provider": "zai",
            "ai_model": "glm-4.5-flash",
            "prompt_version": "test",
        })
        from app.services.recipe_generation_service import _sync_suggestions
        errors = validate_proposal(_sync_suggestions(proposal, {"cam"}), PROFILE, {"cam"}, True)
        self.assertTrue(any("tối đa 4" in error for error in errors))


class AiTextNumberTests(unittest.TestCase):
    def test_sentences_with_model_written_nutrition_numbers_are_dropped(self) -> None:
        from app.services.recipe_generation_service import _without_ai_numbers

        text = "Giàu chất xơ từ ổi và hạt chia. Phù hợp nhu cầu khoảng 200 kcal cho một ly. Cung cấp 5g chất xơ. Xay 1-2 phút."
        self.assertEqual(_without_ai_numbers(text, "FB"), "Giàu chất xơ từ ổi và hạt chia. Xay 1-2 phút.")
        self.assertEqual(_without_ai_numbers("Khoảng 10-15% nhu cầu.", "FB"), "FB")
        self.assertEqual(_without_ai_numbers("Ít calo, nhiều vitamin C.", "FB"), "Ít calo, nhiều vitamin C.")

    @patch("app.services.recipe_generation_service._call_zai")
    def test_returned_proposal_has_no_ai_nutrition_numbers(self, call_zai) -> None:
        call_zai.return_value = (
            {
                "title": "Sinh tố cam",
                "ingredients": [{"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "Cung cấp 50 mg vitamin C."}],
                "suggested_ingredient_ids": [],
                "steps": ["Rửa cam.", "Cho cam vào máy.", "Xay mịn và dùng ngay."],
                "prep_minutes": 5,
                "rationale": "Ly này khoảng 200 kcal.",
            },
            {},
            "glm-4.5-flash",
        )
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, _ = generate_recipe_proposal(
                profile=PROFILE, selected=selected, servings=1, user_prompt="", allow_suggestions=False, rejected_ids=[],
            )
        self.assertNotIn("kcal", proposal.rationale)
        self.assertNotIn("mg", proposal.ingredients[0].reason)


class OpenAIReportModelTests(unittest.TestCase):
    def test_zai_fallback_list_never_includes_openai_models(self) -> None:
        from app.services.recipe_generation_service import _models_to_try

        models = _models_to_try()
        self.assertNotIn("gpt-6-luna", models)
        self.assertNotIn("gpt-6-sol", models)

    def test_openai_model_without_key_fails_explicitly(self) -> None:
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "openai_api_key", None):
            with self.assertRaises(RecipeGenerationError) as ctx:
                generate_recipe_proposal(
                    profile=PROFILE,
                    selected=selected,
                    servings=1,
                    user_prompt="",
                    allow_suggestions=False,
                    rejected_ids=[],
                    model="gpt-6-luna",
                )
        self.assertIn("OPENAI_API_KEY", str(ctx.exception))

    def test_openai_luna_and_sol_call_openai_endpoint(self) -> None:
        import io
        import json as jsonlib

        selected, _ = resolve_ingredients(["cam"])
        captured: list[tuple[str, dict]] = []

        def fake_post(**kwargs):
            captured.append((f"{kwargs['base_url']}/chat/completions", kwargs["payload"]))
            content = jsonlib.dumps(
                {
                    "title": "Sinh tố cam tươi",
                    "ingredients": [{"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "giàu chất xơ"}],
                    "suggested_ingredient_ids": [],
                    "steps": ["Rửa cam.", "Cho cam vào máy xay.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 5,
                    "rationale": "Phù hợp cho bữa phụ nhẹ.",
                },
                ensure_ascii=False,
            )
            return {"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 50}}

        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "openai_api_key", "sk-test"), \
                patch("app.services.recipe_generation_service.post_chat_completion", side_effect=fake_post):
            for model_id in ("gpt-6-luna", "gpt-6-sol"):
                proposal, metadata = generate_recipe_proposal(
                    profile=PROFILE,
                    selected=selected,
                    servings=1,
                    user_prompt="ít ngọt",
                    allow_suggestions=False,
                    rejected_ids=[],
                    model=model_id,
                )
                self.assertEqual(proposal.ai_provider, "openai")
                self.assertEqual(proposal.ai_model, model_id)
                self.assertEqual(metadata["mode"], "openai")

        self.assertEqual(len(captured), 2)
        for idx, model_id in enumerate(("gpt-6-luna", "gpt-6-sol")):
            url, body = captured[idx]
            self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
            self.assertEqual(body["model"], model_id)
            self.assertEqual(body["reasoning_effort"], "none")
            self.assertNotIn("thinking", body)

    def test_report_models_endpoint_lists_luna_and_sol(self) -> None:
        from fastapi.testclient import TestClient
        from app.api.auth_routes import require_user
        from app.main import app

        app.dependency_overrides[require_user] = lambda: {"id": "report-user", "email": None}
        try:
            res = TestClient(app).get("/v1/reports/models")
            self.assertEqual(res.status_code, 200)
            ids = [m["id"] for m in res.json()["models"]]
            self.assertIn("gpt-6-luna", ids)
            self.assertIn("gpt-6-sol", ids)
        finally:
            app.dependency_overrides.clear()


class MechanicalRepairTests(unittest.TestCase):
    @patch("app.services.recipe_generation_service._call_zai")
    def test_bookkeeping_slips_are_fixed_without_another_model_call(self, call_zai) -> None:
        call_zai.return_value = (
            {
                "title": "Sinh tố cam",
                "ingredients": [
                    {"ingredient_id": "cam", "amount": "150g", "unit": "gram", "reason": "trái cây"},
                    {"ingredient_id": "cam", "amount": 50, "unit": "g", "reason": "lặp"},
                    {"ingredient_id": "tu-tao", "amount": 100, "unit": "g", "reason": "không có"},
                ],
                "suggested_ingredient_ids": None,
                "steps": ["Rửa cam.", "Cho 200 g cam vào máy.", "Xay mịn.", "Dùng ngay."],
                "prep_minutes": 5,
                "rationale": "Đơn giản.",
            },
            {},
            "glm-4.7-flash",
        )
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE, selected=selected, servings=1, user_prompt="", allow_suggestions=False, rejected_ids=[],
            )
        self.assertEqual(call_zai.call_count, 1)
        self.assertEqual(metadata["repairs"], 0)
        self.assertEqual([item.ingredient_id for item in proposal.ingredients], ["cam"])
        self.assertEqual(proposal.ingredients[0].amount, 200)
        self.assertNotRegex(" ".join(proposal.steps), r"\d+\s*g\b")

    @patch("app.services.recipe_generation_service._call_zai")
    def test_steps_naming_other_ingredients_fall_back_to_generic_steps(self, call_zai) -> None:
        call_zai.return_value = (
            {
                "title": "Sinh tố cam",
                "ingredients": [{"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "trái cây"}],
                "steps": ["Rửa cam.", "Thêm yến mạch cho sánh.", "Xay mịn."],
                "prep_minutes": 5,
                "rationale": "Đơn giản.",
            },
            {},
            "glm-4.7-flash",
        )
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE, selected=selected, servings=1, user_prompt="", allow_suggestions=False, rejected_ids=[],
            )
        self.assertTrue(metadata.get("generic_steps"))
        self.assertNotIn("yến mạch", " ".join(proposal.steps))

    @patch("app.services.recipe_generation_service._call_zai")
    def test_final_error_names_the_failed_checks(self, call_zai) -> None:
        call_zai.return_value = ({"title": "x"}, {}, "glm-4.7-flash")
        selected, _ = resolve_ingredients(["cam"])
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            with self.assertRaisesRegex(RecipeGenerationError, "ingredients"):
                generate_recipe_proposal(
                    profile=PROFILE, selected=selected, servings=1, user_prompt="", allow_suggestions=False, rejected_ids=[],
                )

    def test_mock_proposal_auto_recommends_when_selected_is_empty(self) -> None:
        from app.services.recipe_generation_service import recommend_ingredients

        recs = recommend_ingredients({**PROFILE, "allergies": ["Đậu nành"], "disliked_ingredients": ["Chuối tây"]}, limit=3)
        self.assertGreaterEqual(len(recs), 2)
        rec_ids = {item["ingredient_id"] for item in recs}
        self.assertNotIn("sua-dau-nanh", rec_ids)
        self.assertNotIn("chuoi-tay", rec_ids)
        with patch.object(settings, "report_recipe_mode", "mock"):
            proposal, _ = generate_recipe_proposal(
                profile=PROFILE, selected=[], servings=1, user_prompt="", allow_suggestions=True, rejected_ids=[],
            )
        self.assertGreaterEqual(len(proposal.ingredients), 2)
        self.assertEqual(set(proposal.suggested_ingredient_ids), {item.ingredient_id for item in proposal.ingredients})

    def test_prompt_includes_per_100g_facts_and_thresholds(self) -> None:
        from app.services.recipe_generation_service import _prompt, _threshold_summary
        from app.services.personalization_service import energy_plan

        selected, _ = resolve_ingredients(["cam"])
        prompt_text = _prompt(PROFILE, selected, 1, "Ít đường", True, [], None)
        self.assertIn("per_100g", prompt_text)
        self.assertIn("carb_g", prompt_text)
        self.assertIn("sodium_mg", prompt_text)
        self.assertIn("Ngưỡng dinh dưỡng mục tiêu mỗi khẩu phần", prompt_text)
        summary = {row["nutrient"]: row for row in _threshold_summary(energy_plan(PROFILE))}
        self.assertIn("fat", summary)
        self.assertIn("carbohydrate", summary)
        self.assertGreaterEqual(summary["protein"]["min"], 10)
        self.assertGreaterEqual(summary["fiber"]["min"], 5)

    @patch("app.services.recipe_generation_service._call_zai")
    def test_auto_selected_unbalanced_recipe_triggers_nutrition_repair(self, call_zai) -> None:
        call_zai.side_effect = [
            (
                {
                    "title": "Sinh tố quá béo thiếu đạm",
                    "ingredients": [
                        {"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "trái cây"},
                        {"ingredient_id": "hat-chia", "amount": 50, "unit": "g", "reason": "chất xơ"},
                    ],
                    "suggested_ingredient_ids": ["cam", "hat-chia"],
                    "steps": ["Rửa cam.", "Cho nguyên liệu vào máy.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 5,
                    "rationale": "Giàu chất xơ.",
                },
                {},
                "glm-4.7-flash",
            ),
            (
                {
                    "title": "Sinh tố cân bằng",
                    "ingredients": [
                        {"ingredient_id": "cam", "amount": 120, "unit": "g", "reason": "trái cây"},
                        {"ingredient_id": "sua-dau-nanh", "amount": 250, "unit": "g", "reason": "giàu đạm"},
                        {"ingredient_id": "yen-mach", "amount": 20, "unit": "g", "reason": "tạo sánh"},
                        {"ingredient_id": "hat-chia", "amount": 10, "unit": "g", "reason": "chất xơ"},
                    ],
                    "suggested_ingredient_ids": ["cam", "sua-dau-nanh", "yen-mach", "hat-chia"],
                    "steps": ["Rửa cam.", "Cho nguyên liệu vào máy.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 5,
                    "rationale": "Cân bằng đạm và chất xơ.",
                },
                {},
                "glm-4.7-flash",
            ),
        ]
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE,
                selected=[],
                servings=1,
                user_prompt="bữa phụ giảm cân",
                allow_suggestions=True,
                rejected_ids=[],
            )
        self.assertEqual(call_zai.call_count, 2)
        self.assertEqual(metadata["repairs"], 1)
        self.assertIn("sua-dau-nanh", [item.ingredient_id for item in proposal.ingredients])

    def test_validator_rejects_dropping_selected_out_of_season_ingredients(self) -> None:
        proposal = RecipeProposal.model_validate(
            {
                "title": "Sinh tố tự đổi nguyên liệu",
                "ingredients": [
                    {"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "đúng mùa"},
                    {"ingredient_id": "sua-dau-nanh", "amount": 100, "unit": "g", "reason": "nền"},
                ],
                "suggested_ingredient_ids": ["cam", "sua-dau-nanh"],
                "steps": ["Rửa cam.", "Cho nguyên liệu vào máy.", "Xay mịn và dùng ngay."],
                "prep_minutes": 5,
                "rationale": "Đổi sang nguyên liệu khác.",
                "ai_provider": "zai",
                "ai_model": "glm-4.5-flash",
                "prompt_version": "test",
            }
        )
        errors = validate_proposal(proposal, PROFILE, {"chom-chom", "dau-da"}, True)
        self.assertTrue(any("giữ lại toàn bộ nguyên liệu người dùng đã chọn" in error for error in errors))
        self.assertTrue(any("chom-chom" in error and "dau-da" in error for error in errors))

    @patch("app.services.recipe_generation_service._call_zai")
    def test_prompt_and_repair_preserve_selected_ingredients_even_out_of_season(self, call_zai) -> None:
        from app.services.recipe_generation_service import _prompt

        selected, _ = resolve_ingredients(["chom-chom", "dau-da"])
        prompt_text = _prompt(PROFILE, selected, 1, "", False, [], None)
        self.assertIn("trái mùa", prompt_text)
        self.assertIn("Không được thêm bất kỳ nguyên liệu nào ngoài 'Nguyên liệu đã chọn'", prompt_text)

        call_zai.side_effect = [
            (
                {
                    "title": "Sinh tố thay thế",
                    "ingredients": [{"ingredient_id": "cam", "amount": 150, "unit": "g", "reason": "đúng mùa"}],
                    "suggested_ingredient_ids": ["cam"],
                    "steps": ["Rửa cam.", "Cho vào máy.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 5,
                    "rationale": "Thử thay thế.",
                },
                {},
                "glm-4.5-flash",
            ),
            (
                {
                    "title": "Sinh tố chôm chôm dâu da",
                    "ingredients": [
                        {"ingredient_id": "chom-chom", "amount": 80, "unit": "g", "reason": "nguyên liệu đã chọn"},
                        {"ingredient_id": "dau-da", "amount": 80, "unit": "g", "reason": "nguyên liệu đã chọn"},
                    ],
                    "suggested_ingredient_ids": [],
                    "steps": ["Rửa sạch nguyên liệu.", "Cho chôm chôm và dâu da vào máy.", "Xay mịn và dùng ngay."],
                    "prep_minutes": 6,
                    "rationale": "Giữ đúng nguyên liệu đã chọn.",
                },
                {},
                "glm-4.5-flash",
            ),
        ]
        with patch.object(settings, "report_recipe_mode", "zai"), patch.object(settings, "zai_api_key", "test-key"):
            proposal, metadata = generate_recipe_proposal(
                profile=PROFILE,
                selected=selected,
                servings=1,
                user_prompt="",
                allow_suggestions=False,
                rejected_ids=[],
            )
        self.assertEqual(call_zai.call_count, 2)
        self.assertEqual(metadata["repairs"], 1)
        self.assertEqual([item.ingredient_id for item in proposal.ingredients], ["chom-chom", "dau-da"])
        self.assertEqual(proposal.suggested_ingredient_ids, [])
