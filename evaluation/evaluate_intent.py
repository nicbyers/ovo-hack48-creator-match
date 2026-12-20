
import json
import statistics
import time

from collections import Counter
from pathlib import Path

from backend.services.intent import (
    generate_intent_raw,
    validate_prediction,
)


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT / "data" / "local_training"
    / "creator_intent_validation.jsonl"
)

OUTPUT = ROOT / "evaluation" / "intent_metrics.json"

LABELS = [
    "acceptance",
    "rejection",
    "counteroffer",
    "question",
]


def main():

    rows = [
        json.loads(line)
        for line in DATASET.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]

    confusion = {
        label: Counter()
        for label in LABELS
    }

    model_ids = set()
    latencies = []

    valid_json = 0
    valid_predictions = 0
    correct = 0
    api_errors = 0

    for index, row in enumerate(rows, start=1):

        message = row["prompt"].split(
            "Latest creator response:\n", 1
        )[1]

        expected = json.loads(
            row["completion"]
        )["intent"]

        predicted = "needs_review"

        started = time.perf_counter()

        try:
            raw, model_id = generate_intent_raw(message)
            model_ids.add(model_id)

        except Exception as error:
            api_errors += 1
            predicted = "api_error"

            print(
                f"API error on row {index}: "
                f"{type(error).__name__}",
                flush=True,
            )

        else:
            latencies.append(
                time.perf_counter() - started
            )

            try:
                json.loads(raw)
                valid_json += 1

                prediction = validate_prediction(raw, message)
                predicted = prediction.intent
                valid_predictions += 1

            except ValueError:
                predicted = "needs_review"

        confusion[expected][predicted] += 1

        if predicted == expected:
            correct += 1

        print(
            f"[{index}/{len(rows)}] "
            f"Expected: {expected} | Predicted: {predicted}",
            flush=True,
        )

    per_class = {}

    for label in LABELS:

        tp = confusion[label][label]

        fp = sum(
            confusion[other][label]
            for other in LABELS
            if other != label
        )

        fn = sum(confusion[label].values()) - tp

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0
        )

        per_class[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": sum(confusion[label].values()),
        }

    false_acceptances = sum(
        confusion[label]["acceptance"]
        for label in LABELS
        if label != "acceptance"
    )

    non_acceptance_total = sum(
        sum(confusion[label].values())
        for label in LABELS
        if label != "acceptance"
    )

    metrics = {
        "dataset": "held-out synthetic validation",
        "model_ids": sorted(model_ids),
        "examples": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 4),
        "valid_json_rate": round(valid_json / len(rows), 4),
        "validated_prediction_rate": round(
            valid_predictions / len(rows), 4
        ),
        "macro_f1": round(
            sum(
                values["f1"]
                for values in per_class.values()
            ) / len(LABELS),
            4,
        ),
        "api_errors": api_errors,
        "false_acceptances": false_acceptances,
        "false_acceptance_rate": round(
            false_acceptances / non_acceptance_total,
            4,
        ) if non_acceptance_total else None,
        "median_response_seconds": round(
            statistics.median(latencies), 3
        ) if latencies else None,
        "per_class": per_class,
        "confusion_matrix": {
            label: dict(counts)
            for label, counts in confusion.items()
        },
    }

    OUTPUT.write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(metrics, indent=2))
    print(f"\nResults saved to {OUTPUT}")


if __name__ == "__main__":
    main()
