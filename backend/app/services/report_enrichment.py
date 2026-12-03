"""Extra report data for the personalised report view: profile snapshot, scores, allergen check, seasons,
structured prep steps, reference ranges and consistency checks. Everything here is derived from data the
pipeline already has; nothing is invented by the LLM."""
from __future__ import annotations

import re
import unicodedata
import zlib
from typing import Any

# Chính vụ / có quanh năm / trái vụ. Ingredients without a season calendar are left out of the score.
SEASON_POINTS = {"in_season": 100, "year_round": 80, "out_of_season": 20}
NON_SEASONAL_CATEGORIES = {"liquid", "dairy", "seed", "sweetener", "grain", "other", "protein"}

# AMDR share of energy (IOM 2005, also used by WHO): carbs 45-65 %, fat 20-35 %. Applied to the snack's energy
# TARGET, not to the glass's own kcal: otherwise a fruit-only glass always reads "too much carb, too little fat".
CARB_SHARE = (0.45, 0.65)
FAT_SHARE_MAX = 0.35
ATWATER_TOLERANCE = 0.2
# Snack guidance for weight management (reference ranges, not research thresholds):
SNACK_PROTEIN_MIN_G = 10.0          # enough protein to stay full until the next meal
DAILY_FIBER_G = 25.0                # adult fibre need; the glass is shown as a share of it
FIBER_MIN_G = 5.0                   # ~20 % of the daily need
FREE_SUGAR_DAILY_SHARE = 0.10       # WHO: free sugars < 10 % of daily energy (fruit sugar released by blending counts)
SNACK_SUGAR_SHARE_OF_DAILY = 0.5    # one snack should use at most half of that allowance
DEFAULT_SNACK_SUGAR_MAX_G = 25.0

STEP_KINDS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("wash", "Rửa sạch", ("rửa", "ngâm nước muối")),
    ("peel", "Tách vỏ", ("gọt", "bóc", "tách vỏ", "bỏ vỏ", "lột")),
    ("cut", "Cắt nhỏ", ("cắt", "thái", "băm")),
    ("soak", "Ngâm", ("ngâm",)),
    ("weigh", "Cân định lượng", ("cân đúng", "cân định lượng", "cân nguyên liệu", "đong")),
    ("add", "Cho vào máy", ("vào máy", "vào cối")),
    ("blend", "Xay nhuyễn", ("xay",)),
    ("rest", "Để nghỉ", ("để nghỉ", "để lạnh", "ủ lạnh")),
    ("pour", "Rót ra ly", ("rót", "đổ ra", "chia đều", "chia đúng", "chia ra", "chia vào", "dùng ngay")),
)

_BLENDS = re.compile(r"(?<!máy )xay\s+(?:nhuyễn|mịn|đều|trong|khoảng|\d)")
_DURATION = re.compile(r"(\d+(?:[.,]\d+)?)(?:\s*[–-]\s*(\d+(?:[.,]\d+)?))?\s*(phút|giây)", re.IGNORECASE)


# classification_result codes from the research workbook -> words a reader understands
BMI_LABELS = {
    "underweight": "Thiếu cân",
    "normal": "Bình thường (ngưỡng châu Á)",
    "overweight": "Thừa cân (ngưỡng châu Á)",
    "pre_obese": "Thừa cân (ngưỡng châu Á)",
    "obese": "Béo phì (ngưỡng châu Á)",
    "obese_class_1": "Béo phì độ I (ngưỡng châu Á)",
    "obese_class_i": "Béo phì độ I (ngưỡng châu Á)",
    "obese_class_2": "Béo phì độ II (ngưỡng châu Á)",
    "obese_class_ii": "Béo phì độ II (ngưỡng châu Á)",
    "obese_class_3": "Béo phì độ III (ngưỡng châu Á)",
    "obese_class_iii": "Béo phì độ III (ngưỡng châu Á)",
}

