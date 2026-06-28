"""Tests for the scale node."""

from __future__ import annotations

import pytest

from menumaat.models import MealType, Nutrition, Recipe, Sex, UserProfile, WeightGoal
from menumaat.nodes.scale import _MAX_SCALE_FACTOR, _MIN_SCALE_FACTOR, scale_recipe, scale_for_profile


class TestScaleRecipe:
    def test_scales_to_target_calories(self, recipe_with_nutrition: Recipe) -> None:
        target = 500.0
        result = scale_recipe(recipe_with_nutrition, target)
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal == pytest.approx(target, rel=1e-2)

    def test_ingredients_scaled_proportionally(self, recipe_with_nutrition: Recipe) -> None:
        current_kcal = recipe_with_nutrition.nutrition_per_serving.calories_kcal  # type: ignore[union-attr]
        target = current_kcal * 2
        result = scale_recipe(recipe_with_nutrition, target)
        orig = recipe_with_nutrition.ingredients
        scaled = result.ingredients
        for o, s in zip(orig, scaled):
            if o.quantity is not None and s.quantity is not None:
                assert s.quantity == pytest.approx(o.quantity * 2, rel=1e-2)

    def test_max_factor_clamped(self, recipe_with_nutrition: Recipe) -> None:
        current = recipe_with_nutrition.nutrition_per_serving.calories_kcal  # type: ignore[union-attr]
        result = scale_recipe(recipe_with_nutrition, current * 10)
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal == pytest.approx(
            current * _MAX_SCALE_FACTOR, rel=1e-2
        )
        assert any("clamped" in w for w in result.warnings)

    def test_min_factor_clamped(self, recipe_with_nutrition: Recipe) -> None:
        current = recipe_with_nutrition.nutrition_per_serving.calories_kcal  # type: ignore[union-attr]
        result = scale_recipe(recipe_with_nutrition, current * 0.1)
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal == pytest.approx(
            current * _MIN_SCALE_FACTOR, rel=1e-2
        )
        assert any("clamped" in w for w in result.warnings)

    def test_no_warning_within_bounds(self, recipe_with_nutrition: Recipe) -> None:
        current = recipe_with_nutrition.nutrition_per_serving.calories_kcal  # type: ignore[union-attr]
        result = scale_recipe(recipe_with_nutrition, current * 2)
        assert not any("clamped" in w for w in result.warnings)

    def test_recipe_without_nutrition_returned_unchanged(self, healthy_recipe: Recipe) -> None:
        result = scale_recipe(healthy_recipe, 500.0)
        assert result is healthy_recipe

    def test_rejected_recipe_returned_unchanged(self, rejected_recipe: Recipe) -> None:
        result = scale_recipe(rejected_recipe, 500.0)
        assert result is rejected_recipe

    def test_zero_calorie_recipe_returned_unchanged(self, healthy_recipe: Recipe) -> None:
        zero_cal = healthy_recipe.model_copy(
            update={"nutrition_per_serving": Nutrition(calories_kcal=0)}
        )
        result = scale_recipe(zero_cal, 500.0)
        assert result is zero_cal


class TestScaleForProfile:
    def test_scales_dinner_for_profile(self, recipe_with_nutrition: Recipe) -> None:
        profile = UserProfile(
            age=30, weight_kg=70, height_cm=175, sex=Sex.male, goal=WeightGoal.maintain
        )
        result = scale_for_profile(recipe_with_nutrition, profile, MealType.dinner)
        assert result.nutrition_per_serving is not None
        expected_target = profile.target_calories() * 0.35
        assert result.nutrition_per_serving.calories_kcal == pytest.approx(
            expected_target, rel=0.1  # allow up to 10% tolerance due to clamping
        )
