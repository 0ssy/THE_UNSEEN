
import json
from pathlib import Path

import joblib
import numpy as np

from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split


FEATURES = [
    "observed_fraction",
    "relative_sensitivity",
    "noise_level",
    "event_coverage",
    "snr_proxy",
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

    data_dir = base / "data" / "training" / "v3"
    model_dir = base / "models"
    model_dir.mkdir(parents=True, exist_ok=True)

    public = read_jsonl(data_dir / "scenarios.jsonl")
    hidden = read_jsonl(data_dir / "labels.jsonl")

    hidden_by_id = {
        row["scenario_id"]: row
        for row in hidden
    }

    if len(hidden_by_id) != len(hidden):
        raise ValueError("Duplicate hidden scenario IDs.")

    if {row["scenario_id"] for row in public} != set(hidden_by_id):
        raise ValueError("Public and hidden scenario IDs do not match.")

    X = np.array([
        [float(row[feature]) for feature in FEATURES]
        for row in public
    ])

    y = np.array([
        int(hidden_by_id[row["scenario_id"]]["object_present"])
        for row in public
    ])

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        min_samples_leaf=5,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    dummy = DummyClassifier(strategy="prior")
    dummy.fit(X_train, y_train)

    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = model.predict(X_test)

    dummy_probabilities = np.asarray(dummy.predict_proba(X_test))[:, 1]
    dummy_predictions = dummy.predict(X_test)

    print("\n======= THE UNSEEN V3 MODEL TRAINING =======")
    print(f"Training examples: {len(X_train)}")
    print(f"Testing examples: {len(X_test)}")

    print("\n--- Random Forest ---")
    print(f"Accuracy: {accuracy_score(y_test, predictions):.4f}")
    print(
        "Balanced accuracy: "
        f"{balanced_accuracy_score(y_test, predictions):.4f}"
    )
    print(f"ROC AUC: {roc_auc_score(y_test, probabilities):.4f}")
    print(f"Brier score: {brier_score_loss(y_test, probabilities):.4f}")

    print("\nClassification report:")
    print(classification_report(y_test, predictions))

    print("Confusion matrix:")
    print(confusion_matrix(y_test, predictions))

    print("\n--- Dummy Prior Baseline ---")
    print(f"Accuracy: {accuracy_score(y_test, dummy_predictions):.4f}")
    print(
        "Balanced accuracy: "
        f"{balanced_accuracy_score(y_test, dummy_predictions):.4f}"
    )
    print(
        f"Brier score: "
        f"{brier_score_loss(y_test, dummy_probabilities):.4f}"
    )

    joblib.dump(
        {
            "model": model,
            "features": FEATURES,
            "version": "v3",
        },
        model_dir / "object_presence_rf_v3.joblib",
    )

    print("\nV3 model saved successfully.")
    print("============================================")


if __name__ == "__main__":
    main()