# Plain water and ice carry no nutrients and no season: they must not lower data coverage, raise
# "missing data" warnings or appear in the season calendar.
PLAIN_WATER_NAMES = {"nuoc", "nuoc-loc", "nuoc-khoang", "nuoc-tinh-khiet", "nuoc-dun-soi", "nuoc-dun-soi-de-nguoi",
                     "nuoc-da", "da", "da-vien", "nuoc-suoi"}


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")).strip("-")


def is_plain_water(ingredient: dict[str, Any]) -> bool:
    return (_slug(str(ingredient.get("name") or "")) in PLAIN_WATER_NAMES
            or str(ingredient.get("ingredient_id") or "") in PLAIN_WATER_NAMES)


def bmi_category(bmi: float | None, classifications: list[dict[str, Any]] | None = None) -> str | None:
    """DB classification first; otherwise QĐ 2892/QĐ-BYT (Asian cut-offs)."""
    for row in classifications or []:
        if row.get("input_field") == "bmi" and row.get("classification_result"):
            code = str(row["classification_result"]).strip()
            label = BMI_LABELS.get(code.lower().replace("-", "_").replace(" ", "_"))
            if label:
                return label
            if not re.fullmatch(r"[a-z0-9_]+", code):  # already a readable Vietnamese label
                return code
            break  # an unknown code: fall back to the cut-offs below instead of printing the code
    if not bmi:
        return None
    if bmi >= 30:
        return "Béo phì độ II (ngưỡng châu Á)"
    if bmi >= 25:
        return "Béo phì độ I (ngưỡng châu Á)"
    if bmi >= 23:
        return "Thừa cân (ngưỡng châu Á)"
    if bmi >= 18.5:
        return "Bình thường (ngưỡng châu Á)"
    return "Thiếu cân"


def _terms(value: Any) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    if isinstance(value, list):
        return [str(part).strip() for part in value if str(part).strip()]
    return []


