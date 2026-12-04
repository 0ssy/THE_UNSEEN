
import json
from pathlib import Path

import joblib
import numpy as np

from sklearn.metrics import accuracy_score, brier_score_loss


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def main():
    base = Path(__file__).resolve().parents[2]

    data_dir = base / "data" / "processed"
    model_path = base / "models" / "object_presence_rf_v3.joblib"

    public = read_jsonl(data_dir / "scenarios.jsonl")
    hidden = read_jsonl(data_dir / "labels.jsonl")

    hidden_by_id = {
        row["scenario_id"]: row
        for row in hidden
    }

    if len(hidden_by_id) != len(hidden):
        raise ValueError("Duplicate scenario IDs.")

    if {row["scenario_id"] for row in public} != set(hidden_by_id):
        raise ValueError("Public and hidden IDs do not match.")

    saved = joblib.load(model_path)
    model = saved["model"]
    features = saved["features"]

    X = np.array([
        [float(row[feature]) for feature in features]
        for row in public
    ])

    y_true = np.array([
        int(hidden_by_id[row["scenario_id"]]["object_present"])
        for row in public
    ])

    probabilities = model.predict_proba(X)[:, 1]

    # Confidence is the probability assigned to the more likely class.
    confidence = np.maximum(probabilities, 1 - probabilities)

    thresholds = [0.50, 0.60, 0.70, 0.80, 0.90]

    print("\n======= THE UNSEEN V3 ABSTENTION EVALUATION =======")
    print(f"Total scenarios: {len(y_true)}")
    print(f"Overall Brier score: {brier_score_loss(y_true, probabilities):.4f}")

    print("\n--- Selective prediction results ---")
    print(
        f"{'Threshold':<12}"
        f"{'Coverage':<13}"
        f"{'Abstention':<14}"
        f"{'Accuracy':<12}"
        f"{'Accepted':<10}"
    )

    for threshold in thresholds:
        accepted = confidence >= threshold

        accepted_count = int(np.sum(accepted))
        coverage = accepted_count / len(y_true)
        abstention = 1 - coverage

        if accepted_count:
            predictions = (probabilities[accepted] >= 0.5).astype(int)
            accuracy = accuracy_score(y_true[accepted], predictions)
            accuracy_text = f"{accuracy:.4f}"
        else:
            accuracy_text = "N/A"

        print(
            f"{threshold:<12.2f}"
            f"{coverage:<13.2%}"
            f"{abstention:<14.2%}"
            f"{accuracy_text:<12}"
            f"{accepted_count:<10}"
        )

    print("\n--- Confidence distribution ---")

    bins = [
        (0.50, 0.60),
        (0.60, 0.70),
        (0.70, 0.80),
        (0.80, 0.90),
        (0.90, 1.001),
    ]

    for lower, upper in bins:
        selected = (confidence >= lower) & (confidence < upper)
        count = int(np.sum(selected))

        if count == 0:
            continue

        predictions = (probabilities[selected] >= 0.5).astype(int)
        accuracy = accuracy_score(y_true[selected], predictions)

        print(
            f"Confidence {lower:.2f}-{min(upper, 1.0):.2f}: "
            f"{count} scenarios, accuracy={accuracy:.4f}"
        )

    print("\n===================================================")


if __name__ == "__main__":
    main()
