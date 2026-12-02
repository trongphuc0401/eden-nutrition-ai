"""Regression tests built from a real report users received (rpt_0864862c1364: guava + banana + mineral water,
man 28, BMI 29). Every assertion is something that report got wrong for the person reading it."""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from app.schemas.report_schema import NutritionReportDocument
from app.services import report_enrichment as enrichment
from app.services.pdf_report_service import render_report_pdf
from app.services.recipe_generation_service import clean_rationale, foreign_mentions
from app.services.report_calculation_service import calculate_nutrition

PLAN = {"daily_target_kcal": 1752, "smoothie_kcal_min": 175, "smoothie_kcal_max": 263}
TOTALS = {"calories": 160.0, "protein": 2.5, "carbohydrate": 32.2, "fat": 2.5, "fiber": 15.9, "sugar": 32.2, "sodium": None}
ROWS = [
    {"name": "Ổi", "nutrition": {"sugar": 17.8}},
    {"name": "Chuối tây", "nutrition": {"sugar": 18.5}},
    {"name": "Nước khoáng", "nutrition": {"sugar": 0}},
]


def _ingredient(ingredient_id: str, name: str, per_100g: dict[str, float | None], **extra) -> dict:
    return {"ingredient_id": ingredient_id, "name": name, "per_100g": per_100g, "source_label": "Bảng TPTP VN", **extra}


def test_rationale_never_mentions_an_ingredient_outside_the_recipe() -> None:
    text = "Ổi giàu chất xơ giúp no lâu. Sử dụng lượng sữa bò tươi vừa phải. Chuối tây cho vị ngọt tự nhiên."
    cleaned = clean_rationale(text, ["oi", "chuoi-tay", "nuoc-khoang"], ["Ổi", "Chuối tây", "Nước khoáng"])
    assert "sữa" not in cleaned.lower()
    assert "Ổi giàu chất xơ" in cleaned and "Chuối tây" in cleaned
    assert foreign_mentions("Thêm sữa chua cho béo.", ["oi"], families=True)
    # a recipe that does contain milk may talk about it
    assert not foreign_mentions("Sữa đậu nành tạo độ sánh.", ["sua-dau-nanh"], families=True)


def test_rationale_that_only_talks_about_other_ingredients_gets_a_safe_default() -> None:
    cleaned = clean_rationale("Sữa bò tươi giúp bổ sung canxi.", ["oi"], ["Ổi"])
    assert cleaned and "sữa" not in cleaned.lower() and "Ổi" in cleaned


def test_ranges_come_from_the_snack_target_not_the_glass() -> None:
    ranges = {row["nutrient"]: row for row in enrichment.reference_ranges(TOTALS, PLAN)}
    # carb 32.2 g fits a 175-263 kcal snack; the old glass-based range (18-26 g) called it "too much"
    assert ranges["carbohydrate"]["minimum"] <= 32.2 <= ranges["carbohydrate"]["maximum"]
    assert ranges["fat"]["minimum"] is None  # low fat is not a problem when losing weight
    assert ranges["protein"]["minimum"] == 10
    assert ranges["sugar"]["maximum"] == 22  # half of 10 % of 1752 kcal, in grams
    assert "%" in ranges["fiber"]["basis"]  # fibre shown as a share of the daily need
    for row in ranges.values():  # plain words for users, no citations
        assert not any(term in row["basis"] for term in ("IOM", "WHO", "AMDR"))


def test_score_and_verdict_agree_and_say_what_to_change() -> None:
    ranges = enrichment.reference_ranges(TOTALS, PLAN)
    findings = enrichment.range_findings(TOTALS, ranges)
    assert {row["nutrient"] for row in findings} == {"calories", "protein", "sugar"}
    fit = enrichment.personal_fit_score([], conflicts=0, coverage=1.0, findings=findings)
    assert fit["value"] == 70  # was 89 while the report said "needs review"
    verdict = enrichment.verdict(fit["value"], [], findings, [], ROWS)
    assert verdict["level"] == "adjust"
    assert any("Chuối tây" in tip for tip in verdict["suggestions"])  # the sweetest fruit is named
    assert any("sữa chua không đường" in tip for tip in verdict["suggestions"])
    assert any("2,5 g" in reason for reason in verdict["reasons"])  # Vietnamese decimal comma


def test_good_recipe_gets_a_good_verdict() -> None:
    totals = {"calories": 210, "protein": 12, "carbohydrate": 28, "fat": 5, "fiber": 7, "sugar": 15}
    findings = enrichment.range_findings(totals, enrichment.reference_ranges(totals, PLAN))
    fit = enrichment.personal_fit_score([], 0, 1.0, findings)
    assert findings == [] and fit["value"] == 100
    assert enrichment.verdict(fit["value"], [], findings, [], [])["level"] == "good"


def test_allergy_conflict_means_do_not_drink() -> None:
    verdict = enrichment.verdict(60, ["Sữa bò"], [], [], [])
    assert verdict["level"] == "avoid"