def profile_snapshot(profile: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    bmi = analysis.get("bmi") or None
    age = profile.get("age")
    return {
        "gender": str(profile.get("gender") or "") or None,
        "age": int(float(age)) if age else None,
        "bmi": bmi,
        "bmi_category": bmi_category(bmi, analysis.get("classifications")),
        "allergies": _terms(profile.get("allergies"))[:8],
        "preferences": _terms(profile.get("preferred_food_types") or profile.get("preferences"))[:8],
        "dislikes": _terms(profile.get("disliked_ingredients") or profile.get("dislikes"))[:8],
    }


def ingredient_season(ingredient: dict[str, Any], month: int) -> dict[str, Any]:
    if is_plain_water(ingredient):
        return {"status": "not_seasonal", "months": []}
    months = sorted({int(m) for m in ingredient.get("season_months") or [] if 1 <= int(m) <= 12})
    if len(months) == 12:
        status = "year_round"
    elif months:
        status = "in_season" if month in months else "out_of_season"
    elif str(ingredient.get("category") or "") in NON_SEASONAL_CATEGORIES:
        status = "not_seasonal"
    else:
        status = "unknown"
    return {"status": status, "months": months}


def seasonal_score(rows: list[tuple[float, str]]) -> int | None:
    """Weighted by amount; ingredients without a season calendar do not count."""
    scored = [(amount, SEASON_POINTS[status]) for amount, status in rows if status in SEASON_POINTS and amount > 0]
    total = sum(amount for amount, _ in scored)
    if not total:
        return None
    return round(sum(amount * points for amount, points in scored) / total)


def allergen_check(allergies: list[str], ingredients: list[dict[str, Any]], allergy_blocked_ids: set[str]) -> dict[str, Any]:
    """allergy_blocked_ids = ingredients blocked by the allergy list only (dislikes are not allergies)."""
    conflicts = [item["name"] for item in ingredients if item["ingredient_id"] in allergy_blocked_ids]
    return {"checked": allergies[:8], "conflicts": conflicts[:8], "checked_ingredients": len(ingredients)}


RANGE_LABELS = {"calories": "Năng lượng", "carbohydrate": "Tinh bột", "fat": "Chất béo", "protein": "Đạm",
                "fiber": "Chất xơ", "sugar": "Đường"}
RANGE_PENALTY = {"calories": 10, "sugar": 10, "protein": 10, "carbohydrate": 5, "fat": 5, "fiber": 5}


def range_findings(totals: dict[str, float | None], ranges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nutrients outside their reference range: {nutrient, direction: low|high, value, limit}."""
    findings = []
    for item in ranges:
        value = totals.get(item["nutrient"])
        if value is None:
            continue
        if item.get("maximum") is not None and value > item["maximum"]:
            findings.append({"nutrient": item["nutrient"], "direction": "high", "value": value, "limit": item["maximum"]})
        elif item.get("minimum") is not None and value < item["minimum"]:
            findings.append({"nutrient": item["nutrient"], "direction": "low", "value": value, "limit": item["minimum"]})
    return findings


def personal_fit_score(
    thresholds: list[dict[str, Any]],
    conflicts: int,
    coverage: float,
    findings: list[dict[str, Any]],
    data_checks: int = 0,
) -> dict[str, Any]:
    """100 minus a visible penalty for every issue the report itself flags, so score and verdict never disagree."""
    breakdown: list[dict[str, Any]] = []
    if conflicts:
        breakdown.append({"label": "Có nguyên liệu bạn bị dị ứng", "points": -40 * conflicts})
    ranged = {row["nutrient"] for row in findings}
    for row in findings:
        word = "ít" if row["direction"] == "low" else "nhiều"
        breakdown.append({"label": f"{RANGE_LABELS[row['nutrient']]} {word} hơn mức nên có",
                          "points": -RANGE_PENALTY.get(row["nutrient"], 5)})
    for item in thresholds:
        key = _nutrient_key(str(item.get("nutrient") or ""))
        if item["status"] == "review" and key not in ranged:
            breakdown.append({"label": f"{RANGE_LABELS.get(key or '', item['nutrient'])} chưa đạt mức nên có", "points": -10})
        elif item["status"] == "unknown":
            breakdown.append({"label": f"Chưa đủ số liệu {RANGE_LABELS.get(key or '', item['nutrient']).lower()}", "points": -5})
    if data_checks:
        breakdown.append({"label": "Số liệu nguyên liệu chưa khớp", "points": -5 * data_checks})
    gap = round((1 - coverage) * 20)
    if gap:
        breakdown.append({"label": "Thiếu số liệu vài nguyên liệu", "points": -gap})
    breakdown.sort(key=lambda row: row["points"])
    value = max(0, min(100, 100 + sum(row["points"] for row in breakdown)))
    return {"value": value, "breakdown": breakdown}


_NUTRIENT_WORDS = (("calories", ("năng lượng", "calo", "kcal", "energy")), ("sugar", ("đường", "sugar")),
                   ("protein", ("đạm", "protein")), ("fiber", ("xơ", "fiber")), ("fat", ("béo", "fat", "lipid")),
                   ("carbohydrate", ("carb", "tinh bột", "glucid")))


def _nutrient_key(label: str) -> str | None:
    lower = label.lower()
    for key, words in _NUTRIENT_WORDS:
        if any(word in lower for word in words):
            return key
    return None


def sugar_limit(plan: dict[str, Any] | None) -> float:
    if plan and plan.get("daily_target_kcal"):
        return round(plan["daily_target_kcal"] * FREE_SUGAR_DAILY_SHARE / 4 * SNACK_SUGAR_SHARE_OF_DAILY)
    return DEFAULT_SNACK_SUGAR_MAX_G


def reference_ranges(totals: dict[str, float | None], plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """What one glass should contain, from the snack's energy target (or the glass itself when there is no plan).
    `basis` is read by the user, so it is plain words, not citations."""
    ranges: list[dict[str, Any]] = []
    if plan:
        low_kcal, high_kcal = plan["smoothie_kcal_min"], plan["smoothie_kcal_max"]
        ranges.append({
            "nutrient": "calories", "unit": "kcal", "minimum": low_kcal, "maximum": high_kcal,
            "basis": "Vừa đủ cho 1 bữa phụ khi bạn đang giảm cân",
        })
    else:
        low_kcal = high_kcal = totals.get("calories") or 0
    if high_kcal:
        ranges.append({
            "nutrient": "carbohydrate", "unit": "g",
            "minimum": round(low_kcal * CARB_SHARE[0] / 4, 1), "maximum": round(high_kcal * CARB_SHARE[1] / 4, 1),
            "basis": "Mức hợp lý cho 1 bữa phụ",
        })
        ranges.append({
            "nutrient": "fat", "unit": "g", "minimum": None, "maximum": round(high_kcal * FAT_SHARE_MAX / 9, 1),
            "basis": "Không nên vượt khi giảm cân",
        })
    ranges.append({
        "nutrient": "protein", "unit": "g", "minimum": SNACK_PROTEIN_MIN_G, "maximum": None,
        "basis": "Đủ đạm giúp no lâu, đỡ thèm ăn vặt",
    })
    fiber = totals.get("fiber")
    share = f"Ly này ≈ {fiber / DAILY_FIBER_G * 100:.0f}% lượng xơ nên ăn mỗi ngày" if fiber else "Giúp no lâu, tốt cho tiêu hóa"
    ranges.append({"nutrient": "fiber", "unit": "g", "minimum": FIBER_MIN_G, "maximum": None, "basis": share})
    ranges.append({
        "nutrient": "sugar", "unit": "g", "minimum": None, "maximum": sugar_limit(plan),
        "basis": "Trái cây xay nhuyễn làm đường hấp thu nhanh hơn",
    })
    return ranges


def verdict(
    score: int,
    conflicts: list[str],
    findings: list[dict[str, Any]],
    data_checks: list[str],
    ingredient_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """The answer a user needs first: can I drink this, why, and what exactly should I change?"""
    reasons: list[str] = []
    suggestions: list[str] = []
    by_key = {row["nutrient"]: row for row in findings}
    if conflicts:
        reasons.append("Có nguyên liệu bạn đã khai báo dị ứng: " + ", ".join(conflicts[:3]) + ".")
        suggestions.append("Bỏ nguyên liệu này và tạo lại công thức.")
    if "sugar" in by_key:
        row = by_key["sugar"]
        reasons.append(f"Nhiều đường: {_vn(row['value'], 0)} g, nên dưới {_vn(row['limit'], 0)} g cho 1 bữa phụ.")
        sweetest = _sweetest(ingredient_rows)
        suggestions.append(f"Bớt khoảng 1/3 lượng {sweetest}." if sweetest else "Bớt trái cây ngọt, thêm rau xanh.")
    if "protein" in by_key:
        reasons.append(f"Ít đạm ({_vn(by_key['protein']['value'])} g) nên nhanh đói lại.")
        suggestions.append("Thêm 100 g sữa chua không đường hoặc 150 ml sữa đậu nành không đường (nếu không dị ứng).")
    if "calories" in by_key:
        row = by_key["calories"]
        if row["direction"] == "high":
            reasons.append(f"Nhiều năng lượng ({_vn(row['value'], 0)} kcal) so với 1 bữa phụ.")
            suggestions.append("Giảm định lượng hoặc chia ly này làm 2 lần uống.")
        elif "protein" not in by_key:
            reasons.append(f"Hơi ít năng lượng ({_vn(row['value'], 0)} kcal), có thể chưa đủ no.")
            suggestions.append("Thêm 1 thìa hạt chia hoặc ăn kèm 1 hộp sữa chua không đường.")
    if conflicts or score < 60:
        level, label = "avoid", "Không nên dùng"
    elif score < 80 or reasons:
        level, label = "adjust", "Uống được, nên chỉnh chút"
    else:
        level, label = "good", "Phù hợp với bạn"
    if level == "good":
        reasons = ["Năng lượng, đường và đạm đều vừa phải cho 1 bữa phụ."]
    return {"level": level, "label": label, "reasons": reasons[:3], "suggestions": list(dict.fromkeys(suggestions))[:3]}


def _vn(value: float, digits: int = 1) -> str:
    """Vietnamese number: 6,4 not 6.4."""
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{value:.0f}"
    return text.replace(".", ",")


def _sweetest(ingredient_rows: list[dict[str, Any]]) -> str | None:
    best, best_sugar = None, 0.0
    for item in ingredient_rows:
        sugar = (item.get("nutrition") or {}).get("sugar")
        if sugar and sugar > best_sugar:
            best, best_sugar = item.get("name"), float(sugar)
    return best


def source_text(label: str | None, source: str | None) -> str:
    """'Bảng X.' + 'Bảng X.pdf' -> 'Bảng X'; different label and source stay 'label: source', without file extension."""
    clean_label = (label or "").strip().rstrip(".") or None
    clean_source = re.sub(r"\.(pdf|xlsx?|csv|json|docx?)$", "", (source or "").strip(), flags=re.IGNORECASE)
    clean_source = clean_source.strip().rstrip(".") or None
    if clean_label and clean_source:
        a, b = clean_label.lower(), clean_source.lower()
        if a == b or a.startswith(b) or b.startswith(a):
            return clean_label if len(clean_label) >= len(clean_source) else clean_source
        return f"{clean_label}: {clean_source}"
    return clean_label or clean_source or "Chưa có nguồn"


def consistency_checks(totals: dict[str, float | None]) -> list[str]:
    issues: list[str] = []
    carbs, sugar = totals.get("carbohydrate"), totals.get("sugar")
    if carbs is not None and sugar is not None and sugar > carbs + 0.5:
        issues.append(f"Lượng đường ({sugar:g} g) đang lớn hơn tinh bột ({carbs:g} g), số liệu nguồn chưa khớp.")
    protein, fat, calories = totals.get("protein"), totals.get("fat"), totals.get("calories")
    if None not in (protein, carbs, fat) and calories:
        estimated = 4 * protein + 4 * carbs + 9 * fat
        if abs(estimated - calories) / calories > ATWATER_TOLERANCE:
            issues.append(
                f"Tổng năng lượng ({calories:.0f} kcal) lệch hơn 20% so với cộng từ đạm, tinh bột, chất béo ({estimated:.0f} kcal)."
            )
    return issues


def _step_minutes(text: str) -> float | None:
    match = _DURATION.search(text)
    if not match:
        return None
    high = float((match.group(2) or match.group(1)).replace(",", "."))
    return round(high / 60, 1) if match.group(3).lower() == "giây" else high


def structured_steps(steps: list[str]) -> list[dict[str, Any]]:
    rows = []
    for text in steps[:6]:
        lower = text.lower()
        # the keyword that appears first decides the step type ("Cân ...; ngâm hạt" is a weighing step)
        hits = [
            (position, candidate, label)
            for candidate, label, words in STEP_KINDS
            for word in words
            if (position := lower.find(word)) >= 0
        ]
        if _BLENDS.search(lower):  # "cho vào máy xay, xay nhuyễn" is a blending step, not an adding step
            kind, title = "blend", "Xay nhuyễn"
        elif hits:
            _, kind, title = min(hits)
        else:
            kind, title = "other", text.split(",")[0].split(";")[0].strip()[:40]
        rows.append({"title": title, "detail": text, "minutes": _step_minutes(text), "kind": kind})
    return rows


def serving_ml(ingredients: list[dict[str, Any]], servings: int) -> int | None:
    """Rough blended volume: ml as is, grams of produce ~1 ml/g. Shown with '≈' in the UI."""
    total = sum(float(item["amount"]) for item in ingredients if item.get("amount"))
    if not total:
        return None
    return int(round(total / max(servings, 1) / 10) * 10)


MILK_ALLERGY_TERMS = ("sữa bò", "sua bo", "sữa", "milk", "dairy", "lactose")


def substitution_for(ingredient: dict[str, Any], allergies: list[str]) -> str | None:
    """Tag a plant milk as the stand-in for cow's milk when the profile is allergic to milk."""
    name = str(ingredient.get("name") or "").lower()
    plant_milk = name.startswith("sữa") and "bò" not in name
    milk_allergy = any(term in allergy.lower() for allergy in allergies for term in MILK_ALLERGY_TERMS)
    return "sữa bò" if plant_milk and milk_allergy else None


_FALLBACK_COLOR_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("purple", ("thanh long", "nho", "mận", "cải bắp đỏ", "việt quất")),
    ("red", ("dưa hấu", "dâu tây", "lựu", "cà chua", "gioi", "táo đỏ")),
    ("green", ("bơ", "rau", "cải", "cần tây", "dưa chuột", "dưa leo", "kiwi", "ổi", "táo xanh", "mướp")),
    ("yellow", ("xoài", "dứa", "chuối", "bưởi", "mít", "dưa lưới", "dưa lê", "chanh", "sầu riêng", "ngô")),
    ("orange", ("cam", "quýt", "cà rốt", "đu đủ", "hồng đỏ", "đào", "quất")),
    ("cream", ("sữa", "yến mạch", "hạt chia", "mãng cầu", "vú sữa", "đậu")),
)


def infer_color_group(ingredient: dict[str, Any]) -> str:
    explicit = str(ingredient.get("color_group") or "").strip().lower()
    if explicit and explicit != "neutral":
        return explicit
    lower = str(ingredient.get("name") or "").lower()
    for group, keywords in _FALLBACK_COLOR_KEYWORDS:
        if any(word in lower for word in keywords):
            return group
    return "cream" if ingredient.get("category") in {"liquid", "seed", "protein", "other"} else "orange"


def select_report_cover(
    ingredients: list[dict[str, Any]],
    covers_by_color: dict[str, dict[str, Any]] | None = None,
    seed_key: str = "",
) -> dict[str, str | None]:
    """Choose the dominant smoothie color group and cover URL from the DB cover presets."""
    weights: dict[str, float] = {}
    names: list[str] = []
    for item in ingredients:
        if is_plain_water(item):
            continue
        names.append(str(item.get("name") or ""))
        group = infer_color_group(item)
        role = str(item.get("visual_role") or "")
        multiplier = 2.0 if role == "primary_color" else (0.5 if role == "neutral_base" else 1.0)
        amount = float(item.get("amount") or 100.0)
        weights[group] = weights.get(group, 0.0) + amount * multiplier
    chosen_group = max(weights.items(), key=lambda pair: pair[1])[0] if weights else "orange"
    preset = (covers_by_color or {}).get(chosen_group) or {}
    candidates = [
        url
        for url in (preset.get("image_url"), *(preset.get("variant_urls") or []))
        if isinstance(url, str) and url.strip()
    ]
    chosen_url: str | None = None
    if candidates:
        index = zlib.crc32(seed_key.encode("utf-8")) % len(candidates) if seed_key else 0
        chosen_url = candidates[index]
    label_names = ", ".join(part for part in names[:3] if part)
    alt = f"Ly sinh tố {label_names}".strip() if label_names else "Minh họa ly sinh tố dinh dưỡng"
    return {
        "cover_color_group": chosen_group,
        "cover_image_url": chosen_url,
        "cover_image_alt": alt,
    }
