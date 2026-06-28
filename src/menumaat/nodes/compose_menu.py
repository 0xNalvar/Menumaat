"""Compose menu node — selects compatible recipes into a balanced daily menu."""

from __future__ import annotations

import logging
from collections import Counter

from menumaat.models import (
    MEAL_CALORIE_SPLIT,
    DailyMenu,
    DietType,
    MealType,
    ProteinSource,
    Recipe,
    UserProfile,
)
from menumaat.nodes.scale import scale_recipe

logger = logging.getLogger(__name__)


def _diet_compatible(recipe: Recipe, profile: UserProfile) -> bool:
    """Return True if the recipe's diet type is compatible with the user's preference."""
    compatibility: dict[DietType, set[DietType]] = {
        DietType.vegan: {DietType.vegan},
        DietType.vegetarian: {DietType.vegan, DietType.vegetarian},
        DietType.pescatarian: {DietType.vegan, DietType.vegetarian, DietType.pescatarian},
        DietType.omnivore: {
            DietType.vegan,
            DietType.vegetarian,
            DietType.pescatarian,
            DietType.omnivore,
        },
    }
    return recipe.diet_type in compatibility.get(profile.diet, set())


def _protein_diversity_penalty(recipes: list[Recipe]) -> float:
    """Return a penalty score for repeated protein sources across meals."""
    all_sources: list[ProteinSource] = []
    for r in recipes:
        all_sources.extend(r.protein_sources)
    if not all_sources:
        return 0.0
    counts = Counter(all_sources)
    # Penalise if any single source appears more than once
    repeats = sum(max(0, c - 1) for c in counts.values())
    return repeats * 0.1


def _calorie_closeness(recipes: list[Recipe], target: float) -> float:
    """Return a score 0–1 for how close the total calories are to target."""
    total = sum(
        r.nutrition_per_serving.calories_kcal
        for r in recipes
        if r.nutrition_per_serving
    )
    if target <= 0:
        return 0.0
    diff_fraction = abs(total - target) / target
    return max(0.0, 1.0 - diff_fraction)


def _pick_best_for_meal(
    candidates: list[Recipe],
    meal_type: MealType,
    profile: UserProfile,
    used_proteins: set[ProteinSource],
) -> Recipe | None:
    """Pick the best candidate for a given meal slot."""
    compatible = [
        r
        for r in candidates
        if not r.rejection_reason
        and _diet_compatible(r, profile)
        and meal_type in (r.meal_types or [MealType.dinner])
    ]
    if not compatible:
        # Relax meal type constraint
        compatible = [
            r for r in candidates if not r.rejection_reason and _diet_compatible(r, profile)
        ]
    if not compatible:
        return None

    def score(r: Recipe) -> float:
        s = r.confidence
        # Prefer novel protein sources
        overlap = len(set(r.protein_sources) & used_proteins)
        s -= overlap * 0.15
        return s

    return max(compatible, key=score)


def compose_menu(recipes: list[Recipe], profile: UserProfile) -> DailyMenu:
    """Compose a daily menu from a pool of assessed, categorised, scaled recipes."""
    target = profile.target_calories()
    menu = DailyMenu(profile=profile, target_calories=target)
    used_proteins: set[ProteinSource] = set()

    for meal_type, fraction in MEAL_CALORIE_SPLIT.items():
        meal_target = target * fraction
        pick = _pick_best_for_meal(recipes, meal_type, profile, used_proteins)
        if pick:
            pick = scale_recipe(pick, meal_target)
            used_proteins.update(pick.protein_sources)
            setattr(menu, meal_type.value, pick)
        else:
            menu.warnings.append(f"No suitable recipe found for {meal_type.value}")

    menu = menu.model_copy(update={"total_nutrition": menu.compute_total_nutrition()})

    if menu.total_nutrition:
        total_kcal = menu.total_nutrition.calories_kcal
        if abs(total_kcal - target) / max(target, 1) > 0.20:
            menu.warnings.append(
                f"Total calories ({total_kcal:.0f} kcal) deviate >20% from target ({target:.0f} kcal)."
            )

    all_picks = [m for m in [menu.breakfast, menu.lunch, menu.dinner, menu.snack] if m]
    penalty = _protein_diversity_penalty(all_picks)
    if penalty > 0.1:
        menu.warnings.append(
            f"Low protein variety across meals — consider mixing protein sources."
        )

    return menu
