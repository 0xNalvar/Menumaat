"""Tests for the extract node."""

from __future__ import annotations

from menumaat.nodes.extract import (
    _extract_image_url,
    _parse_duration_minutes,
    _parse_ingredient,
    extract_recipe,
)


class TestExtractRecipe:
    def test_valid_jsonld_returns_recipe(self, salmon_recipe_html: str) -> None:
        recipe = extract_recipe(salmon_recipe_html, "https://example.com/salmon")
        assert recipe is not None
        assert recipe.title == "Grilled Salmon with Broccoli"
        assert len(recipe.ingredients) == 6
        assert len(recipe.instructions) == 5
        assert recipe.total_time_minutes == 30
        assert recipe.servings == 2

    def test_image_list_takes_first_url(self, salmon_recipe_html: str) -> None:
        recipe = extract_recipe(salmon_recipe_html, "https://example.com/salmon")
        assert recipe is not None
        assert recipe.image_url == "https://example.com/salmon1.jpg"

    def test_schema_nutrition_stored(self, salmon_recipe_html: str) -> None:
        recipe = extract_recipe(salmon_recipe_html, "https://example.com/salmon")
        assert recipe is not None
        assert recipe.schema_nutrition is not None
        assert recipe.schema_nutrition.get("calories") == "380 kcal"

    def test_no_recipe_returns_none(self, no_recipe_html: str) -> None:
        assert extract_recipe(no_recipe_html, "https://example.com/blog") is None

    def test_broken_jsonld_returns_none(self, broken_jsonld_html: str) -> None:
        assert extract_recipe(broken_jsonld_html, "https://example.com/broken") is None

    def test_source_url_preserved(self, salmon_recipe_html: str) -> None:
        url = "https://example.com/salmon"
        recipe = extract_recipe(salmon_recipe_html, url)
        assert recipe is not None
        assert recipe.source_url == url


class TestExtractImageUrl:
    def test_string_url(self) -> None:
        assert _extract_image_url("https://example.com/img.jpg") == "https://example.com/img.jpg"

    def test_dict_with_url_key(self) -> None:
        assert _extract_image_url({"url": "https://example.com/img.jpg"}) == "https://example.com/img.jpg"

    def test_dict_with_empty_url(self) -> None:
        assert _extract_image_url({"url": ""}) is None

    def test_list_takes_first(self) -> None:
        assert _extract_image_url(["https://a.com/a.jpg", "https://b.com/b.jpg"]) == "https://a.com/a.jpg"

    def test_empty_list(self) -> None:
        assert _extract_image_url([]) is None

    def test_none(self) -> None:
        assert _extract_image_url(None) is None

    def test_empty_string(self) -> None:
        assert _extract_image_url("") is None


class TestParseDuration:
    def test_minutes_only(self) -> None:
        assert _parse_duration_minutes("PT30M") == 30

    def test_hours_only(self) -> None:
        assert _parse_duration_minutes("PT1H") == 60

    def test_hours_and_minutes(self) -> None:
        assert _parse_duration_minutes("PT1H30M") == 90

    def test_none_input(self) -> None:
        assert _parse_duration_minutes(None) is None

    def test_invalid_format(self) -> None:
        assert _parse_duration_minutes("invalid") is None

    def test_empty_string(self) -> None:
        assert _parse_duration_minutes("") is None


class TestParseIngredient:
    def test_quantity_and_unit(self) -> None:
        ing = _parse_ingredient("2 cups broccoli florets")
        assert ing.name == "broccoli florets"
        assert ing.quantity == 2.0
        assert ing.unit == "cups"

    def test_integer_quantity_no_unit(self) -> None:
        ing = _parse_ingredient("3 salmon fillets")
        assert ing.quantity == 3.0
        assert "salmon" in ing.name

    def test_no_quantity_falls_back_to_name(self) -> None:
        ing = _parse_ingredient("salt and pepper to taste")
        assert ing.name == "salt and pepper to taste"
        assert ing.quantity is None

    def test_tbsp_unit(self) -> None:
        ing = _parse_ingredient("1 tbsp olive oil")
        assert ing.quantity == 1.0
        assert ing.unit == "tbsp"
        assert ing.name == "olive oil"

    def test_decimal_quantity(self) -> None:
        ing = _parse_ingredient("0.5 cup Greek yogurt")
        assert ing.quantity == 0.5
