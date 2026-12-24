"""Aggregation metrics and Markdown report generator for evaluation runs."""

from collections import Counter
from typing import Any

from evals.evaluator import IntentEvaluationResult


def compute_metrics(results: list[IntentEvaluationResult]) -> dict[str, Any]:
    """Compute all 8 competition evaluation metrics from actual run outcomes."""
    total = len(results)
    if total == 0:
        return {
            "total_intents": 0,
            "passed_count": 0,
            "failed_count": 0,
            "task_success_rate_pct": 0.0,
            "total_constraint_violations": 0,
            "allergen_safety_rate_pct": 0.0,
            "dietary_safety_rate_pct": 0.0,
            "budget_compliance_rate_pct": 0.0,
            "avg_tool_calls_per_task": 0.0,
            "avg_latency_ms": 0.0,
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_estimated_cost_usd": 0.0,
            "avg_estimated_cost_usd": 0.0,
            "tool_usage_counts": {},
        }

    passed = sum(1 for r in results if r.passed and not r.error)
    allergen_ok = sum(1 for r in results if r.allergen_safe and not r.error)
    diet_ok = sum(1 for r in results if r.diet_safe and not r.error)
    budget_ok = sum(1 for r in results if r.budget_compliant and not r.error)
    total_violations = sum(len(r.violations) for r in results)

    total_tools = sum(r.tool_call_count for r in results)
    total_latency = sum(r.latency_ms for r in results)
    total_pt = sum(r.prompt_tokens for r in results)
    total_ct = sum(r.completion_tokens for r in results)
    total_cost = round(sum(r.estimated_cost_usd for r in results), 6)

    tool_counts = Counter(name for r in results for name in r.tool_names if name)

    return {
        "total_intents": total,
        "passed_count": passed,
        "failed_count": total - passed,
        "task_success_rate_pct": round((passed / total) * 100.0, 2),
        "total_constraint_violations": total_violations,
        "allergen_safety_rate_pct": round((allergen_ok / total) * 100.0, 2),
        "dietary_safety_rate_pct": round((diet_ok / total) * 100.0, 2),
        "budget_compliance_rate_pct": round((budget_ok / total) * 100.0, 2),
        "avg_tool_calls_per_task": round(total_tools / total, 2),
        "avg_latency_ms": round(total_latency / total, 1),
        "total_prompt_tokens": total_pt,
        "total_completion_tokens": total_ct,
        "total_estimated_cost_usd": total_cost,
        "avg_estimated_cost_usd": round(total_cost / total, 6),
        "tool_usage_counts": dict(tool_counts),
    }


def render_markdown_report(
    run_timestamp: str,
    model_name: str,
    metrics: dict[str, Any],
    results: list[IntentEvaluationResult],
) -> str:
    """Render a transparent Markdown evaluation report."""
    lines = [
        "# Twiggy Genie Evaluation Report",
        "",
        f"- **Run Timestamp (UTC)**: `{run_timestamp}`",
        f"- **Model**: `{model_name}`",
        f"- **Scenarios Executed**: `{metrics['total_intents']}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Task Success Rate | {metrics['task_success_rate_pct']}% ({metrics['passed_count']}/{metrics['total_intents']}) |",
        f"| Constraint Violations | {metrics['total_constraint_violations']} |",
        f"| Allergen Safety Rate | {metrics['allergen_safety_rate_pct']}% |",
        f"| Dietary Safety Rate | {metrics['dietary_safety_rate_pct']}% |",
        f"| Budget Compliance Rate | {metrics['budget_compliance_rate_pct']}% |",
        f"| Avg Tool Calls / Task | {metrics['avg_tool_calls_per_task']} |",
        f"| Avg Latency (ms) | {metrics['avg_latency_ms']} |",
        f"| Total Tokens (in / out) | {metrics['total_prompt_tokens']} / {metrics['total_completion_tokens']} |",
        f"| Estimated Total API Cost (USD) | ${metrics['total_estimated_cost_usd']:.6f} |",
        f"| Estimated Avg Cost / Task (USD) | ${metrics['avg_estimated_cost_usd']:.6f} |",
        "",
        "## Tool Usage Breakdown",
        "",
        "| Tool | Calls |",
        "| --- | ---: |",
    ]
    for tool_name, count in sorted(metrics.get("tool_usage_counts", {}).items()):
        lines.append(f"| `{tool_name}` | {count} |")

    lines.extend(
        [
            "",
            "## Scenario Results",
            "",
            "| ID | City | Diet | Allergens | Tools | Latency (ms) | Status | Notes |",
            "| ---: | --- | --- | --- | ---: | ---: | --- | --- |",
        ]
    )
    for r in results:
        allergens = ", ".join(r.profile.get("allergens") or []) or "none"
        status_txt = "PASS" if (r.passed and not r.error) else "FAIL"
        notes = r.error or ("; ".join(r.violations) if r.violations else "OK")
        notes = notes.replace("|", "\\|").replace("\n", " ")[:120]
        lines.append(
            f"| {r.intent_id} | {r.profile.get('city', '')} | {r.profile.get('diet', '')} | "
            f"{allergens} | {r.tool_call_count} | {r.latency_ms} | {status_txt} | {notes} |"
        )
    lines.append("")
    return "\n".join(lines)
