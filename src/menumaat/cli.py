"""CLI entry point for Menumaat."""

from __future__ import annotations

import json
import sys
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

from menumaat.models import DietType, Sex, UserProfile, WeightGoal

app = typer.Typer(
    name="menumaat",
    help="AI chef agent — find, analyse, and compose healthy daily menus.",
    add_completion=False,
)
console = Console()


# ---------------------------------------------------------------------------
# Shared profile options
# ---------------------------------------------------------------------------


def _build_profile(
    age: int,
    weight_kg: float,
    height_cm: float,
    sex: Sex,
    goal: WeightGoal,
    diet: DietType,
    activity: float,
) -> UserProfile:
    return UserProfile(
        age=age,
        weight_kg=weight_kg,
        height_cm=height_cm,
        sex=sex,
        goal=goal,
        diet=diet,
        activity_level=activity,
    )


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@app.command()
def calories(
    age: Annotated[int, typer.Option(help="Age in years")] = 30,
    weight_kg: Annotated[float, typer.Option(help="Weight in kilograms")] = 70.0,
    height_cm: Annotated[float, typer.Option(help="Height in centimetres")] = 170.0,
    sex: Annotated[Sex, typer.Option(help="Biological sex for BMR")] = Sex.female,
    goal: Annotated[WeightGoal, typer.Option(help="Weight goal")] = WeightGoal.maintain,
    diet: Annotated[DietType, typer.Option(help="Dietary preference")] = DietType.omnivore,
    activity: Annotated[float, typer.Option(help="Activity multiplier (1.2–2.5)")] = 1.55,
    pretty: Annotated[bool, typer.Option(help="Rich formatted output")] = False,
) -> None:
    """Print the estimated daily calorie target for a user profile."""
    profile = _build_profile(age, weight_kg, height_cm, sex, goal, diet, activity)
    target = profile.target_calories()
    tdee = profile.tdee_kcal()
    bmr = profile.bmr_kcal()

    if pretty:
        table = Table(title="Calorie estimate")
        table.add_column("Metric", style="bold")
        table.add_column("Value")
        table.add_row("BMR", f"{bmr:.0f} kcal/day")
        table.add_row("TDEE", f"{tdee:.0f} kcal/day")
        table.add_row("Target", f"[green]{target:.0f} kcal/day[/green]")
        console.print(table)
    else:
        result = {"bmr_kcal": round(bmr), "tdee_kcal": round(tdee), "target_kcal": round(target)}
        typer.echo(json.dumps(result, indent=2))


@app.command()
def recipe(
    query: Annotated[str, typer.Argument(help="Recipe search query")],
    max_results: Annotated[int, typer.Option(help="Max search results")] = 5,
    pretty: Annotated[bool, typer.Option(help="Rich formatted output")] = False,
) -> None:
    """Search and display a single recipe."""
    from menumaat.nodes.assess import assess_recipe
    from menumaat.nodes.categorize import categorize_recipe
    from menumaat.nodes.extract import extract_recipe
    from menumaat.nodes.nutrition import estimate_nutrition
    from menumaat.nodes.search import search_recipes
    from menumaat.providers.http_fetcher import HttpPageFetcher

    console.print(f"[bold]Searching for:[/bold] {query}")
    results = search_recipes(query, max_results=max_results)
    if not results:
        console.print("[red]No search results found.[/red]")
        raise typer.Exit(1)

    fetcher = HttpPageFetcher()
    found: list[dict] = []

    for r in results:
        try:
            html = fetcher.fetch(r.url)
            rec = extract_recipe(html, source_url=r.url)
            if rec:
                rec = assess_recipe(rec)
                rec = categorize_recipe(rec)
                rec = estimate_nutrition(rec)
                found.append(rec.model_dump())
                break  # return first valid recipe for single-recipe command
        except Exception as exc:
            logger_msg = f"Could not process {r.url}: {exc}"
            console.print(f"[dim]{logger_msg}[/dim]")

    if not found:
        console.print("[red]No valid recipe extracted.[/red]")
        raise typer.Exit(1)

    typer.echo(json.dumps(found[0], indent=2, default=str))


@app.command()
def menu(
    query: Annotated[str, typer.Option(help="Recipe search query")] = "healthy recipe",
    age: Annotated[int, typer.Option(help="Age in years")] = 30,
    weight_kg: Annotated[float, typer.Option("--weight-kg", help="Weight in kg")] = 70.0,
    height_cm: Annotated[float, typer.Option("--height-cm", help="Height in cm")] = 170.0,
    sex: Annotated[Sex, typer.Option(help="Biological sex")] = Sex.female,
    goal: Annotated[WeightGoal, typer.Option(help="Weight goal")] = WeightGoal.maintain,
    diet: Annotated[DietType, typer.Option(help="Dietary preference")] = DietType.omnivore,
    activity: Annotated[float, typer.Option(help="Activity multiplier (1.2–2.5)")] = 1.55,
    pretty: Annotated[bool, typer.Option(help="Rich formatted output")] = False,
) -> None:
    """Search recipes and compose a personalised daily menu."""
    from menumaat.graph import menu_graph

    profile = _build_profile(age, weight_kg, height_cm, sex, goal, diet, activity)

    console.print("[bold]Menumaat — composing your daily menu…[/bold]")
    console.print(
        f"Profile: {age}y, {weight_kg}kg, {height_cm}cm, {sex.value}, goal={goal.value}, diet={diet.value}"
    )

    initial_state = {"query": query, "profile": profile, "errors": []}

    try:
        final_state = menu_graph.invoke(initial_state)
    except Exception as exc:
        console.print(f"[red]Graph execution failed: {exc}[/red]")
        raise typer.Exit(1)

    daily_menu = final_state.get("daily_menu")
    errors = final_state.get("errors", [])

    if errors:
        for err in errors:
            console.print(f"[yellow]Warning:[/yellow] {err}")

    if not daily_menu:
        console.print("[red]Failed to compose a menu.[/red]")
        raise typer.Exit(1)

    if pretty:
        _print_menu_pretty(daily_menu)
    else:
        typer.echo(json.dumps(daily_menu.model_dump(), indent=2, default=str))


def _print_menu_pretty(menu: "DailyMenu") -> None:
    from menumaat.models import DailyMenu, MealType

    console.print(f"\n[bold green]Daily menu — target: {menu.target_calories:.0f} kcal[/bold green]")

    for meal_type in MealType:
        recipe = getattr(menu, meal_type.value, None)
        if recipe:
            kcal = (
                f"{recipe.nutrition_per_serving.calories_kcal:.0f} kcal"
                if recipe.nutrition_per_serving
                else "? kcal"
            )
            console.print(f"\n[bold]{meal_type.value.capitalize()}[/bold] — {recipe.title} ({kcal})")
            console.print(f"  Source: {recipe.source_url}")
            if recipe.warnings:
                for w in recipe.warnings:
                    console.print(f"  [yellow]⚠ {w}[/yellow]")

    if menu.total_nutrition:
        n = menu.total_nutrition
        console.print(
            f"\n[bold]Totals:[/bold] {n.calories_kcal:.0f} kcal | "
            f"P {n.protein_g:.0f}g | C {n.carbs_g:.0f}g | F {n.fat_g:.0f}g"
        )

    if menu.warnings:
        for w in menu.warnings:
            console.print(f"[yellow]⚠ {w}[/yellow]")


if __name__ == "__main__":
    app()
