"""DuckDuckGo search provider (free, no API key required)."""

from __future__ import annotations

import logging

from .base import SearchProvider, SearchResult

logger = logging.getLogger(__name__)


class DuckDuckGoProvider(SearchProvider):
    def __init__(self, max_results: int = 10) -> None:
        self._max_results = max_results

    def search(self, query: str, max_results: int | None = None) -> list[SearchResult]:
        limit = max_results or self._max_results
        try:
            from duckduckgo_search import DDGS

            results: list[SearchResult] = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=limit):
                    results.append(
                        SearchResult(
                            title=r.get("title", ""),
                            url=r.get("href", ""),
                            snippet=r.get("body", ""),
                        )
                    )
            return results
        except Exception as exc:
            logger.warning("DuckDuckGo search failed: %s", exc)
            return []
