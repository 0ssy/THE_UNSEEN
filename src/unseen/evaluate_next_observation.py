
import json
from pathlib import Path
from collections import Counter

from unseen.next_observation import recommend_next_observation


def read_jsonl(path):
    with path.open("r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def calculate_gaps(case):
    return {
        "coverage": max(
            0.0,
            (0.65 - float(case["observed_fraction"])) / 0.65
        ),
        "sensitivity": max(
            0.0,
            (0.55 - float(case["relative_sensitivity"])) / 0.55
        ),
        "noise": max(
            0.0,
            (float(case["noise_level"]) - 0.25) / 0.25
        ),
        "event_coverage": max(
            0.0,
            (0.55 - float(case["event_coverage"])) / 0.55
        ),
    }


def main():
    base = Path(__file__).resolve().parents[2]
    data_dir = base / "data" / "processed"

    public = read_jsonl(data_dir / "scenarios.jsonl")

    total = len(public)
    inadequate = 0
    adequate = 0
    correct_priority = 0
    valid_recommendations = 0
    invalid_recommendations = 0
    appropriate_adequate_actions = 0
    unnecessary_recommendations = 0

    distribution = Counter()

    for case in public:
        gaps = calculate_gaps(case)

        deficiencies = {
            name: gap
            for name, gap in gaps.items()
            if gap > 0
        }

        result = recommend_next_observation(case)
        dimension = result["recommended_dimension"]

        distribution[dimension] += 1

        if deficiencies:
            inadequate += 1

            expected_priority = max(
                deficiencies,
                key=deficiencies.get
            )

            if dimension == expected_priority:
                correct_priority += 1

            if dimension in deficiencies:
                valid_recommendations += 1
            else:
                invalid_recommendations += 1

        else:
            adequate += 1

            if dimension in (
                "independent_verification",
                "documentation",
                "follow_up"
            ):
                appropriate_adequate_actions += 1
            else:
                unnecessary_recommendations += 1

    print("\n======= THE UNSEEN V3 NEXT-OBSERVATION EVALUATION =======")
    print(f"Total scenarios: {total}")
    print(f"Inadequate scenarios: {inadequate}")
    print(f"Adequate scenarios: {adequate}")

    if inadequate > 0:
        print(
            "Correct priority selection: "
            f"{correct_priority / inadequate:.2%}"
        )
        print(
            "Recommendations addressing a real deficiency: "
            f"{valid_recommendations / inadequate:.2%}"
        )
        print(
            "Recommendations missing all deficiencies: "
            f"{invalid_recommendations}"
        )

    if adequate > 0:
        print(
            "Appropriate actions on adequate scenarios: "
            f"{appropriate_adequate_actions / adequate:.2%}"
        )
        print(
            "Unnecessary observation-improvement recommendations: "
            f"{unnecessary_recommendations}"
        )

    print("\n--- Recommendation distribution ---")

    for dimension, count in sorted(distribution.items()):
        print(f"{dimension}: {count}")

    print("\n=========================================================")


if __name__ == "__main__":
    main()
