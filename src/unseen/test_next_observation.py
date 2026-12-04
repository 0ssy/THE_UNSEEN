
from unseen.next_observation import recommend_next_observation


def main():
    examples = [
        {
            "scenario_id": "TEST_LOW_COVERAGE",
            "observed_fraction": 0.25,
            "relative_sensitivity": 0.90,
            "noise_level": 0.10,
            "event_coverage": 0.80,
            "snr_proxy": 0.50,
        },
        {
            "scenario_id": "TEST_HIGH_NOISE",
            "observed_fraction": 0.90,
            "relative_sensitivity": 0.90,
            "noise_level": 0.55,
            "event_coverage": 0.80,
            "snr_proxy": 0.50,
        },
        {
            "scenario_id": "TEST_INCONCLUSIVE",
            "observed_fraction": 0.90,
            "relative_sensitivity": 0.90,
            "noise_level": 0.15,
            "event_coverage": 0.80,
            "snr_proxy": 2.00,
        },
    ]

    print("\n======= NEXT-BEST-OBSERVATION TEST =======")

    for case in examples:
        result = recommend_next_observation(case)

        print(f"\nScenario: {result['scenario_id']}")
        print(f"Priority dimension: {result['recommended_dimension']}")
        print(f"Next action: {result['recommended_next_action']}")
        print(f"Reasoning: {result['reasoning']}")

        if result["additional_actions"]:
            print("Additional actions:")
            for action in result["additional_actions"]:
                print(f" - {action}")

    print("\n==========================================")


if __name__ == "__main__":
    main()
