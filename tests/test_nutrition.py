"""Tests for the nutrition estimation node."""

from __future__ import annotations

import pytest

from menumaat.models import Ingredient, Nutrition, Recipe
from menumaat.nodes.nutrition import estimate_nutrition


class TestEstimateNutrition:
    def test_uses_schema_nutrition_when_present(self, healthy_recipe: Recipe) -> None:
        recipe_with_schema = healthy_recipe.model_copy(
            update={
                "schema_nutrition": {
                    "@type": "NutritionInformation",
                    "calories": "380 kcal",
                    "proteinContent": "38 g",
                    "carbohydrateContent": "10 g",
                    "fatContent": "20 g",
                    "fiberContent": "4 g",
                }
            }
        )
        result = estimate_nutrition(recipe_with_schema)
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal == pytest.approx(380.0)
        assert result.nutrition_per_serving.protein_g == pytest.approx(38.0)
        assert result.nutrition_per_serving.fat_g == pytest.approx(20.0)

    def test_heuristic_fallback_when_no_schema(self, healthy_recipe: Recipe) -> None:
        result = estimate_nutrition(healthy_recipe)
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal > 0
        assert any("heuristic" in w for w in result.warnings)

    def test_heuristic_scales_by_servings(self) -> None:
        recipe_1 = Recipe(
            title="Soup",
            source_url="https://example.com/soup",
            ingredients=[
                Ingredient(name="chicken", quantity=200, unit="g"),
                Ingredient(name="carrot", quantity=100, unit="g"),
                Ingredient(name="onion", quantity=50, unit="g"),
            ],
            instructions=["boil"],
            servings=1,
        )
        recipe_2 = recipe_1.model_copy(update={"servings": 2})
        r1 = estimate_nutrition(recipe_1)
        r2 = estimate_nutrition(recipe_2)
        assert r1.nutrition_per_serving is not None
        assert r2.nutrition_per_serving is not None
        assert r1.nutrition_per_serving.calories_kcal == pytest.approx(
            r2.nutrition_per_serving.calories_kcal * 2, rel=1e-3
        )

    def test_skips_rejected_recipe(self, rejected_recipe: Recipe) -> None:
        result = estimate_nutrition(rejected_recipe)
        assert result.nutrition_per_serving is None

    def test_schema_with_zero_calories_falls_through(self, healthy_recipe: Recipe) -> None:
        recipe_with_zero = healthy_recipe.model_copy(
            update={
                "schema_nutrition": {
                    "@type": "NutritionInformation",
                    "calories": "0 kcal",
                }
            }
        )
        result = estimate_nutrition(recipe_with_zero)
        # Zero-calorie schema should fall back to heuristics
        assert result.nutrition_per_serving is not None
        assert result.nutrition_per_serving.calories_kcal > 0

    def test_high_calorie_oil_ingredient(self) -> None:
        recipe = Recipe(
            title="Butter Dish",
            source_url="https://example.com/butter",
            ingredients=[
                Ingredient(name="butter", quantity=100, unit="g"),
                Ingredient(name="cream", quantity=100, unit="g"),
                Ingredient(name="cheese", quantity=50, unit="g"),
            ],
            instructions=["melt together"],
            servings=1,
        )
        result = estimate_nutrition(recipe)
        assert result.nutrition_per_serving is not None
        # Oil/butter are very calorie-dense; should be well above 500 kcal
        assert result.nutrition_per_serving.calories_kcal > 500
