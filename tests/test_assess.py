"""Tests for the assess node."""

from __future__ import annotations

from menumaat.models import Ingredient, Recipe
from menumaat.nodes.assess import assess_recipe


class TestAssessRecipe:
    def test_accepted_healthy_recipe(self, healthy_recipe: Recipe) -> None:
        result = assess_recipe(healthy_recipe)
        assert result.rejection_reason is None
        assert result.confidence > 0.0

    def test_rejected_too_few_ingredients(self) -> None:
        recipe = Recipe(
            title="Sparse",
            source_url="https://example.com/sparse",
            ingredients=[Ingredient(name="salt"), Ingredient(name="pepper")],
            instructions=["Mix"],
        )
        result = assess_recipe(recipe)
        assert result.rejection_reason is not None
        assert "too few ingredients" in result.rejection_reason
        assert result.confidence == 0.0

    def test_rejected_no_instructions(self) -> None:
        recipe = Recipe(
            title="No Steps",
            source_url="https://example.com/nosteps",
            ingredients=[
                Ingredient(name="chicken"),
                Ingredient(name="salt"),
                Ingredient(name="pepper"),
            ],
            instructions=[],
        )
        result = assess_recipe(recipe)
        assert result.rejection_reason is not None
        assert "no instructions" in result.rejection_reason

    def test_rejected_unhealthy_signals_with_high_threshold(self) -> None:
        recipe = Recipe(
            title="Deep Fried Lard Cake",
            source_url="https://example.com/unhealthy",
            ingredients=[
                Ingredient(name="deep fried chicken"),
                Ingredient(name="lard"),
                Ingredient(name="shortening"),
                Ingredient(name="sugar"),
            ],
            instructions=["Deep fry everything in lard"],
        )
        result = assess_recipe(recipe, min_confidence=0.8)
        assert result.rejection_reason is not None

    def test_low_threshold_accepts_mediocre_recipe(self) -> None:
        recipe = Recipe(
            title="Plain Chicken",
            source_url="https://example.com/plain",
            ingredients=[
                Ingredient(name="chicken"),
                Ingredient(name="salt"),
                Ingredient(name="pepper"),
            ],
            instructions=["Cook chicken"],
        )
        result = assess_recipe(recipe, min_confidence=0.3)
        assert result.rejection_reason is None

    def test_confidence_set_on_accepted(self, healthy_recipe: Recipe) -> None:
        result = assess_recipe(healthy_recipe)
        assert 0.0 < result.confidence <= 1.0

    def test_veggie_rich_recipe_gets_bonus(self) -> None:
        recipe = Recipe(
            title="Rainbow Salad",
            source_url="https://example.com/salad",
            ingredients=[
                Ingredient(name="spinach"),
                Ingredient(name="kale"),
                Ingredient(name="broccoli"),
                Ingredient(name="avocado"),
                Ingredient(name="tomato"),
                Ingredient(name="carrot"),
            ],
            instructions=["Toss everything together"],
        )
        result = assess_recipe(recipe)
        assert result.rejection_reason is None
        assert result.confidence > 1.0 - 1e-9  # should be at ceiling after bonus
