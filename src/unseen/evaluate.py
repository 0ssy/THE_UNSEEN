import json
from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
)

from .agent import predict


LABELS = [
    "signal_detected",
    "missed_due_to_observation",
    "absence_supported_within_assumptions",
    "inconclusive",
]


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def main():
    base = Path(__file__).resolve().parents[2]
    data_dir = base / "data" / "processed"

    public = read_jsonl(data_dir / "scenarios.jsonl")
    hidden = read_jsonl(data_dir / "labels.jsonl")

    public_ids = {x["scenario_id"] for x in public}
    hidden_ids = {x["scenario_id"] for x in hidden}

    if public_ids != hidden_ids:
        raise ValueError(
            "Public scenarios and hidden labels do not have matching IDs."
        )

    truth_by_id = {
        row["scenario_id"]: row
        for row in hidden
    }

    outputs = [predict(case) for case in public]

    y_true = [
        truth_by_id[row["scenario_id"]]["label"]
        for row in outputs
    ]

    y_pred = [
        row["predicted_label"]
        for row in outputs
    ]

    y_object_present = [
        int(truth_by_id[row["scenario_id"]]["object_present"])
        for row in outputs
    ]

    probabilities = [
        row["probability_object_present"]
        for row in outputs
    ]

    print("\n========== THE UNSEEN BASELINE EVALUATION ==========")

    print(f"\nScenarios evaluated: {len(outputs)}")

    print(
        f"Accuracy: "
        f"{accuracy_score(y_true, y_pred):.4f}"
    )

    print(
        f"Balanced accuracy: "
        f"{balanced_accuracy_score(y_true, y_pred):.4f}"
    )

    print("\nClassification report:")

    print(
        classification_report(
            y_true,
            y_pred,
            labels=LABELS,
            zero_division=0,
        )
    )

    print("Confusion matrix:")

    print(
        confusion_matrix(
            y_true,
            y_pred,
            labels=LABELS,
        )
    )

    print(
        "\nObject-presence Brier score: "
        f"{brier_score_loss(y_object_present, probabilities):.4f}"
    )

    pred_path = data_dir / "baseline_predictions.jsonl"

    with pred_path.open("w", encoding="utf-8") as file:
        for row in outputs:
            file.write(json.dumps(row) + "\n")

    print(f"\nPredictions saved to: {pred_path}")
    print("\n====================================================")


if __name__ == "__main__":
    main()