"""Deterministic gram/ml adjustment that pulls a recipe towards the active nutrition thresholds.

The ingredient set is fixed (the user picked it); only amounts move, inside the same bounds that
recipe_generation_service.validate_proposal enforces. Nothing is adjusted when any value needed by a
threshold is unknown: missing data must stay visible as missing, never be optimised around.
"""
from __future__ import annotations

from typing import Any

from app.services.report_calculation_service import KCAL_PER_G, _threshold_value, _within
from app.services.report_data_service import load_thresholds
from app.services.report_enrichment import is_plain_water


MAX_AMOUNT = {"g": 400.0, "ml": 600.0}
MIN_AMOUNT = 5.0
# An ingredient may shrink to a quarter of the proposed amount at most, so "keep the ingredient"
# means something more than a 5 g token amount of a fruit the user chose.
MIN_SHARE_OF_ORIGINAL = 0.25
# Energy/fat/sugar-dense ingredients (nuts, seeds, avocado, oats, sweeteners) are where a model's guess
# is most often too generous; a small amount still keeps them in the recipe, so they may shrink further.
MIN_SHARE_OF_ORIGINAL_DENSE = 0.1
DENSE_PER_100G = {"calories": 250.0, "fat": 10.0, "sugar": 40.0}
STEPS = (50.0, 20.0, 10.0, 5.0, 2.0, 1.0)
# Relative moves applied to every amount at once, paired with STEPS (coarse to fine).
SCALE_STEPS = (0.25, 0.1, 0.05, 0.025, 0.01, 0.005)
SCALE_GRID = tuple(round(0.2 + 0.05 * index, 2) for index in range(57))  # 0.20 .. 3.00
MAX_PASSES = 200
# Missing these bounds matters most to the user; weight them higher when trading violations off.
PRIORITY_WEIGHTS = {"calories": 3.0, "sugar": 2.0, "fat": 2.0}
# Once a rule passes, keep moving until the value sits this far inside its bounds instead of on the edge.
COMFORT_BAND = 0.2  # share of the range width (two-sided rules)
COMFORT_MARGIN = 0.1  # share of the bound (one-sided rules)
# Cost of moving away from the proposal, per unit of mean relative change: centring is worth a small
# nudge, not a different recipe (e.g. dropping the oats to make room for twice the milk).
DEVIATION_WEIGHT = 0.1


def is_dense(ingredient: dict[str, Any]) -> bool:
    per_100g = ingredient.get("per_100g") or {}
    return any(
        per_100g.get(key) is not None and float(per_100g[key]) >= limit for key, limit in DENSE_PER_100G.items()
    )


def amount_bounds(ingredient: dict[str, Any], original: float) -> tuple[float, float]:
    maximum = MAX_AMOUNT[ingredient["unit"]]
    share = MIN_SHARE_OF_ORIGINAL_DENSE if is_dense(ingredient) else MIN_SHARE_OF_ORIGINAL
    minimum = min(original, max(MIN_AMOUNT, original * share))
    return minimum, max(maximum, minimum)


def _factor_per_unit(ingredient: dict[str, Any]) -> float | None:
    """Multiplier from one unit of amount to the per_100g values (mirrors calculate_nutrition)."""
    unit = ingredient.get("unit")
    if unit == "g":
        return 0.01
    if unit == "ml":
        if ingredient.get("nutrition_basis") == "per_100ml":
            return 0.01
        if ingredient.get("density_g_per_ml") is not None and ingredient.get("density_source"):
            return float(ingredient["density_g_per_ml"]) / 100.0
    return None


def _required_nutrients(thresholds: list[dict[str, Any]]) -> set[str]:
    required: set[str] = set()
    for rule in thresholds:
        required.add(rule["nutrient"])
        if rule.get("basis") == "percent_energy":
            required.add("calories")
    return required


