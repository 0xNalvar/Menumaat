"""Search node — fetches candidate recipe URLs from the configured provider."""

from __future__ import annotations

import logging

from menumaat.config import get_settings
from menumaat.providers import DuckDuckGoProvider, SearchProvider, SearchResult

logger = logging.getLogger(__name__)


def _make_provider(provider_name: str, max_results: int) -> SearchProvider:
    if provider_name == "duckduckgo":
        return DuckDuckGoProvider(max_results=max_results)
    logger.warning(
        "Search provider %r is not implemented; falling back to DuckDuckGo", provider_name
    )
    return DuckDuckGoProvider(max_results=max_results)

_RECIPE_SITE_HINTS = [
    "recipe",
    "ingredient",
    "cooking",
    "chef",
    "kitchen",
    "food",
    "cuisine",
]


def build_recipe_query(base_query: str) -> str:
    if not any(h in base_query.lower() for h in _RECIPE_SITE_HINTS):
        return f"{base_query} healthy recipe"
    return base_query


def search_recipes(query: str, max_results: int | None = None) -> list[SearchResult]:
    """Search for recipe pages and return raw results.

    Uses the search provider configured in settings; falls back to an empty list
    on provider failure so downstream nodes can handle it gracefully.
    """
    settings = get_settings()
    limit = max_results or settings.search_max_results
    final_query = build_recipe_query(query)
    logger.info("Searching: %r (limit=%d)", final_query, limit)

    provider = _make_provider(settings.search_provider, max_results=limit)
    results = provider.search(final_query, max_results=limit)

    if not results:
        logger.warning("No results returned for query: %r", final_query)
    return results
