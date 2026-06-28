"""Extract node — parses structured recipe data from HTML pages."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from bs4 import BeautifulSoup

from menumaat.models import Ingredient, Recipe

logger = logging.getLogger(__name__)

_UNICODE_FRACTIONS: dict[str, float] = {
    "¼": 0.25, "½": 0.5, "¾": 0.75,
    "⅓": 1 / 3, "⅔": 2 / 3,
    "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875,
}

# Preferred: Schema.org JSON-LD via extruct or manual parse
# Fallback: heuristic HTML scraping


def _parse_jsonld_recipe(data: dict[str, Any]) -> dict[str, Any] | None:
    """Extract Recipe fields from a Schema.org Recipe JSON-LD block."""
    schema_type = data.get("@type", "")
    types = [schema_type] if isinstance(schema_type, str) else schema_type
    if "Recipe" not in types:
        return None
    return data


def _extract_jsonld(html: str) -> dict[str, Any] | None:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            payload = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue

        # payload may be a single object or a @graph list
        candidates: list[dict[str, Any]] = []
        if isinstance(payload, list):
            candidates = payload
        elif isinstance(payload, dict):
            graph = payload.get("@graph", [])
            candidates = graph if graph else [payload]

        for item in candidates:
            if isinstance(item, dict):
                recipe = _parse_jsonld_recipe(item)
                if recipe:
                    return recipe
    return None


def _parse_duration_minutes(iso: str | None) -> int | None:
    """Parse ISO 8601 duration (e.g. PT1H30M) → total minutes."""
    if not iso:
        return None
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso)
    if not match:
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    return hours * 60 + minutes


def _coerce_int(value: Any, default: int = 1) -> int:
    try:
        return int(str(value).split()[0])
    except (TypeError, ValueError):
        return default


def _parse_ingredient(raw: str) -> Ingredient:
    """Best-effort ingredient parser — quantity + unit + name."""
    raw = raw.strip()
    # Match leading number (int or fraction) and optional unit
    m = re.match(
        r"^([\d¼½¾⅓⅔⅛⅜⅝⅞]+(?:[.,]\d+)?(?:/\d+)?)\s*"
        r"(cups?|tbsp?|tsp?|g|kg|ml|l|oz|lb|piece|slice|clove|bunch|handful|pinch|can|packet)?\s*(.+)",
        raw,
        re.IGNORECASE,
    )
    if m:
        qty_str, unit, name = m.group(1), m.group(2), m.group(3)
        # Expand unicode fractions before converting to float
        for char, val in _UNICODE_FRACTIONS.items():
            qty_str = qty_str.replace(char, str(val))
        try:
            quantity: float | None = float(qty_str.replace(",", "."))
        except ValueError:
            quantity = None
        return Ingredient(name=name.strip(), quantity=quantity, unit=unit or None)
    return Ingredient(name=raw)


def _extract_image_url(image: Any) -> str | None:
    """Return the first valid image URL from a Schema.org image field (str, dict, or list)."""
    if isinstance(image, list):
        return _extract_image_url(image[0]) if image else None
    if isinstance(image, dict):
        url = image.get("url", "")
        return url if url else None
    if isinstance(image, str) and image:
        return image
    return None


def extract_recipe(html: str, source_url: str) -> Recipe | None:
    """Parse a recipe from HTML. Returns None if no structured data found."""
    jsonld = _extract_jsonld(html)
    if not jsonld:
        logger.debug("No JSON-LD recipe found at %s", source_url)
        return None

    raw_ingredients: list[Any] = jsonld.get("recipeIngredient", [])
    ingredients = [_parse_ingredient(str(i)) for i in raw_ingredients if i]

    raw_instructions = jsonld.get("recipeInstructions", [])
    instructions: list[str] = []
    if isinstance(raw_instructions, list):
        for step in raw_instructions:
            if isinstance(step, str):
                instructions.append(step)
            elif isinstance(step, dict):
                instructions.append(step.get("text", str(step)))
    elif isinstance(raw_instructions, str):
        instructions = [raw_instructions]

    cook_time = _parse_duration_minutes(jsonld.get("cookTime"))
    prep_time = _parse_duration_minutes(jsonld.get("prepTime"))
    total_time = _parse_duration_minutes(jsonld.get("totalTime"))
    if total_time is None and cook_time is not None:
        total_time = (prep_time or 0) + cook_time

    servings_raw = jsonld.get("recipeYield", 1)
    servings = _coerce_int(servings_raw)

    raw_nutrition = jsonld.get("nutrition")
    schema_nutrition = raw_nutrition if isinstance(raw_nutrition, dict) else None

    return Recipe(
        title=str(jsonld.get("name", "Unknown Recipe")),
        source_url=source_url,
        description=str(jsonld.get("description", "")),
        ingredients=ingredients,
        instructions=instructions,
        servings=servings,
        total_time_minutes=total_time,
        image_url=_extract_image_url(jsonld.get("image")),
        schema_nutrition=schema_nutrition,
    )
