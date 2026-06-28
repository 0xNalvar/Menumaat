"""Nutrition node — estimates per-serving calories and macros from JSON-LD or heuristics.

All arithmetic is deterministic. LLM is never used for nutrition values.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from menumaat.models import Nutrition, Recipe

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Schema.org nutrition parsing
# ---------------------------------------------------------------------------


def _parse_schema_nutrition(raw: dict[str, Any]) -> Nutrition | None:
    """Parse a Schema.org NutritionInformation object."""

    def _kcal(v: Any) -> float:
        if not v:
            return 0.0
        s = str(v).split()[0]
        try:
            return float(s)
        except ValueError:
            return 0.0

    calories = _kcal(raw.get("calories"))
    if calories <= 0:
        return None
    return Nutrition(
        calories_kcal=calories,
        protein_g=_kcal(raw.get("proteinContent")),
        carbs_g=_kcal(raw.get("carbohydrateContent")),
        fat_g=_kcal(raw.get("fatContent")),
        fibre_g=_kcal(raw.get("fiberContent")),
    )


# ---------------------------------------------------------------------------
# Heuristic estimation from ingredient weights
# ---------------------------------------------------------------------------

# Rough kcal per gram for broad ingredient categories
_KCAL_PER_G: dict[str, float] = {
    "protein": 4.0,
    "carb": 4.0,
    "fat": 9.0,
}

# Very rough lookup table: ingredient keywords → estimated kcal/100g
_INGREDIENT_KCAL_100G: list[tuple[re.Pattern[str], float]] = [
    (re.compile(r"\b(chicken|turkey|pork|beef|lamb)\b", re.IGNORECASE), 165),
    (re.compile(r"\b(salmon|tuna|cod|tilapia|shrimp)\b", re.IGNORECASE), 140),
    (re.compile(r"\b(egg)\b", re.IGNORECASE), 155),
    (re.compile(r"\b(milk|yoghurt|yogurt)\b", re.IGNORECASE), 60),
    (re.compile(r"\b(cheese|feta|parmesan)\b", re.IGNORECASE), 350),
    (re.compile(r"\b(tofu)\b", re.IGNORECASE), 80),
    (re.compile(r"\b(lentil|chickpea|bean)\b", re.IGNORECASE), 116),
    (re.compile(r"\b(pasta|rice|flour|bread|oat)\b", re.IGNORECASE), 360),
    (re.compile(r"\b(potato|sweet.?potato)\b", re.IGNORECASE), 85),
    (re.compile(r"\b(oil|butter|olive.?oil)\b", re.IGNORECASE), 880),
    (re.compile(r"\b(sugar|honey)\b", re.IGNORECASE), 390),
    (re.compile(r"\b(nut|almond|walnut|cashew)\b", re.IGNORECASE), 600),
    (re.compile(r"\b(avocado)\b", re.IGNORECASE), 160),
    # default for vegetables
    (re.compile(r"."), 30),
]

# Unit → approximate grams
_UNIT_GRAMS: dict[str, float] = {
    "g": 1,
    "kg": 1000,
    "ml": 1,
    "l": 1000,
    "oz": 28.35,
    "lb": 453.6,
    "cup": 240,
    "cups": 240,
    "tbsp": 15,
    "tbs": 15,
    "tsp": 5,
    "piece": 80,
    "slice": 30,
    "clove": 5,
    "bunch": 60,
    "handful": 40,
    "pinch": 1,
    "can": 400,
    "packet": 200,
}


def _estimate_ingredient_kcal(name: str, quantity: float | None, unit: str | None) -> float:
    grams = 100.0  # default
    if quantity and unit:
        grams = quantity * _UNIT_GRAMS.get(unit.lower().rstrip("s"), 80)
    elif quantity:
        grams = quantity * 80  # assume ~80g per item

    for pattern, kcal_per_100g in _INGREDIENT_KCAL_100G:
        if pattern.search(name):
            return (grams / 100) * kcal_per_100g
    return (grams / 100) * 30  # fallback: vegetables


def estimate_nutrition(recipe: Recipe) -> Recipe:
    """Populate nutrition_per_serving from structured data or heuristics."""
    if recipe.rejection_reason:
        return recipe

    # Prefer Schema.org data threaded through from the extraction step
    if recipe.schema_nutrition:
        parsed = _parse_schema_nutrition(recipe.schema_nutrition)
        if parsed:
            return recipe.model_copy(update={"nutrition_per_serving": parsed})

    # Fall back to ingredient-weight heuristic
    total_kcal = sum(
        _estimate_ingredient_kcal(ing.name, ing.quantity, ing.unit)
        for ing in recipe.ingredients
    )
    servings = max(recipe.servings, 1)
    per_serving = total_kcal / servings

    logger.debug(
        "Heuristic nutrition for %r: %.0f kcal total, %.0f kcal/serving",
        recipe.title,
        total_kcal,
        per_serving,
    )

    # Rough macro split: 30% protein, 40% carb, 30% fat (balanced heuristic)
    nutrition = Nutrition(
        calories_kcal=round(per_serving, 1),
        protein_g=round(per_serving * 0.30 / _KCAL_PER_G["protein"], 1),
        carbs_g=round(per_serving * 0.40 / _KCAL_PER_G["carb"], 1),
        fat_g=round(per_serving * 0.30 / _KCAL_PER_G["fat"], 1),
    )
    return recipe.model_copy(
        update={
            "nutrition_per_serving": nutrition,
            "warnings": recipe.warnings + ["Nutrition estimated from ingredient heuristics"],
        }
    )
