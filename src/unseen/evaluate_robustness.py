
import json
from pathlib import Path

import joblib
import numpy as np

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    roc_auc_score,
)


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def evaluate_group(name, indices, y_true, probabilities):
    if len(indices) == 0:
        print(f"\n{name}: No scenarios")
        return

    actual = y_true[indices]
    predicted_probabilities = probabilities[indices]
    predictions = (predicted_probabilities >= 0.5).astype(int)

    print(f"\n{name}")
    print(f"Scenarios: {len(indices)}")
    print(f"Accuracy: {accuracy_score(actual, predictions):.4f}")
    print(
        "Balanced accuracy: "
        f"{balanced_accuracy_score(actual, predictions):.4f}"
    )
    print(
        f"Brier score: "
        f"{brier_score_loss(actual, predicted_probabilities):.4f}"
    )

    if len(np.unique(actual)) == 2:
        print(
            f"ROC AUC: "
            f"{roc_auc_score(actual, predicted_probabilities):.4f}"
        )
    else:
        print("ROC AUC: Not available (only one class present)")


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

    adequate = np.array([
        int(hidden_by_id[row["scenario_id"]]["adequate_observation"])
        for row in public
    ])

    noise = np.array([
        float(row["noise_level"])
        for row in public
    ])

    print("\n======= THE UNSEEN V3 ROBUSTNESS TEST =======")

    evaluate_group(
        "Adequate observations",
        np.where(adequate == 1)[0],
        y_true,
        probabilities,
    )

    evaluate_group(
        "Inadequate observations",
        np.where(adequate == 0)[0],
        y_true,
        probabilities,
    )

    evaluate_group(
        "Low noise (<= 0.15)",
        np.where(noise <= 0.15)[0],
        y_true,
        probabilities,
    )

    evaluate_group(
        "Moderate noise (> 0.15 and <= 0.25)",
        np.where((noise > 0.15) & (noise <= 0.25))[0],
        y_true,
        probabilities,
    )

    evaluate_group(
        "High noise (> 0.25)",
        np.where(noise > 0.25)[0],
        y_true,
        probabilities,
    )

    print("\n=============================================")


if __name__ == "__main__":
    main()
