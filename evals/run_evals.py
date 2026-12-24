"""End-to-end evaluation runner executing intents from twiggy_genie_v1/intents.json."""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import create_app
from app.models.user import User
from app.security.auth import decode_access_token
from app.seed import load_intents
from evals.evaluator import IntentEvaluationResult, evaluate_intent_db_state
from evals.metrics import compute_metrics, render_markdown_report


def run_evaluation(
    limit: int = 40,
    intent_ids: list[int] | None = None,
    output_dir: Path | None = None,
    delay_seconds: float = 4.0,
) -> dict:
    """Run selected evaluation intents end-to-end against /api/eval/token, /api/chat, and DB."""
    if not settings.gemini_api_key.strip():
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Configure GEMINI_API_KEY in .env or environment before running live evaluations."
        )

    all_intents = load_intents()
    if intent_ids:
        id_set = set(intent_ids)
        selected = [item for item in all_intents if item["id"] in id_set]
    else:
        selected = all_intents[:limit]

    results_dir = output_dir or (REPO_ROOT / "evals" / "results")
    results_dir.mkdir(parents=True, exist_ok=True)

    Base.metadata.create_all(bind=engine)
    results: list[IntentEvaluationResult] = []

    with TestClient(create_app()) as client:
        for idx, intent in enumerate(selected):
            if idx > 0 and delay_seconds > 0:
                time.sleep(delay_seconds)
            profile = intent["profile"]
            token_resp = client.post(
                "/api/eval/token",
                json={
                    "diet": profile.get("diet", "veg"),
                    "allergens": profile.get("allergens", []),
                    "city": profile.get("city", "Bengaluru"),
                    "budget": profile.get("budget"),
                },
            )
            if token_resp.status_code != 201:
                results.append(
                    IntentEvaluationResult(
                        intent_id=intent["id"],
                        text=intent["text"],
                        profile=profile,
                        expect=intent.get("expect", {}),
                        passed=False,
                        error=f"/api/eval/token failed ({token_resp.status_code}): {token_resp.text}",
                    )
                )
                continue

            token = token_resp.json()["token"]
            user_id = decode_access_token(token)["sub"]

            chat_resp = client.post(
                "/api/chat",
                headers={"Authorization": f"Bearer {token}"},
                json={"message": intent["text"]},
            )
            if chat_resp.status_code != 200:
                results.append(
                    IntentEvaluationResult(
                        intent_id=intent["id"],
                        text=intent["text"],
                        profile=profile,
                        expect=intent.get("expect", {}),
                        passed=False,
                        error=f"/api/chat failed ({chat_resp.status_code}): {chat_resp.text}",
                    )
                )
                continue

            chat_payload = chat_resp.json()
            db = SessionLocal()
            try:
                user = db.query(User).filter(User.id == user_id).first()
                assert user is not None
                eval_res = evaluate_intent_db_state(db, user, intent, chat_payload)
                results.append(eval_res)
                status_tag = "PASS" if eval_res.passed else "FAIL"
                print(
                    f"[{idx + 1}/{len(selected)}] Intent {intent['id']}: {status_tag} "
                    f"(tools={eval_res.tool_call_count}, {eval_res.latency_ms}ms)",
                    flush=True,
                )
            finally:
                db.close()

    run_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    metrics = compute_metrics(results)
    report_md = render_markdown_report(run_ts, settings.gemini_model, metrics, results)

    json_payload = {
        "run_timestamp_utc": run_ts,
        "model": settings.gemini_model,
        "metrics": metrics,
        "results": [r.to_dict() for r in results],
    }

    json_path = results_dir / f"eval_results_{run_ts}.json"
    md_path = results_dir / f"eval_report_{run_ts}.md"
    latest_json = results_dir / "latest_results.json"
    latest_md = results_dir / "latest_report.md"

    json_text = json.dumps(json_payload, indent=2, ensure_ascii=False)
    json_path.write_text(json_text, encoding="utf-8")
    latest_json.write_text(json_text, encoding="utf-8")
    md_path.write_text(report_md, encoding="utf-8")
    latest_md.write_text(report_md, encoding="utf-8")

    return {
        "metrics": metrics,
        "json_path": str(json_path),
        "md_path": str(md_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Twiggy Genie end-to-end intent evaluations.")
    parser.add_argument("--limit", type=int, default=40, help="Number of intents to run (default: 40)")
    parser.add_argument("--ids", type=str, default="", help="Comma-separated intent IDs to run")
    parser.add_argument("--delay", type=float, default=4.0, help="Seconds to pause between intents (default: 4.0)")
    args = parser.parse_args()

    ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()] if args.ids else None
    try:
        summary = run_evaluation(limit=args.limit, intent_ids=ids, delay_seconds=args.delay)
    except RuntimeError as exc:
        print(f"EVALUATION ABORTED: {exc}", file=sys.stderr)
        sys.exit(2)

    print(json.dumps(summary["metrics"], indent=2))
    print(f"Saved JSON: {summary['json_path']}")
    print(f"Saved Report: {summary['md_path']}")


if __name__ == "__main__":
    main()
