"""Categorize node — tags recipes with cooking time, diet type, meal type, protein source."""

from __future__ import annotations

import re

from menumaat.models import CookingTime, DietType, MealType, ProteinSource, Recipe

# ---------------------------------------------------------------------------
# Protein source detection
# ---------------------------------------------------------------------------

_PROTEIN_PATTERNS: dict[ProteinSource, re.Pattern[str]] = {
    ProteinSource.meat: re.compile(
        r"\b(chicken|beef|pork|lamb|turkey|duck|venison|sausage|bacon|ham|mince|steak)\b",
        re.IGNORECASE,
    ),
    ProteinSource.fish: re.compile(
        r"\b(salmon|tuna|cod|tilapia|shrimp|prawn|anchovy|sardine|halibut|"
        r"mackerel|trout|crab|lobster|mussel|clam|squid|octopus)\b",
        re.IGNORECASE,
    ),
    ProteinSource.eggs: re.compile(r"\b(egg|eggs)\b", re.IGNORECASE),
    ProteinSource.dairy: re.compile(
        r"\b(milk|cheese|yoghurt|yogurt|cream|butter|ricotta|mozzarella|feta|parmesan)\b",
        re.IGNORECASE,
    ),
    ProteinSource.legumes: re.compile(
        r"\b(lentil|chickpea|bean|pea|tofu|tempeh|edamame|soy|kidney.?bean|"
        r"black.?bean|cannellini)\b",
        re.IGNORECASE,
    ),
    ProteinSource.tofu: re.compile(r"\b(tofu|tempeh)\b", re.IGNORECASE),
}

# ---------------------------------------------------------------------------
# Diet type inference
# ---------------------------------------------------------------------------

_VEGAN_EXCLUSIONS = re.compile(
    r"\b(meat|chicken|beef|pork|lamb|fish|seafood|egg|milk|cheese|yoghurt|"
    r"yogurt|cream|butter|honey|gelatin|lard)\b",
    re.IGNORECASE,
)
_VEGETARIAN_EXCLUSIONS = re.compile(
    r"\b(chicken|beef|pork|lamb|turkey|duck|venison|sausage|bacon|ham|"
    r"mince|steak|fish|salmon|tuna|shrimp|prawn|seafood)\b",
    re.IGNORECASE,
)
_MEAT_WORDS = re.compile(
    r"\b(chicken|beef|pork|lamb|turkey|duck|venison|sausage|bacon|ham|mince|steak)\b",
    re.IGNORECASE,
)
_FISH_WORDS = re.compile(
    r"\b(salmon|tuna|cod|tilapia|shrimp|prawn|anchovy|sardine|halibut|"
    r"mackerel|trout|crab|lobster|mussel|clam|squid|octopus|seafood)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Meal type inference
# ---------------------------------------------------------------------------

_BREAKFAST_WORDS = re.compile(
    r"\b(breakfast|oat|porridge|pancake|waffle|granola|smoothie|egg|toast|muffin|bagel)\b",
    re.IGNORECASE,
)
_LUNCH_WORDS = re.compile(
    r"\b(salad|sandwich|wrap|soup|bowl|lunch)\b",
    re.IGNORECASE,
)
_DINNER_WORDS = re.compile(
    r"\b(dinner|supper|roast|stew|curry|pasta|casserole|risotto|stir.?fry)\b",
    re.IGNORECASE,
)
_SNACK_WORDS = re.compile(
    r"\b(snack|bite|bar|cookie|cracker|dip|hummus|nuts?)\b",
    re.IGNORECASE,
)


def _detect_protein_sources(ingredient_text: str) -> list[ProteinSource]:
    found: list[ProteinSource] = []
    for source, pattern in _PROTEIN_PATTERNS.items():
        if pattern.search(ingredient_text):
            found.append(source)
    # De-dup tofu from legumes
    if ProteinSource.tofu in found and ProteinSource.legumes in found:
        found.remove(ProteinSource.tofu)
    return found or [ProteinSource.other]


def _detect_diet_type(ingredient_text: str) -> DietType:
    has_meat = bool(_MEAT_WORDS.search(ingredient_text))
    has_fish = bool(_FISH_WORDS.search(ingredient_text))
    has_vegan_excl = bool(_VEGAN_EXCLUSIONS.search(ingredient_text))
    has_veg_excl = bool(_VEGETARIAN_EXCLUSIONS.search(ingredient_text))

    if has_meat:
        return DietType.omnivore
    if has_fish and not has_meat:
        return DietType.pescatarian
    if not has_veg_excl:
        if not has_vegan_excl:
            return DietType.vegan
        return DietType.vegetarian
    return DietType.omnivore


def _detect_meal_types(text: str) -> list[MealType]:
    types: list[MealType] = []
    if _BREAKFAST_WORDS.search(text):
        types.append(MealType.breakfast)
    if _LUNCH_WORDS.search(text):
        types.append(MealType.lunch)
    if _DINNER_WORDS.search(text):
        types.append(MealType.dinner)
    if _SNACK_WORDS.search(text):
        types.append(MealType.snack)
    return types or [MealType.dinner]  # default to dinner if unclear


def _cooking_time_category(minutes: int | None) -> CookingTime:
    if minutes is None or minutes <= 20:
        return CookingTime.quick
    if minutes <= 45:
        return CookingTime.medium
    return CookingTime.long


def categorize_recipe(recipe: Recipe) -> Recipe:
    """Populate diet, protein, meal type, and cooking time fields."""
    if recipe.rejection_reason:
        return recipe

    ingredient_text = " ".join(i.name for i in recipe.ingredients)
    combined_text = f"{recipe.title} {recipe.description} {ingredient_text}"

    return recipe.model_copy(
        update={
            "protein_sources": _detect_protein_sources(ingredient_text),
            "diet_type": _detect_diet_type(ingredient_text),
            "meal_types": _detect_meal_types(combined_text),
            "cooking_time_category": _cooking_time_category(recipe.total_time_minutes),
        }
    )
