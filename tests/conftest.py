"""Shared pytest fixtures for the menumaat test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from menumaat.models import (
    DietType,
    Ingredient,
    MealType,
    Nutrition,
    ProteinSource,
    Recipe,
    Sex,
    UserProfile,
    WeightGoal,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def salmon_recipe_html() -> str:
    return (FIXTURES / "salmon_recipe.html").read_text()


@pytest.fixture
def no_recipe_html() -> str:
    return (FIXTURES / "no_recipe.html").read_text()


@pytest.fixture
def broken_jsonld_html() -> str:
    return (FIXTURES / "broken_jsonld.html").read_text()


@pytest.fixture
def maintain_profile() -> UserProfile:
    return UserProfile(
        age=35,
        weight_kg=75,
        height_cm=178,
        sex=Sex.male,
        goal=WeightGoal.maintain,
        diet=DietType.omnivore,
        activity_level=1.55,
    )


@pytest.fixture
def lose_weight_profile() -> UserProfile:
    return UserProfile(
        age=30,
        weight_kg=85,
        height_cm=170,
        sex=Sex.female,
        goal=WeightGoal.lose_weight,
        diet=DietType.omnivore,
        activity_level=1.4,
    )


@pytest.fixture
def healthy_recipe() -> Recipe:
    """Accepted recipe with no nutrition set (used for heuristic-path tests)."""
    return Recipe(
        title="Chicken Salad",
        source_url="https://example.com/chicken-salad",
        ingredients=[
            Ingredient(name="chicken breast", quantity=200, unit="g"),
            Ingredient(name="spinach", quantity=2, unit="cups"),
            Ingredient(name="tomato", quantity=1),
            Ingredient(name="avocado", quantity=0.5),
        ],
        instructions=["Grill chicken", "Mix with vegetables", "Serve"],
        servings=1,
        total_time_minutes=25,
    )


@pytest.fixture
def recipe_with_nutrition(healthy_recipe: Recipe) -> Recipe:
    """Accepted recipe with nutrition and categorisation populated."""
    return healthy_recipe.model_copy(
        update={
            "nutrition_per_serving": Nutrition(
                calories_kcal=380.0,
                protein_g=38.0,
                carbs_g=10.0,
                fat_g=18.0,
                fibre_g=4.0,
            ),
            "meal_types": [MealType.lunch, MealType.dinner],
            "diet_type": DietType.omnivore,
            "protein_sources": [ProteinSource.meat],
        }
    )


@pytest.fixture
def rejected_recipe() -> Recipe:
    """Recipe that failed assessment."""
    return Recipe(
        title="Rejected",
        source_url="https://example.com/rejected",
        ingredients=[Ingredient(name="salt")],
        instructions=[],
        rejection_reason="too few ingredients (1)",
    )
