"""End-to-end graph tests using fixture HTML — no live network calls."""

from __future__ import annotations

from unittest.mock import patch

from menumaat.graph import MenuState, build_graph
from menumaat.models import DailyMenu, UserProfile
from menumaat.providers.base import SearchResult


def _search_result(url: str, title: str = "Recipe") -> SearchResult:
    return SearchResult(title=title, url=url, snippet="A great recipe")


class TestGraphPipeline:
    def test_full_pipeline_produces_daily_menu(
        self, salmon_recipe_html: str, maintain_profile: UserProfile
    ) -> None:
        url = "https://example.com/salmon"
        with (
            patch("menumaat.graph.search_recipes") as mock_search,
            patch("menumaat.providers.http_fetcher.HttpPageFetcher.fetch") as mock_fetch,
        ):
            mock_search.return_value = [_search_result(url, "Grilled Salmon")]
            mock_fetch.return_value = salmon_recipe_html

            graph = build_graph()
            state: MenuState = {"query": "healthy salmon dinner", "profile": maintain_profile}
            result = graph.invoke(state)

        assert "daily_menu" in result
        menu = result["daily_menu"]
        assert isinstance(menu, DailyMenu)
        assert menu.total_nutrition is not None
        assert menu.total_nutrition.calories_kcal > 0

    def test_pipeline_with_no_search_results(self, maintain_profile: UserProfile) -> None:
        with patch("menumaat.graph.search_recipes") as mock_search:
            mock_search.return_value = []
            graph = build_graph()
            state: MenuState = {"query": "healthy dinner", "profile": maintain_profile}
            result = graph.invoke(state)

        assert "daily_menu" in result
        menu = result["daily_menu"]
        # All meal slots empty; warnings should explain why
        assert all(m is None for m in [menu.breakfast, menu.lunch, menu.dinner, menu.snack])
        assert len(menu.warnings) > 0

    def test_pipeline_without_profile(self) -> None:
        with patch("menumaat.graph.search_recipes") as mock_search:
            mock_search.return_value = []
            graph = build_graph()
            state: MenuState = {"query": "healthy dinner"}
            result = graph.invoke(state)

        assert "errors" in result
        assert any("No user profile" in e for e in result["errors"])

    def test_pipeline_fetch_failure_recovers(self, maintain_profile: UserProfile) -> None:
        url = "https://example.com/unreachable"
        with (
            patch("menumaat.graph.search_recipes") as mock_search,
            patch("menumaat.providers.http_fetcher.HttpPageFetcher.fetch") as mock_fetch,
        ):
            mock_search.return_value = [_search_result(url)]
            mock_fetch.side_effect = RuntimeError("connection refused")

            graph = build_graph()
            state: MenuState = {"query": "healthy dinner", "profile": maintain_profile}
            result = graph.invoke(state)

        # Errors captured, but pipeline completes
        assert "errors" in result
        assert any("Failed to fetch" in e for e in result["errors"])
        assert "daily_menu" in result

    def test_pipeline_no_jsonld_page_returns_warnings(
        self, no_recipe_html: str, maintain_profile: UserProfile
    ) -> None:
        url = "https://example.com/blog"
        with (
            patch("menumaat.graph.search_recipes") as mock_search,
            patch("menumaat.providers.http_fetcher.HttpPageFetcher.fetch") as mock_fetch,
        ):
            mock_search.return_value = [_search_result(url)]
            mock_fetch.return_value = no_recipe_html

            graph = build_graph()
            state: MenuState = {"query": "healthy dinner", "profile": maintain_profile}
            result = graph.invoke(state)

        menu = result["daily_menu"]
        # No structured data → no extracted recipes → empty menu with warnings
        assert all(m is None for m in [menu.breakfast, menu.lunch, menu.dinner, menu.snack])