def _violation(value: float | None, rule: dict[str, Any]) -> float:
    """0 when the rule passes, otherwise a normalised distance to the nearest bound (> 0)."""
    minimum, maximum, comparator = rule.get("minimum"), rule.get("maximum"), rule.get("comparator")
    if value is None:
        return float("inf")
    if _within(value, minimum, maximum, comparator):
        return 0.0
    if comparator in ("lt", "lte"):
        bound = maximum
    elif comparator in ("gt", "gte"):
        bound = minimum
    else:
        bound = minimum if minimum is not None and value < minimum else maximum
    # strict comparators fail exactly on the bound; keep a small positive distance there
    return max(abs(value - float(bound)) / max(abs(float(bound)), 1.0), 1e-6)


def _comfort_gap(value: float | None, rule: dict[str, Any]) -> float:
    """0 when the value sits inside the comfortable inner part of a passing rule, else a normalised distance."""
    if value is None:
        return 0.0
    minimum, maximum, comparator = rule.get("minimum"), rule.get("maximum"), rule.get("comparator")
    low = float(minimum) if minimum is not None and comparator not in ("lt", "lte") else None
    high = float(maximum) if maximum is not None and comparator not in ("gt", "gte") else None
    if low is not None and high is not None:
        margin = (high - low) * COMFORT_BAND
        low, high = low + margin, high - margin
        scale = max(abs(high), 1.0)
    else:
        if low is not None:
            low = low * (1 + COMFORT_MARGIN) if low > 0 else low + COMFORT_MARGIN
        if high is not None:
            high = high * (1 - COMFORT_MARGIN) if high > 0 else high - COMFORT_MARGIN
        scale = max(abs(low if low is not None else high or 0.0), 1.0)
    if low is not None and value < low:
        return (low - value) / scale
    if high is not None and value > high:
        return (value - high) / scale
    return 0.0


class _Evaluator:
    def __init__(
        self,
        ingredients: list[dict[str, Any]],
        servings: int,
        thresholds: list[dict[str, Any]],
        reference: list[float] | None = None,
    ):
        self.thresholds = thresholds
        self.reference = reference
        self.servings = max(int(servings), 1)
        nutrients = _required_nutrients(thresholds)
        self.nutrients = sorted(nutrients)
        self.rows: list[dict[str, float]] = []
        for ingredient in ingredients:
            water = is_plain_water(ingredient)
            factor = 0.01 if water else _factor_per_unit(ingredient)
            per_100g = ingredient.get("per_100g") or {}
            if water:
                self.rows.append({key: float(per_100g.get(key) or 0.0) * factor for key in nutrients})
                continue
            if factor is None or any(per_100g.get(key) is None for key in nutrients):
                raise ValueError(f"missing data for {ingredient.get('ingredient_id')}")
            self.rows.append({key: float(per_100g[key]) * factor for key in nutrients})

    def totals(self, amounts: list[float]) -> dict[str, float | None]:
        totals: dict[str, float | None] = {}
        for key in self.nutrients:
            recipe_total = round(sum(row[key] * amount for row, amount in zip(self.rows, amounts)), 2)
            totals[key] = round(recipe_total / self.servings, 2)
        return totals

    def violations(self, amounts: list[float]) -> list[float]:
        totals = self.totals(amounts)
        return [
            _violation(_threshold_value(totals, rule["nutrient"], rule.get("basis", "absolute")), rule)
            for rule in self.thresholds
        ]

    def score(self, amounts: list[float]) -> tuple[int, float, float]:
        """(failing rules, weighted violation, distance from the comfortable inner band + drift from proposal)."""
        totals = self.totals(amounts)
        failing, violation, comfort = 0, 0.0, 0.0
        for rule in self.thresholds:
            value = _threshold_value(totals, rule["nutrient"], rule.get("basis", "absolute"))
            weight = PRIORITY_WEIGHTS.get(rule["nutrient"], 1.0)
            distance = _violation(value, rule)
            if distance > 0:
                failing += 1
                violation += weight * distance
            else:
                comfort += weight * _comfort_gap(value, rule)
        if self.reference:
            comfort += DEVIATION_WEIGHT * sum(
                abs(amount - base) / max(base, MIN_AMOUNT) for amount, base in zip(amounts, self.reference)
            ) / len(self.reference)
        return failing, round(violation, 9), round(comfort, 9)


