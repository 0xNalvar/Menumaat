"""Assess node — validates health and variety criteria, sets confidence score."""

from __future__ import annotations

import logging
import re

from menumaat.models import Recipe

logger = logging.getLogger(__name__)

# Ingredients that strongly indicate unhealthy recipes
_UNHEALTHY_SIGNALS = re.compile(
    r"\b(deep.?fry|lard|shortening|trans.?fat|high.?fructose|corn.?syrup)\b",
    re.IGNORECASE,
)

# Minimum ingredient count to be considered a complete recipe
_MIN_INGREDIENT_COUNT = 3
_MIN_INSTRUCTION_COUNT = 1


def _has_enough_data(recipe: Recipe) -> tuple[bool, str]:
    if len(recipe.ingredients) < _MIN_INGREDIENT_COUNT:
        return False, f"too few ingredients ({len(recipe.ingredients)})"
    if len(recipe.instructions) < _MIN_INSTRUCTION_COUNT:
        return False, "no instructions found"
    return True, ""


def _health_score(recipe: Recipe) -> float:
    """Return a score 0.0–1.0 reflecting recipe healthiness heuristics."""
    score = 1.0

    ingredient_text = " ".join(i.name for i in recipe.ingredients)
    if _UNHEALTHY_SIGNALS.search(ingredient_text):
        score -= 0.4

    # Penalise extremely long cook times (> 3 hours) as less likely weekday-friendly
    if recipe.total_time_minutes and recipe.total_time_minutes > 180:
        score -= 0.1

    # Reward recipes with many distinct vegetables/fruits (rough heuristic)
    veggie_words = re.findall(
        r"\b(spinach|kale|broccoli|carrot|tomato|zucchini|bell.?pepper|"
        r"cucumber|lettuce|onion|garlic|mushroom|cauliflower|asparagus|"
        r"avocado|lemon|lime|berry|apple|mango)\b",
        ingredient_text,
        re.IGNORECASE,
    )
    score += min(len(set(veggie_words)) * 0.05, 0.2)

    return max(0.0, min(1.0, score))


def assess_recipe(recipe: Recipe, min_confidence: float = 0.5) -> Recipe:
    """Validate and score a recipe. Sets rejection_reason if below threshold."""
    ok, reason = _has_enough_data(recipe)
    if not ok:
        return recipe.model_copy(update={"rejection_reason": reason, "confidence": 0.0})

    score = _health_score(recipe)
    warnings: list[str] = list(recipe.warnings)

    if score < 0.5:
        warnings.append(f"Low health score ({score:.2f}); recipe may not be healthy.")

    recipe = recipe.model_copy(update={"confidence": score, "warnings": warnings})

    if score < min_confidence:
        return recipe.model_copy(
            update={
                "rejection_reason": f"health score {score:.2f} below threshold {min_confidence}"
            }
        )

    return recipe
