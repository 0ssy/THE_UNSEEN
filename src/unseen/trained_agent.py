from pathlib import Path

import joblib
import numpy as np


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / "models" / "object_presence_rf.joblib"


def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Trained model not found. Run python -m unseen.train first."
        )

    saved = joblib.load(MODEL_PATH)

    return saved["model"], saved["features"]


def predict_object_presence(case):
    model, features = load_model()

    values = np.array([
        [float(case[feature]) for feature in features]
    ])

    probability = float(model.predict_proba(values)[0, 1])

    if probability >= 0.5:
        prediction = "object_present"
    else:
        prediction = "object_absent"

    return {
        "scenario_id": case["scenario_id"],
        "predicted_object_state": prediction,
        "probability_object_present": round(probability, 4),
        "model": "random_forest",
    }