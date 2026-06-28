"""Scale node — adjusts recipe portion to hit a per-meal calorie target."""

from __future__ import annotations

import logging

from menumaat.models import MEAL_CALORIE_SPLIT, MealType, Recipe, UserProfile

logger = logging.getLogger(__name__)

# Minimum calories per meal to avoid dangerous under-eating
_MIN_MEAL_KCAL = 150.0
# Maximum scaling factor to avoid absurd portions
_MAX_SCALE_FACTOR = 4.0
_MIN_SCALE_FACTOR = 0.25


def _meal_calorie_target(profile: UserProfile, meal_type: MealType) -> float:
    total = profile.target_calories()
    fraction = MEAL_CALORIE_SPLIT.get(meal_type, 0.33)
    return max(total * fraction, _MIN_MEAL_KCAL)


def scale_recipe(recipe: Recipe, target_kcal: float) -> Recipe:
    """Return a recipe scaled so one serving hits target_kcal.

    Clamps the scaling factor to avoid unrealistic portions.
    """
    if recipe.rejection_reason or not recipe.nutrition_per_serving:
        return recipe

    current_kcal = recipe.nutrition_per_serving.calories_kcal
    if current_kcal <= 0:
        logger.warning("Recipe %r has 0 calories — cannot scale", recipe.title)
        return recipe

    factor = target_kcal / current_kcal
    factor = max(_MIN_SCALE_FACTOR, min(_MAX_SCALE_FACTOR, factor))

    warnings = list(recipe.warnings)
    if abs(factor - target_kcal / current_kcal) > 0.01:
        warnings.append(
            f"Portion clamped to {factor:.1f}× (requested {target_kcal/current_kcal:.1f}×); "
            f"actual calories may differ from target."
        )

    scaled = recipe.scale_to_calories(current_kcal * factor)
    return scaled.model_copy(update={"warnings": warnings})


def scale_for_profile(recipe: Recipe, profile: UserProfile, meal_type: MealType) -> Recipe:
    """Convenience wrapper that derives the target from the user profile."""
    target = _meal_calorie_target(profile, meal_type)
    return scale_recipe(recipe, target)
