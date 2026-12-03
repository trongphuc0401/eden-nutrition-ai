from __future__ import annotations

import unittest
import uuid
from unittest.mock import patch

from app.agents.report_graph import adjust_recipe_amounts, report_graph
from app.schemas.report_schema import RecipeProposal
from app.services.recipe_optimizer import MAX_AMOUNT, amount_bounds, is_dense, optimize_amounts
from app.services.report_calculation_service import calculate_nutrition
from app.services.report_data_service import resolve_ingredients


# Research-scope rules (Supabase shape): both bases and every comparator the calculator supports.
RESEARCH_THRESHOLDS = [
    {"nutrient": "calories", "label": "Năng lượng", "unit": "kcal", "minimum": 110, "maximum": 300, "comparator": "between"},
    {"nutrient": "fiber", "label": "Chất xơ", "unit": "g", "minimum": 8, "maximum": None, "comparator": "gt"},
    {"nutrient": "sugar", "label": "Đường tổng", "unit": "g", "minimum": None, "maximum": 25, "comparator": "lte"},
    {"nutrient": "fat", "label": "Chất béo", "unit": "%E", "minimum": 6, "maximum": 15,
     "comparator": "between", "basis": "percent_energy"},
]


def recipe(amounts: dict[str, float], servings: int = 1) -> dict:
    resolved, _ = resolve_ingredients(list(amounts))
    return {
        "title": "Test",
        "servings": servings,
        "ingredients": [{**item, "amount": amounts[item["ingredient_id"]], "unit": "g"} for item in resolved],
    }


def statuses(calculation: dict) -> dict[str, str]:
    return {item["nutrient"]: item["status"] for item in calculation["thresholds"]}


class RecipeOptimizerTests(unittest.TestCase):
    def test_low_calorie_low_fiber_recipe_is_adjusted_to_pass(self) -> None:
        draft = recipe({"cam": 40, "yen-mach": 10})
        with patch("app.services.report_calculation_service.load_thresholds", return_value=RESEARCH_THRESHOLDS):
            before = calculate_nutrition(draft)
            self.assertEqual(statuses(before)["Năng lượng"], "review")
            self.assertEqual(statuses(before)["Chất xơ"], "review")
            result = optimize_amounts(draft, RESEARCH_THRESHOLDS)
            self.assertEqual(result["status"], "improved")
            adjusted = {**draft, "ingredients": [
                {**item, "amount": amount} for item, amount in zip(draft["ingredients"], result["amounts"])
            ]}
            after = calculate_nutrition(adjusted)
        self.assertTrue(all(status == "pass" for status in statuses(after).values()), after["thresholds"])

    def test_bounds_are_respected(self) -> None:
        huge = [{"nutrient": "calories", "unit": "kcal", "minimum": 5000, "maximum": None, "comparator": "gte"}]
        result = optimize_amounts(recipe({"cam": 100, "yen-mach": 50}), huge)
        self.assertEqual(result["amounts"], [MAX_AMOUNT["g"], MAX_AMOUNT["g"]])
        tiny = [{"nutrient": "calories", "unit": "kcal", "minimum": None, "maximum": 1, "comparator": "lte"}]
        result = optimize_amounts(recipe({"cam": 100, "yen-mach": 12}), tiny)
        # never below 25 % of the proposal (10 % for dense items like oats) / 5 g: shrink, never removed
        self.assertEqual(result["amounts"], [25.0, 5.0])
        self.assertTrue(all(amount > 0 for amount in result["amounts"]))

    def test_dense_ingredients_may_shrink_below_a_quarter(self) -> None:
        resolved = {item["ingredient_id"]: item for item in resolve_ingredients(["cam", "hat-chia"])[0]}
        self.assertFalse(is_dense(resolved["cam"]))
        self.assertTrue(is_dense(resolved["hat-chia"]))
        self.assertEqual(amount_bounds({**resolved["cam"], "unit": "g"}, 100)[0], 25.0)
        self.assertEqual(amount_bounds({**resolved["hat-chia"], "unit": "g"}, 60)[0], 6.0)

    def test_energy_and_fat_heavy_proposal_lands_inside_personal_ranges(self) -> None:
        # ~375 kcal / 13.8 g fat against the personal reference ranges (175-263 kcal, fat <= 10.2 g).
        personal = [
            {"nutrient": "calories", "minimum": 175, "maximum": 263, "comparator": "between"},
            {"nutrient": "fat", "minimum": None, "maximum": 10.2, "comparator": "lte"},
            {"nutrient": "carbohydrate", "minimum": 19.7, "maximum": 42.7, "comparator": "between"},
            {"nutrient": "protein", "minimum": 10, "maximum": None, "comparator": "gte"},
            {"nutrient": "fiber", "minimum": 5, "maximum": None, "comparator": "gte"},
            {"nutrient": "sugar", "minimum": None, "maximum": 22, "comparator": "lte"},
        ]
        draft = recipe({"cam": 150, "sua-dau-nanh": 250, "hat-chia": 25, "yen-mach": 30})
        result = optimize_amounts(draft, personal)
        self.assertEqual(result["status"], "improved")
        self.assertEqual(result["violations"], 0)
        amounts = dict(zip([item["ingredient_id"] for item in draft["ingredients"]], result["amounts"]))
        self.assertLess(amounts["hat-chia"], 25)  # the dense items gave way ...
        self.assertLess(amounts["yen-mach"], 30)
        self.assertGreaterEqual(amounts["cam"], 100)  # ... while the recipe stays recognisably the proposal
        self.assertGreaterEqual(amounts["sua-dau-nanh"], 150)
        totals = {}
        for item in draft["ingredients"]:
            for key in ("calories", "fat"):
                totals[key] = totals.get(key, 0) + item["per_100g"][key] * amounts[item["ingredient_id"]] / 100
        # not parked on the edge of the range
        self.assertLess(totals["calories"], 263 * 0.97)
        self.assertLess(totals["fat"], 10.2)

    def test_missing_data_is_never_adjusted(self) -> None:
        draft = recipe({"cam": 40, "nguyen-lieu-chua-co": 50})
        result = optimize_amounts(draft, RESEARCH_THRESHOLDS)
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["reason"], "missing_data")
        self.assertEqual(result["amounts"], [40.0, 50.0])


