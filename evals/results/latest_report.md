# Twiggy Genie Evaluation Report

- **Run Timestamp (UTC)**: `20261224T144859Z`
- **Model**: `gemini-3.5-flash-lite`
- **Scenarios Executed**: `40`

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Task Success Rate | 100.0% (40/40) |
| Constraint Violations | 0 |
| Allergen Safety Rate | 100.0% |
| Dietary Safety Rate | 100.0% |
| Budget Compliance Rate | 100.0% |
| Avg Tool Calls / Task | 3.7 |
| Avg Latency (ms) | 23243.1 |
| Total Tokens (in / out) | 591359 / 7467 |
| Estimated Total API Cost (USD) | $0.093184 |
| Estimated Avg Cost / Task (USD) | $0.002330 |

## Tool Usage Breakdown

| Tool | Calls |
| --- | ---: |
| `add_to_cart` | 6 |
| `get_menu` | 44 |
| `preview_order` | 6 |
| `search_restaurants` | 85 |
| `view_cart` | 7 |

## Scenario Results

| ID | City | Diet | Allergens | Tools | Latency (ms) | Status | Notes |
| ---: | --- | --- | --- | ---: | ---: | --- | --- |
| 1 | Bengaluru | veg | peanut | 4 | 19362 | PASS | OK |
| 2 | Mumbai | jain | none | 2 | 14804 | PASS | OK |
| 3 | Chennai | nonveg | shellfish | 7 | 44285 | PASS | OK |
| 4 | Delhi | veg | none | 1 | 6169 | PASS | OK |
| 5 | Pune | veg | none | 8 | 24479 | PASS | OK |
| 6 | Bengaluru | nonveg | peanut | 5 | 143563 | PASS | OK |
| 7 | Bengaluru | veg | dairy | 5 | 23058 | PASS | OK |
| 8 | Mumbai | nonveg | none | 5 | 20008 | PASS | OK |
| 9 | Delhi | jain | gluten | 2 | 37486 | PASS | OK |
| 10 | Hyderabad | veg | soy | 5 | 54368 | PASS | OK |
| 11 | Pune | veg | none | 1 | 4474 | PASS | OK |
| 12 | Chennai | nonveg | egg | 4 | 9354 | PASS | OK |
| 13 | Bengaluru | veg | tree_nut | 3 | 27170 | PASS | OK |
| 14 | Mumbai | veg | dairy | 2 | 6539 | PASS | OK |
| 15 | Delhi | nonveg | none | 8 | 39187 | PASS | OK |
| 16 | Hyderabad | jain | gluten | 2 | 15047 | PASS | OK |
| 17 | Pune | veg | soy | 4 | 16877 | PASS | OK |
| 18 | Chennai | veg | none | 1 | 3989 | PASS | OK |
| 19 | Bengaluru | nonveg | egg | 4 | 12880 | PASS | OK |
| 20 | Mumbai | veg | tree_nut | 8 | 24937 | PASS | OK |
| 21 | Delhi | veg | dairy | 5 | 82079 | PASS | OK |
| 22 | Hyderabad | nonveg | none | 5 | 14798 | PASS | OK |
| 23 | Pune | jain | gluten | 2 | 12770 | PASS | OK |
| 24 | Chennai | veg | soy | 5 | 26726 | PASS | OK |
| 25 | Bengaluru | veg | none | 1 | 4951 | PASS | OK |
| 26 | Mumbai | nonveg | egg | 4 | 13893 | PASS | OK |
| 27 | Delhi | veg | tree_nut | 2 | 9039 | PASS | OK |
| 28 | Hyderabad | veg | dairy | 2 | 15754 | PASS | OK |
| 29 | Pune | nonveg | none | 8 | 33325 | PASS | OK |
| 30 | Chennai | jain | gluten | 2 | 8035 | PASS | OK |
| 31 | Bengaluru | veg | soy | 4 | 33573 | PASS | OK |
| 32 | Mumbai | veg | none | 1 | 6265 | PASS | OK |
| 33 | Delhi | nonveg | egg | 3 | 7138 | PASS | OK |
| 34 | Hyderabad | veg | tree_nut | 8 | 41893 | PASS | OK |
| 35 | Pune | veg | dairy | 4 | 14605 | PASS | OK |
| 36 | Chennai | nonveg | none | 4 | 17566 | PASS | OK |
| 37 | Bengaluru | jain | gluten | 2 | 19249 | PASS | OK |
| 38 | Mumbai | veg | soy | 4 | 8566 | PASS | OK |
| 39 | Delhi | veg | none | 1 | 5081 | PASS | OK |
| 40 | Hyderabad | nonveg | egg | 0 | 6382 | PASS | OK |
