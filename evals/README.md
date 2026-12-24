# Twiggy Genie Evaluation Engine

End-to-end evaluation harness for the 40 scenarios in [`twiggy_genie_v1/intents.json`](../twiggy_genie_v1/intents.json).

## How It Works
1. Provisions a fresh isolated user per intent via `POST /api/eval/token`.
2. Sends the natural-language request to `POST /api/chat` (genuine Gemini function calling + real backend/MCP services).
3. Inspects the actual SQLAlchemy database (`carts`, `cart_items`, `orders`, `order_confirmations`) and tool traces via `evals/evaluator.py`.
4. Computes task success rate, constraint violations, allergen safety, dietary safety, budget compliance, tool calls per task, average latency, and estimated Gemini API cost (`evals/metrics.py`).
5. Writes reproducible JSON and Markdown reports into `evals/results/`.

## Running Evaluations
Set `GEMINI_API_KEY` in `.env` or your environment, then run from the project root:

```bash
python evals/run_evals.py --limit 40
```

Run a subset (minimum 25 required by competition rules):

```bash
python evals/run_evals.py --limit 25
```