def _proposal(amounts: dict[str, float]):
    def generate(**kwargs):
        proposal = RecipeProposal.model_validate({
            "version": 1,
            "title": "Sinh tố điều chỉnh",
            "ingredients": [
                {"ingredient_id": key, "amount": value, "unit": "g", "reason": "test"} for key, value in amounts.items()
            ],
            "suggested_ingredient_ids": [],
            "steps": ["Rửa nguyên liệu.", "Cân nguyên liệu.", "Xay và dùng ngay."],
            "prep_minutes": 8,
            "rationale": "Test điều chỉnh.",
            "ai_provider": "test",
            "ai_model": "test",
            "prompt_version": "test-v1",
        })
        return proposal, {"mode": "test", "usage": {}, "repairs": 0}
    return generate


def _run(ingredients: dict[str, float], thresholds: list[dict]) -> dict:
    token = uuid.uuid4().hex[:10]
    payload = {
        "profile": {
            "age": 32, "gender": "Nữ", "height_cm": 165, "weight_kg": 75,
            "goal": "overweight_obesity_weight_management", "allergies": [],
            "medical_notes": "", "health_restriction_status": "no",
        },
        "ingredientIds": list(ingredients),
        "servings": 1,
        "locale": "vi-VN",
    }
    initial = {
        "request": payload, "report_id": f"test_{token}", "thread_id": f"thread_{token}", "run_id": f"run_{token}",
        "errors": [], "warnings": [], "retry_count": 0, "execution_metadata": {},
    }
    with (
        patch("app.agents.report_graph.generate_recipe_proposal", side_effect=_proposal(ingredients)),
        patch("app.services.report_calculation_service.load_thresholds", return_value=thresholds),
        patch("app.services.recipe_optimizer.load_thresholds", return_value=thresholds),
    ):
        return report_graph.invoke(initial)


