
import json
from pathlib import Path

import joblib
import numpy as np

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)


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
    model_path = base / "models" / "object_presence_rf_v3.joblib"

    if not model_path.exists():
        raise FileNotFoundError(
            f"V3 model not found: {model_path}"
        )

    public = read_jsonl(data_dir / "scenarios.jsonl")
    hidden = read_jsonl(data_dir / "labels.jsonl")

    hidden_by_id = {
        row["scenario_id"]: row
        for row in hidden
    }

    if len(hidden_by_id) != len(hidden):
        raise ValueError("Duplicate scenario IDs in hidden labels.")

    public_ids = {row["scenario_id"] for row in public}

    if len(public_ids) != len(public):
        raise ValueError("Duplicate IDs in public scenarios.")

    if public_ids != set(hidden_by_id):
        raise ValueError("Public and hidden scenario IDs do not match.")

    saved = joblib.load(model_path)

    if saved.get("version") != "v3":
        raise ValueError("The loaded model is not a V3 model.")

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
    predictions = (probabilities >= 0.5).astype(int)

    print("\n======= THE UNSEEN V3 INDEPENDENT EVALUATION =======")
    print(f"Evaluation scenarios: {len(public)}")

    print(f"Accuracy: {accuracy_score(y_true, predictions):.4f}")

    print(
        "Balanced accuracy: "
        f"{balanced_accuracy_score(y_true, predictions):.4f}"
    )

    print(f"ROC AUC: {roc_auc_score(y_true, probabilities):.4f}")

    print(f"Brier score: {brier_score_loss(y_true, probabilities):.4f}")

    print("\nClassification report:")

    print(
        classification_report(
            y_true,
            predictions,
            labels=[0, 1],
            target_names=["object_absent", "object_present"],
            zero_division=0,
        )
    )

    print("Confusion matrix:")

    print(confusion_matrix(y_true, predictions, labels=[0, 1]))

    print("\n====================================================")


if __name__ == "__main__":
    main()
