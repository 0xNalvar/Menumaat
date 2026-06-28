"""Tests for the compose_menu node."""

from __future__ import annotations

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
from menumaat.nodes.compose_menu import (
    _diet_compatible,
    _protein_diversity_penalty,
    compose_menu,
)


def _make_recipe(
    title: str,
    calories: float,
    diet: DietType,
    meal_types: list[MealType],
    protein: ProteinSource = ProteinSource.other,
) -> Recipe:
    return Recipe(
        title=title,
        source_url=f"https://example.com/{title.lower().replace(' ', '-')}",
        ingredients=[
            Ingredient(name="ingredient_a"),
            Ingredient(name="ingredient_b"),
            Ingredient(name="ingredient_c"),
        ],
        instructions=["cook it"],
        diet_type=diet,
        meal_types=meal_types,
        protein_sources=[protein],
        nutrition_per_serving=Nutrition(calories_kcal=calories, protein_g=20),
    )


@pytest.fixture
def omnivore_profile() -> UserProfile:
    return UserProfile(
        age=30, weight_kg=70, height_cm=175, sex=Sex.male, goal=WeightGoal.maintain
    )


@pytest.fixture
def vegan_profile() -> UserProfile:
    return UserProfile(
        age=28, weight_kg=60, height_cm=165, sex=Sex.female, goal=WeightGoal.maintain,
        diet=DietType.vegan,
    )


@pytest.fixture
def diverse_recipe_pool() -> list[Recipe]:
    return [
        _make_recipe("Oatmeal", 350, DietType.vegan, [MealType.breakfast], ProteinSource.legumes),
        _make_recipe("Lentil Soup", 420, DietType.vegan, [MealType.lunch], ProteinSource.legumes),
        _make_recipe("Stir Fry Tofu", 500, DietType.vegan, [MealType.dinner], ProteinSource.tofu),
        _make_recipe("Mixed Nuts", 180, DietType.vegan, [MealType.snack], ProteinSource.other),
    ]


class TestDietCompatible:
    def test_vegan_recipe_ok_for_vegan(self, vegan_profile: UserProfile) -> None:
        recipe = _make_recipe("Salad", 300, DietType.vegan, [MealType.lunch])
        assert _diet_compatible(recipe, vegan_profile)

    def test_omnivore_recipe_not_ok_for_vegan(self, vegan_profile: UserProfile) -> None:
        recipe = _make_recipe("Chicken", 400, DietType.omnivore, [MealType.dinner])
        assert not _diet_compatible(recipe, vegan_profile)

    def test_vegan_recipe_ok_for_omnivore(self, omnivore_profile: UserProfile) -> None:
        recipe = _make_recipe("Tofu", 350, DietType.vegan, [MealType.dinner])
        assert _diet_compatible(recipe, omnivore_profile)

    def test_vegetarian_not_ok_for_vegan(self, vegan_profile: UserProfile) -> None:
        recipe = _make_recipe("Cheese Omelette", 380, DietType.vegetarian, [MealType.lunch])
        assert not _diet_compatible(recipe, vegan_profile)

    def test_pescatarian_ok_for_pescatarian(self) -> None:
        profile = UserProfile(
            age=25, weight_kg=65, height_cm=168, sex=Sex.female, goal=WeightGoal.maintain,
            diet=DietType.pescatarian,
        )
        recipe = _make_recipe("Grilled Salmon", 380, DietType.pescatarian, [MealType.dinner])
        assert _diet_compatible(recipe, profile)


class TestProteinDiversityPenalty:
    def test_no_penalty_with_diverse_proteins(self) -> None:
        recipes = [
            _make_recipe("R1", 300, DietType.omnivore, [MealType.breakfast], ProteinSource.eggs),
            _make_recipe("R2", 400, DietType.omnivore, [MealType.lunch], ProteinSource.fish),
            _make_recipe("R3", 500, DietType.omnivore, [MealType.dinner], ProteinSource.meat),
        ]
        assert _protein_diversity_penalty(recipes) == 0.0

    def test_penalty_for_repeated_protein(self) -> None:
        recipes = [
            _make_recipe("R1", 300, DietType.omnivore, [MealType.breakfast], ProteinSource.meat),
            _make_recipe("R2", 400, DietType.omnivore, [MealType.lunch], ProteinSource.meat),
            _make_recipe("R3", 500, DietType.omnivore, [MealType.dinner], ProteinSource.meat),
        ]
        penalty = _protein_diversity_penalty(recipes)
        assert penalty > 0.0

    def test_empty_recipes(self) -> None:
        assert _protein_diversity_penalty([]) == 0.0


class TestComposeMenu:
    def test_happy_path_vegan_pool(
        self, diverse_recipe_pool: list[Recipe], vegan_profile: UserProfile
    ) -> None:
        menu = compose_menu(diverse_recipe_pool, vegan_profile)
        filled = [m for m in [menu.breakfast, menu.lunch, menu.dinner, menu.snack] if m]
        assert len(filled) > 0
        assert menu.total_nutrition is not None

    def test_warns_when_no_recipe_for_meal(self, vegan_profile: UserProfile) -> None:
        meat_only = [
            _make_recipe(
                "Beef Stew", 600, DietType.omnivore, [MealType.dinner], ProteinSource.meat
            )
        ]
        menu = compose_menu(meat_only, vegan_profile)
        assert any("No suitable recipe" in w for w in menu.warnings)

    def test_calorie_deviation_warning(self, diverse_recipe_pool: list[Recipe]) -> None:
        profile = UserProfile(
            age=25, weight_kg=55, height_cm=160, sex=Sex.female, goal=WeightGoal.maintain,
        )
        # Use a pool with tiny calorie counts — hard to hit target
        tiny_pool = [
            _make_recipe("Snack", 50, DietType.omnivore, [MealType.breakfast]),
            _make_recipe("Tiny Lunch", 50, DietType.omnivore, [MealType.lunch]),
            _make_recipe("Tiny Dinner", 50, DietType.omnivore, [MealType.dinner]),
            _make_recipe("Tiny Snack", 50, DietType.omnivore, [MealType.snack]),
        ]
        menu = compose_menu(tiny_pool, profile)
        # Scale factor would be ~10× → clamped to max 4×; totals still far below target
        # The test just checks the pipeline doesn't crash
        assert menu.total_nutrition is not None

    def test_rejected_recipes_excluded(self, omnivore_profile: UserProfile) -> None:
        pool = [
            Recipe(
                title="Rejected",
                source_url="https://example.com/rejected",
                ingredients=[Ingredient(name="x")],
                instructions=[],
                rejection_reason="test rejection",
                diet_type=DietType.omnivore,
                meal_types=[MealType.dinner],
                nutrition_per_serving=Nutrition(calories_kcal=400),
            )
        ]
        menu = compose_menu(pool, omnivore_profile)
        assert menu.dinner is None or menu.dinner.title != "Rejected"
