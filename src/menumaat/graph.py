"""LangGraph workflow definition for the Menumaat recipe agent."""

from __future__ import annotations

import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from menumaat.config import get_settings
from menumaat.models import DailyMenu, Recipe, UserProfile
from menumaat.nodes.assess import assess_recipe
from menumaat.nodes.categorize import categorize_recipe
from menumaat.nodes.compose_menu import compose_menu
from menumaat.nodes.extract import extract_recipe
from menumaat.nodes.nutrition import estimate_nutrition
from menumaat.nodes.search import search_recipes
from menumaat.providers.http_fetcher import HttpPageFetcher

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Graph state
# ---------------------------------------------------------------------------


class MenuState(TypedDict, total=False):
    query: str
    profile: UserProfile
    search_results: list[dict[str, str]]    # {title, url, snippet}
    raw_html: dict[str, str]                # url → html
    extracted_recipes: list[Recipe]
    assessed_recipes: list[Recipe]
    categorized_recipes: list[Recipe]
    nutrition_recipes: list[Recipe]
    daily_menu: DailyMenu
    errors: list[str]


# ---------------------------------------------------------------------------
# Node implementations (wrap individual node functions)
# ---------------------------------------------------------------------------


def node_search(state: MenuState) -> MenuState:
    query = state.get("query", "healthy dinner recipe")
    results = search_recipes(query)
    return {
        **state,
        "search_results": [
            {"title": r.title, "url": r.url, "snippet": r.snippet} for r in results
        ],
    }


def node_fetch_and_extract(state: MenuState) -> MenuState:
    settings = get_settings()
    fetcher = HttpPageFetcher(timeout=settings.fetch_timeout)
    results = state.get("search_results", [])
    recipes: list[Recipe] = []
    errors: list[str] = list(state.get("errors", []))

    for result in results:
        url = result["url"]
        try:
            html = fetcher.fetch(url)
            recipe = extract_recipe(html, source_url=url)
            if recipe:
                recipes.append(recipe)
            else:
                logger.debug("No recipe extracted from %s", url)
        except Exception as exc:
            msg = f"Failed to fetch/extract {url}: {exc}"
            logger.warning(msg)
            errors.append(msg)

    return {**state, "extracted_recipes": recipes, "errors": errors}


def node_assess(state: MenuState) -> MenuState:
    settings = get_settings()
    recipes = state.get("extracted_recipes", [])
    assessed = [assess_recipe(r, min_confidence=settings.min_recipe_confidence) for r in recipes]
    return {**state, "assessed_recipes": assessed}


def node_categorize(state: MenuState) -> MenuState:
    recipes = state.get("assessed_recipes", [])
    categorized = [categorize_recipe(r) for r in recipes]
    return {**state, "categorized_recipes": categorized}


def node_nutrition(state: MenuState) -> MenuState:
    recipes = state.get("categorized_recipes", [])
    with_nutrition = [estimate_nutrition(r) for r in recipes]
    return {**state, "nutrition_recipes": with_nutrition}


def node_compose(state: MenuState) -> MenuState:
    recipes = state.get("nutrition_recipes", [])
    profile = state.get("profile")
    if not profile:
        return {**state, "errors": state.get("errors", []) + ["No user profile provided"]}
    menu = compose_menu(recipes, profile)
    return {**state, "daily_menu": menu}


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------


def build_graph() -> CompiledStateGraph:
    """Construct and compile the LangGraph workflow."""
    builder: StateGraph = StateGraph(MenuState)

    builder.add_node("search", node_search)
    builder.add_node("extract", node_fetch_and_extract)
    builder.add_node("assess", node_assess)
    builder.add_node("categorize", node_categorize)
    builder.add_node("nutrition", node_nutrition)
    builder.add_node("compose", node_compose)

    builder.add_edge(START, "search")
    builder.add_edge("search", "extract")
    builder.add_edge("extract", "assess")
    builder.add_edge("assess", "categorize")
    builder.add_edge("categorize", "nutrition")
    builder.add_edge("nutrition", "compose")
    builder.add_edge("compose", END)

    return builder.compile()


# Singleton compiled graph — imported by CLI and tests
menu_graph = build_graph()