def _available_rules(ingredients: list[dict[str, Any]], rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only rules whose required nutrients have data on every non-water ingredient."""
    measured = [item for item in ingredients if not is_plain_water(item)]
    if not measured:
        return []
    usable: list[dict[str, Any]] = []
    for rule in rules:
        needed = {rule["nutrient"]}
        if rule.get("basis") == "percent_energy":
            needed.add("calories")
        if all((item.get("per_100g") or {}).get(key) is not None for item in measured for key in needed):
            usable.append(rule)
    return usable


def optimize_amounts(
    recipe: dict[str, Any],
    thresholds: list[dict[str, Any]] | None = None,
    *,
    allow_partial: bool = False,
) -> dict[str, Any]:
    """Bounded search over ingredient amounts: a uniform-scale sweep, then coordinate, uniform-scale and
    pairwise-swap moves from coarse to fine steps, continuing past "just passing" towards the inner band.

    Returns {"status": "improved" | "unchanged" | "skipped", "amounts": [...], "reason": ...}.
    "amounts" follows recipe["ingredients"] order and equals the input when nothing improved.
    """
    rules = [rule for rule in (thresholds if thresholds is not None else load_thresholds()) if rule.get("nutrient")]
    ingredients = recipe.get("ingredients", [])
    original = [float(item["amount"]) for item in ingredients]
    if not ingredients or not rules:
        return {"status": "skipped", "amounts": original, "reason": "nothing_to_adjust"}
    if any(item.get("unit") not in MAX_AMOUNT for item in ingredients):
        return {"status": "skipped", "amounts": original, "reason": "unsupported_unit"}
    if any(rule.get("basis") == "percent_energy" and rule["nutrient"] not in KCAL_PER_G for rule in rules):
        return {"status": "skipped", "amounts": original, "reason": "unsupported_threshold"}
    if allow_partial:
        rules = _available_rules(ingredients, rules)
        if not rules:
            return {"status": "skipped", "amounts": original, "reason": "missing_data"}
    try:
        evaluator = _Evaluator(ingredients, int(recipe.get("servings", 1)), rules, original)
    except ValueError:
        return {"status": "skipped", "amounts": original, "reason": "missing_data"}

    bounds = [amount_bounds(item, amount) for item, amount in zip(ingredients, original)]

    def clamp(values: list[float]) -> list[float]:
        return [round(min(max(value, low), high), 1) for value, (low, high) in zip(values, bounds)]

    def moves(base: list[float], step: float, scale_step: float):
        for factor in (1.0 - scale_step, 1.0 + scale_step):
            yield clamp([amount * factor for amount in base])
        for index in range(len(base)):
            for direction in (1.0, -1.0):
                candidate = list(base)
                candidate[index] += direction * step
                yield clamp(candidate)
        # swap weight between two ingredients: trades a dense item for a lighter one at constant volume
        for give in range(len(base)):
            for take in range(len(base)):
                if give != take:
                    candidate = list(base)
                    candidate[give] -= step
                    candidate[take] += step
                    yield clamp(candidate)

    def search(amounts: list[float]) -> tuple[tuple[int, float, float], list[float]]:
        best = evaluator.score(amounts)
        passes = 0
        for step, scale_step in zip(STEPS, SCALE_STEPS):
            improved = True
            while improved and passes < MAX_PASSES and (best[0] > 0 or best[2] > 0):
                improved = False
                passes += 1
                for candidate in moves(amounts, step, scale_step):
                    if candidate == amounts:
                        continue
                    score = evaluator.score(candidate)
                    if score < best:
                        amounts, best = candidate, score
                        improved = True
        return best, amounts

    # Start from the proposal, clamped into bounds (a proposal is already validated, so normally a no-op),
    # and from the best uniform rescale of it: a proposal whose portions are all too big is fixed in one
    # move there, and the two starts end in different local optima often enough to be worth both.
    proposal = clamp(original)
    scaled = min((clamp([amount * factor for amount in proposal]) for factor in SCALE_GRID), key=evaluator.score)
    best, amounts = min(search(proposal), search(scaled), key=lambda item: item[0])

    start = evaluator.score(original)
    if best >= start:
        return {"status": "unchanged", "amounts": original, "reason": "no_improvement"}
    return {"status": "improved", "amounts": amounts, "reason": None, "violations": best[0]}
