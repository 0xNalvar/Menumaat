"""Tests for domain models and calorie calculations."""

from __future__ import annotations

import pytest

from menumaat.models import (
    MEAL_CALORIE_SPLIT,
    DailyMenu,
    DietType,
    Ingredient,
    MealType,
    Nutrition,
    Recipe,
    Sex,
    UserProfile,
    WeightGoal,
)


class TestMealCalorieSplit:
    def test_fractions_sum_to_one(self) -> None:
        total = sum(MEAL_CALORIE_SPLIT.values())
        assert abs(total - 1.0) < 1e-9

    def test_all_meal_types_covered(self) -> None:
        for meal_type in MealType:
            assert meal_type in MEAL_CALORIE_SPLIT


class TestUserProfileCalories:
    def test_target_calories_maintain(self, maintain_profile: UserProfile) -> None:
        target = maintain_profile.target_calories()
        assert abs(target - maintain_profile.tdee_kcal()) < 0.01

    def test_target_calories_lose_weight_is_lower(
        self, maintain_profile: UserProfile
    ) -> None:
        lose_profile = maintain_profile.model_copy(update={"goal": WeightGoal.lose_weight})
        assert lose_profile.target_calories() < maintain_profile.target_calories()

    def test_target_calories_bulk_is_higher(self, maintain_profile: UserProfile) -> None:
        bulk_profile = maintain_profile.model_copy(update={"goal": WeightGoal.bulk})
        assert bulk_profile.target_calories() > maintain_profile.target_calories()

    def test_safety_floor_1200_kcal(self) -> None:
        tiny_profile = UserProfile(
            age=60,
            weight_kg=40,
            height_cm=145,
            sex=Sex.female,
            goal=WeightGoal.lose_weight,
            activity_level=1.2,
        )
        assert tiny_profile.target_calories() >= 1200.0

    def test_bmr_male_vs_female_same_params(self) -> None:
        male = UserProfile(
            age=30, weight_kg=70, height_cm=175, sex=Sex.male, goal=WeightGoal.maintain
        )
        female = UserProfile(
            age=30, weight_kg=70, height_cm=175, sex=Sex.female, goal=WeightGoal.maintain
        )
        assert male.bmr_kcal() > female.bmr_kcal()

    def test_tdee_scales_with_activity(self, maintain_profile: UserProfile) -> None:
        sedentary = maintain_profile.model_copy(update={"activity_level": 1.2})
        active = maintain_profile.model_copy(update={"activity_level": 1.9})
        assert active.tdee_kcal() > sedentary.tdee_kcal()


class TestNutritionArithmetic:
    def test_nutrition_add(self) -> None:
        a = Nutrition(calories_kcal=200, protein_g=10, carbs_g=20, fat_g=5)
        b = Nutrition(calories_kcal=300, protein_g=15, carbs_g=30, fat_g=10)
        total = a + b
        assert total.calories_kcal == 500
        assert total.protein_g == 25
        assert total.carbs_g == 50
        assert total.fat_g == 15

    def test_nutrition_scale(self) -> None:
        n = Nutrition(calories_kcal=400, protein_g=40, carbs_g=20, fat_g=20)
        scaled = n.scale(0.5)
        assert scaled.calories_kcal == pytest.approx(200.0)
        assert scaled.protein_g == pytest.approx(20.0)


class TestDailyMenuTotalNutrition:
    def test_compute_sums_all_meals(self, maintain_profile: UserProfile) -> None:
        n = Nutrition(calories_kcal=400, protein_g=30, carbs_g=40, fat_g=15)
        recipe = Recipe(
            title="Test",
            source_url="https://example.com/test",
            ingredients=[Ingredient(name="x"), Ingredient(name="y"), Ingredient(name="z")],
            instructions=["cook"],
            nutrition_per_serving=n,
        )
        menu = DailyMenu(
            profile=maintain_profile,
            target_calories=2000.0,
            breakfast=recipe,
            lunch=recipe,
        )
        menu = menu.model_copy(update={"total_nutrition": menu.compute_total_nutrition()})
        assert menu.total_nutrition is not None
        assert menu.total_nutrition.calories_kcal == pytest.approx(800.0)
        assert menu.total_nutrition.protein_g == pytest.approx(60.0)

    def test_compute_ignores_meals_without_nutrition(self, maintain_profile: UserProfile) -> None:
        recipe_no_nutrition = Recipe(
            title="Plain",
            source_url="https://example.com/plain",
            ingredients=[Ingredient(name="a"), Ingredient(name="b"), Ingredient(name="c")],
            instructions=["cook"],
        )
        menu = DailyMenu(
            profile=maintain_profile,
            target_calories=2000.0,
            breakfast=recipe_no_nutrition,
        )
        menu = menu.model_copy(update={"total_nutrition": menu.compute_total_nutrition()})
        assert menu.total_nutrition is not None
        assert menu.total_nutrition.calories_kcal == 0

    def test_compute_empty_menu(self, maintain_profile: UserProfile) -> None:
        menu = DailyMenu(profile=maintain_profile, target_calories=2000.0)
        menu = menu.model_copy(update={"total_nutrition": menu.compute_total_nutrition()})
        assert menu.total_nutrition is not None
        assert menu.total_nutrition.calories_kcal == 0


class TestRecipeScaleToCalories:
    def test_scale_doubles_nutrition(self) -> None:
        recipe = Recipe(
            title="X",
            source_url="https://example.com/x",
            ingredients=[Ingredient(name="chicken", quantity=100, unit="g")],
            instructions=["cook"],
            nutrition_per_serving=Nutrition(calories_kcal=400),
        )
        scaled = recipe.scale_to_calories(800)
        assert scaled.nutrition_per_serving is not None
        assert scaled.nutrition_per_serving.calories_kcal == pytest.approx(800.0)

    def test_scale_returns_new_object(self) -> None:
        recipe = Recipe(
            title="X",
            source_url="https://example.com/x",
            ingredients=[Ingredient(name="chicken", quantity=100, unit="g")],
            instructions=["cook"],
            nutrition_per_serving=Nutrition(calories_kcal=400),
        )
        scaled = recipe.scale_to_calories(400)
        assert scaled is not recipe

    def test_scale_no_nutrition_returns_self(self) -> None:
        recipe = Recipe(
            title="X",
            source_url="https://example.com/x",
            ingredients=[Ingredient(name="x")],
            instructions=["cook"],
        )
        assert recipe.scale_to_calories(400) is recipe