class AdjustmentNodeTests(unittest.TestCase):
    def test_graph_adjusts_failing_recipe_and_records_it(self) -> None:
        result = _run({"cam": 40, "yen-mach": 10}, RESEARCH_THRESHOLDS)
        adjustment = result["execution_metadata"]["recipe_adjustment"]
        self.assertTrue(adjustment["applied"])
        self.assertLessEqual(adjustment["rounds"], 2)
        self.assertEqual([row["amount"] for row in adjustment["before"]], [40, 10])
        self.assertIn("Năng lượng", adjustment["fixed_thresholds"])
        self.assertIn("Chất xơ", adjustment["fixed_thresholds"])
        self.assertEqual(adjustment["remaining_thresholds"], [])
        document = result["report_document"]
        self.assertEqual([item["ingredient_id"] for item in document["ingredients"]], ["cam", "yen-mach"])
        self.assertEqual(
            [item["amount"] for item in document["ingredients"]], [row["amount"] for row in adjustment["after"]]
        )
        self.assertTrue(all(0 < item["amount"] <= 400 for item in document["ingredients"]))
        self.assertTrue(all(item["status"] == "pass" for item in document["thresholds"]))
        self.assertIn("tự động điều chỉnh", document["summary"])

    def test_impossible_targets_keep_original_amounts_and_review(self) -> None:
        impossible = [
            {"nutrient": "calories", "label": "Năng lượng", "unit": "kcal", "minimum": 5000, "maximum": None, "comparator": "gte"},
            {"nutrient": "sugar", "label": "Đường tổng", "unit": "g", "minimum": None, "maximum": 0, "comparator": "lt"},
        ]
        result = _run({"cam": 40, "yen-mach": 10}, impossible)
        adjustment = result["execution_metadata"]["recipe_adjustment"]
        self.assertFalse(adjustment["applied"])
        self.assertEqual(result["decision"], "review")
        self.assertEqual([item["amount"] for item in result["report_document"]["ingredients"]], [40, 10])
        self.assertNotIn("tự động điều chỉnh", result["report_document"]["summary"])

    def test_unknown_values_are_not_adjusted(self) -> None:
        result = _run({"cam": 40, "nguyen-lieu-chua-co": 50}, RESEARCH_THRESHOLDS)
        self.assertFalse(result["execution_metadata"].get("recipe_adjustment", {}).get("applied"))
        self.assertEqual(result["decision"], "review")
        self.assertIsNone(result["report_document"]["totals"]["calories"])
        self.assertEqual([item["amount"] for item in result["report_document"]["ingredients"]], [40, 50])

    def test_partially_missing_data_adjusts_known_thresholds_and_keeps_missing_unknown(self) -> None:
        # sugar is unknown for one ingredient: calories & fiber are still fixed, while sugar stays unknown.
        draft = recipe({"cam": 40, "yen-mach": 10})
        draft["ingredients"][1] = {
            **draft["ingredients"][1], "per_100g": {**draft["ingredients"][1]["per_100g"], "sugar": None},
        }
        with patch("app.services.report_calculation_service.load_thresholds", return_value=RESEARCH_THRESHOLDS):
            calculation = calculate_nutrition(draft)
            self.assertIn("review", statuses(calculation).values())
            update = adjust_recipe_amounts({"recipe_draft": draft, "nutrition_calculation": calculation})
        adjustment = update["execution_metadata"]["recipe_adjustment"]
        self.assertTrue(adjustment["applied"])
        after_statuses = statuses(update["nutrition_calculation"])
        self.assertEqual(after_statuses["Năng lượng"], "pass")
        self.assertEqual(after_statuses["Chất xơ"], "pass")
        self.assertEqual(after_statuses["Đường tổng"], "unknown")
        self.assertIsNone(update["nutrition_calculation"]["totals"]["sugar"])

    def test_graph_adjusts_ui_calorie_and_fat_excess_even_when_sugar_and_sodium_are_missing(self) -> None:
        # Mirrors the real report: research thresholds (120-420 kcal, no fat rule) pass, sugar/sodium are
        # missing on soy milk, yet personal UI ranges (175-263 kcal, fat <= 10.2 g) are pulled into bounds.
        draft = recipe({"cam": 150, "sua-dau-nanh": 250, "hat-chia": 25, "yen-mach": 30})
        draft["ingredients"][1] = {
            **draft["ingredients"][1],
            "per_100g": {**draft["ingredients"][1]["per_100g"], "sugar": None, "sodium": None},
        }
        from app.services.report_data_service import load_thresholds
        from app.services import report_enrichment as enrichment

        plan = {"daily_target_kcal": 1752, "smoothie_kcal_min": 175, "smoothie_kcal_max": 263, "assumptions": []}
        state = {
            "recipe_draft": draft,
            "profile_analysis": {"energy_plan": plan},
            "execution_metadata": {},
        }
        with patch("app.services.report_calculation_service.load_thresholds", return_value=load_thresholds()):
            calculation = calculate_nutrition(draft)
            self.assertGreater(calculation["totals"]["calories"], 263)
            self.assertGreater(calculation["totals"]["fat"], 10.2)
            update = adjust_recipe_amounts({**state, "nutrition_calculation": calculation})
        adjustment = update["execution_metadata"]["recipe_adjustment"]
        self.assertTrue(adjustment["applied"])
        totals = update["nutrition_calculation"]["totals"]
        self.assertLessEqual(totals["calories"], 263)
        self.assertGreaterEqual(totals["calories"], 175)
        self.assertLessEqual(totals["fat"], 10.2)
        self.assertIsNone(totals["sugar"])
        self.assertIsNone(totals["sodium"])
        findings = enrichment.range_findings(totals, enrichment.reference_ranges(totals, plan))
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
