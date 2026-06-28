"""Typed domain models for recipes, nutrition, user profiles, and menus."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

from pydantic import BaseModel, Field, HttpUrl


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ProteinSource(str, Enum):
    meat = "meat"
    fish = "fish"
    eggs = "eggs"
    dairy = "dairy"
    legumes = "legumes"
    tofu = "tofu"
    other = "other"


class DietType(str, Enum):
    omnivore = "omnivore"
    vegetarian = "vegetarian"
    vegan = "vegan"
    pescatarian = "pescatarian"


class CookingTime(str, Enum):
    quick = "quick"      # ≤20 min
    medium = "medium"    # 21–45 min
    long = "long"        # >45 min


class MealType(str, Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class WeightGoal(str, Enum):
    lose_weight = "lose_weight"
    maintain = "maintain"
    gain_weight = "gain_weight"
    bulk = "bulk"


class Sex(str, Enum):
    male = "male"
    female = "female"
    other = "other"


# ---------------------------------------------------------------------------
# Ingredient
# ---------------------------------------------------------------------------


class Ingredient(BaseModel):
    name: str
    quantity: float | None = None
    unit: str | None = None
    notes: str | None = None

    def scale(self, factor: float) -> "Ingredient":
        return self.model_copy(
            update={"quantity": round(self.quantity * factor, 2) if self.quantity else None}
        )


# ---------------------------------------------------------------------------
# Nutrition (per serving, in grams / kcal)
# ---------------------------------------------------------------------------


class Nutrition(BaseModel):
    calories_kcal: float
    protein_g: float = 0.0
    carbs_g: float = 0.0
    fat_g: float = 0.0
    fibre_g: float = 0.0

    def scale(self, factor: float) -> "Nutrition":
        return Nutrition(
            calories_kcal=round(self.calories_kcal * factor, 1),
            protein_g=round(self.protein_g * factor, 1),
            carbs_g=round(self.carbs_g * factor, 1),
            fat_g=round(self.fat_g * factor, 1),
            fibre_g=round(self.fibre_g * factor, 1),
        )

    def __add__(self, other: "Nutrition") -> "Nutrition":
        return Nutrition(
            calories_kcal=self.calories_kcal + other.calories_kcal,
            protein_g=self.protein_g + other.protein_g,
            carbs_g=self.carbs_g + other.carbs_g,
            fat_g=self.fat_g + other.fat_g,
            fibre_g=self.fibre_g + other.fibre_g,
        )


# ---------------------------------------------------------------------------
# Recipe
# ---------------------------------------------------------------------------


class Recipe(BaseModel):
    title: str
    source_url: str
    description: str = ""
    ingredients: list[Ingredient] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)
    servings: int = 1
    total_time_minutes: int | None = None
    image_url: str | None = None

    # Populated by assess / categorize / nutrition nodes
    confidence: float = 0.0
    rejection_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)

    protein_sources: list[ProteinSource] = Field(default_factory=list)
    diet_type: DietType = DietType.omnivore
    cooking_time_category: CookingTime | None = None
    meal_types: list[MealType] = Field(default_factory=list)
    cuisine: str | None = None
    tags: list[str] = Field(default_factory=list)

    nutrition_per_serving: Nutrition | None = None
    # JSON-LD NutritionInformation block from extraction — internal plumbing, not serialised.
    schema_nutrition: dict[str, Any] | None = Field(default=None, exclude=True)

    @property
    def is_accepted(self) -> bool:
        return self.rejection_reason is None

    def scale_to_calories(self, target_kcal: float) -> "Recipe":
        """Return a copy of this recipe scaled so one serving hits target_kcal."""
        if not self.nutrition_per_serving or self.nutrition_per_serving.calories_kcal <= 0:
            return self
        factor = target_kcal / self.nutrition_per_serving.calories_kcal
        scaled_ingredients = [ing.scale(factor) for ing in self.ingredients]
        scaled_nutrition = self.nutrition_per_serving.scale(factor)
        return self.model_copy(
            update={
                "ingredients": scaled_ingredients,
                "nutrition_per_serving": scaled_nutrition,
            }
        )


# ---------------------------------------------------------------------------
# User profile
# ---------------------------------------------------------------------------


class UserProfile(BaseModel):
    age: Annotated[int, Field(ge=10, le=120)]
    weight_kg: Annotated[float, Field(gt=0, le=500)]
    height_cm: Annotated[float, Field(gt=0, le=300)]
    sex: Sex
    goal: WeightGoal
    diet: DietType = DietType.omnivore
    activity_level: Annotated[float, Field(ge=1.2, le=2.5)] = 1.55
    allergens: list[str] = Field(default_factory=list)

    def bmr_kcal(self) -> float:
        """Mifflin–St Jeor BMR estimate."""
        if self.sex == Sex.male:
            return 10 * self.weight_kg + 6.25 * self.height_cm - 5 * self.age + 5
        return 10 * self.weight_kg + 6.25 * self.height_cm - 5 * self.age - 161

    def tdee_kcal(self) -> float:
        """Total Daily Energy Expenditure."""
        return self.bmr_kcal() * self.activity_level

    def target_calories(self) -> float:
        """Daily calorie target adjusted for goal.

        Surplus/deficit values are conservative and evidence-based estimates.
        This is planning assistance — not medical advice.
        """
        tdee = self.tdee_kcal()
        adjustments: dict[WeightGoal, float] = {
            WeightGoal.lose_weight: -500,
            WeightGoal.maintain: 0,
            WeightGoal.gain_weight: 300,
            WeightGoal.bulk: 500,
        }
        target = tdee + adjustments[self.goal]
        # Safety floor: never recommend below 1200 kcal/day.
        return max(target, 1200.0)


# ---------------------------------------------------------------------------
# Menu composition
# ---------------------------------------------------------------------------


MEAL_CALORIE_SPLIT: dict[MealType, float] = {
    MealType.breakfast: 0.25,
    MealType.lunch: 0.35,
    MealType.dinner: 0.35,
    MealType.snack: 0.05,
}


class DailyMenu(BaseModel):
    profile: UserProfile
    target_calories: float
    breakfast: Recipe | None = None
    lunch: Recipe | None = None
    dinner: Recipe | None = None
    snack: Recipe | None = None
    total_nutrition: Nutrition | None = None
    warnings: list[str] = Field(default_factory=list)

    def compute_total_nutrition(self) -> "Nutrition":
        totals = Nutrition(calories_kcal=0)
        for meal in [self.breakfast, self.lunch, self.dinner, self.snack]:
            if meal and meal.nutrition_per_serving:
                totals = totals + meal.nutrition_per_serving
        return totals