def test_sugar_is_capped_at_carbohydrate_and_water_is_not_missing_data() -> None:
    recipe = {"servings": 1, "ingredients": [
        {**_ingredient("chuoi-tay", "Chuối tây", {"calories": 56, "protein": 0.9, "carbohydrate": 12.4, "fat": 0.3,
                                                  "fiber": 2.6, "sugar": 18.0, "sodium": 1}), "amount": 150, "unit": "g"},
        {**_ingredient("nuoc-khoang", "Nước khoáng", {"calories": 0, "protein": None, "carbohydrate": None, "fat": None,
                                                      "fiber": None, "sugar": None, "sodium": None}), "amount": 200, "unit": "g"},
    ]}
    result = calculate_nutrition(recipe, rules=[])
    assert result["totals"]["sugar"] <= result["totals"]["carbohydrate"]
    assert result["corrections"] and "Chuối tây" in result["corrections"][0]
    assert result["coverage"] == 1.0
    assert result["missing_data"] == []
    assert result["totals"]["calories"] is not None


def test_water_has_no_season_and_bmi_code_is_translated() -> None:
    assert enrichment.ingredient_season({"name": "Nước khoáng", "season_months": list(range(1, 13))}, 12)["status"] == "not_seasonal"
    label = enrichment.bmi_category(29, [{"input_field": "bmi", "classification_result": "obese_class_1"}])
    assert label == "Béo phì độ I (ngưỡng châu Á)"
    assert enrichment.bmi_category(29, [{"input_field": "bmi", "classification_result": "weird_code"}]).startswith("Béo phì")


def test_source_label_is_not_repeated() -> None:
    assert enrichment.source_text("Bảng thành phần thực phẩm Việt Nam.", "Bảng thành phần thực phẩm Việt Nam.pdf") == \
        "Bảng thành phần thực phẩm Việt Nam"
    assert enrichment.source_text("USDA", "https://fdc.nal.usda.gov/") == "USDA: https://fdc.nal.usda.gov/"


def test_pdf_reads_like_a_user_report(tmp_path: Path) -> None:
    ranges = enrichment.reference_ranges(TOTALS, PLAN)
    findings = enrichment.range_findings(TOTALS, ranges)
    fit = enrichment.personal_fit_score([], 0, 1.0, findings)
    verdict = enrichment.verdict(fit["value"], [], findings, [], ROWS)
    document = NutritionReportDocument(
        report_id="rpt_regression", title="Sinh tố Ổi và Chuối Tây Giàu Chất Xơ", goal="Quản lý cân nặng", servings=1,
        ingredients=[
            {"ingredient_id": "oi", "name": "Ổi", "amount": 200, "unit": "g", "season": {"status": "in_season", "months": [11, 12, 1]}},
            {"ingredient_id": "chuoi-tay", "name": "Chuối tây", "amount": 150, "unit": "g", "season": {"status": "year_round", "months": list(range(1, 13))}},
            {"ingredient_id": "nuoc-khoang", "name": "Nước khoáng", "amount": 200, "unit": "g", "season": {"status": "not_seasonal", "months": []}},
        ],
        preparation_steps=["Rửa sạch ổi.", "Cắt nhỏ chuối.", "Xay 60 giây đến khi mịn.", "Rót ra ly, dùng ngay."],
        usage="Dùng như bữa phụ.",
        warning="Lưu ý dài.",
        warnings=[
            "Số liệu dinh dưỡng của Ổi, Chuối tây lấy từ bảng thành phần thực phẩm, chưa được chuyên gia kiểm tra lại.",
            "Hãy xem nhãn thành phần nếu bạn dễ dị ứng: hệ thống chỉ đối chiếu theo tên nguyên liệu.",
        ],
        verdict=verdict,
        summary="Ổi giàu chất xơ giúp no lâu. Nhu cầu ước tính khoảng 1752 kcal/ngày để giảm cân.",
        totals=TOTALS, ingredient_nutrition=[], data_coverage=1.0, decision="review",
        profile_snapshot={"gender": "Nam", "age": 28, "bmi": 29,
                          "bmi_category": enrichment.bmi_category(29, [{"input_field": "bmi", "classification_result": "obese_class_1"}])},
        scores={"personal_fit": fit, "seasonal": 90, "season_month": 12},
        allergen_check={"checked": [], "conflicts": [], "checked_ingredients": 3},
        reference_ranges=ranges, prep_minutes=10, serving_ml=550, meal_context="Bữa phụ",
        sources=[enrichment.source_text("Bảng thành phần thực phẩm Việt Nam.", "Bảng thành phần thực phẩm Việt Nam.pdf")],
    )
    path = tmp_path / "report.pdf"
    render_report_pdf(document, path)
    pages = [page.extract_text() or "" for page in PdfReader(path).pages]
    text = "\n".join(pages)
    assert len(pages) == 2
    assert "Kết luận cho bạn" in pages[0] and verdict["label"] in pages[0]
    assert "Nên làm" in pages[0] and "sữa chua không đường" in pages[0]
    for leaked in ("obese_class_1", "UTC", ".pdf", "sữa bò", "Cần xem xét", "IOM", "Chưa có khoảng"):
        assert leaked not in text, leaked
    assert "…" not in text  # nothing cut mid-sentence
    assert "Béo phì độ I" in text
    assert "Nước khoáng" not in pages[1].split("Lịch mùa vụ")[-1].split("Số liệu trong báo cáo")[0]
