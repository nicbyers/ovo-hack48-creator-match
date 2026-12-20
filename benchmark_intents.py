"""Benchmark a provider on the separate synthetic reply-intent test set."""
import argparse
import json
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, choices=("hosted", "local", "local-base"))
    parser.add_argument("--output", type=Path, help="New results JSON path")
    args = parser.parse_args()
    os.environ["INTENT_PROVIDER"] = args.provider

    from backend.services.intent import classify_intent
    from data.synthetic.evaluate import reply_eval

    cases = json.loads((ROOT / "data/synthetic/reply_intent_cases.json").read_text())
    path = args.output or ROOT / "benchmark_results" / (args.provider + ".json")
    if path.exists():
        raise SystemExit(f"Output already exists; choose a new --output path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, case in enumerate(cases, start=1):
        t = time.monotonic()
        try:
            # Only the message is given to the real classifier.
            result = classify_intent(case["message"])
            row = {"id": case["id"], **result.model_dump()}
        except Exception as error:
            row = {"id": case["id"], "error": type(error).__name__}
        row["latency_seconds"] = round(time.monotonic() - t, 3)
        rows.append(row)
        print(f"{i}/{len(cases)} {case['id']}: {row.get('intent') or row.get('validation_status') or row.get('error')}; {row['latency_seconds']}s", flush=True)
        # Save progress after each case so interrupted runs are inspectable.
        path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    # Empty / structurally invalid predictions are scored as incorrect.
    valid = [r for r in rows if r.get("validation_status") == "valid"]
    metrics = reply_eval(valid)
    metrics["provider"] = args.provider
    metrics["returned_model_ids"] = sorted({r["model_id"] for r in rows if r.get("model_id")})
    metrics["total_attempts"] = len(rows)
    metrics["valid_predictions"] = len(valid)
    metrics["errors"] = sum("error" in r for r in rows)
    metrics["average_latency_seconds"] = round(sum(r["latency_seconds"] for r in rows)/len(rows), 3)
    print(json.dumps(metrics, indent=2))
    print("Saved:", path)
    report = path.with_suffix(".metrics.json")
    if report.exists():
        raise SystemExit(f"Metrics path already exists: {report}")
    report.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
