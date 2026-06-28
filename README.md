# Menumaat — AI Recipe & Daily Menu Agent

Menumaat ("menu friend" in Dutch) is an AI agent that acts as a personal chef and dietitian.
It searches the web for healthy recipes, evaluates and categorises them, scales portions to hit
your calorie target, and composes balanced daily menus tailored to your goal (lose weight, maintain,
gain muscle, bulk for fitness).

## Architecture

```
User profile + query
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│                     LangGraph workflow                    │
│                                                           │
│  search ──► extract ──► assess ──► categorize             │
│                                       │                   │
│                               nutrition ──► scale         │
│                                               │           │
│                                         compose_menu      │
└───────────────────────────────────────────────────────────┘
        │
        ▼
  Daily menu JSON  (breakfast / lunch / dinner / snack)
```

Each node is a pure function operating on typed `GraphState`; rejections carry reasons so
the workflow can retry or fall back gracefully.

### Key design decisions

- **LangGraph** — gives us observable, branch-able state with retry routing and rejection tracking.
- **DuckDuckGo** — free, no API key required for basic search; provider interface is replaceable.
- **JSON-LD / Schema.org** — structured recipe data preferred over raw HTML scraping.
- **Deterministic nutrition** — calorie arithmetic is never delegated to an LLM; only extraction
  and heuristic scoring use AI assistance.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # fill in ANTHROPIC_API_KEY if you want LLM-assisted extraction
```

## Usage

```bash
# Find a daily menu for a 30-year-old woman, 70 kg, goal: lose weight
menumaat menu \
  --age 30 --weight-kg 70 --height-cm 165 --sex female \
  --goal lose_weight \
  --diet vegan \
  --query "Mediterranean dinner"

# Search and inspect a single recipe
menumaat recipe "Thai green curry"

# Print a user's estimated calorie target only
menumaat calories --age 30 --weight-kg 70 --height-cm 165 --sex female --goal lose_weight
```

Output is JSON by default; pass `--pretty` for a Rich-formatted table.

## Dietary categories supported

| Category        | Values                                    |
|-----------------|-------------------------------------------|
| Protein source  | `meat`, `fish`, `eggs`, `dairy`, `legumes`, `tofu`, `other` |
| Diet            | `omnivore`, `vegetarian`, `vegan`, `pescatarian` |
| Cooking time    | `quick` (≤20 min), `medium` (21–45 min), `long` (>45 min) |
| Meal type       | `breakfast`, `lunch`, `dinner`, `snack`   |

## Roadmap / future additions

The following features are explicitly out of scope for the MVP but are strong candidates for
subsequent iterations:

- **Allergen tracking** — user exclusion list cross-checked against parsed ingredients.
- **Pantry matching** — prefer recipes that reuse ingredients already on hand to reduce waste.
- **Budget constraints** — rank recipes by estimated cost per serving (requires price data source).
- **Seasonality** — boost recipes whose key ingredients are in season locally.
- **Leftovers planning** — schedule dishes whose leftovers feed into tomorrow's lunch.
- **Ingredient substitutions** — swap unavailable items for close nutritional equivalents.
- **Micronutrient tracking** — vitamins, minerals, fibre alongside macro targets.
- **User feedback learning** — thumbs-up/down per recipe refines future recommendations.
- **Meal-prep batching** — cluster meals that can be batch-cooked on one day.

## Limitations & ethics

- Recipe scraping must respect robots.txt; always attribute source URLs.
- Nutrition estimates are approximations; do not treat them as medical advice.
- This tool is planning assistance, **not** a replacement for a registered dietitian.
- Calorie scaling does not guarantee safe weight-loss rates or balanced micronutrients.
