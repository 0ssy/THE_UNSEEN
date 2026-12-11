
import json
from pathlib import Path


OUTPUT_DIR = Path("data/processed/generalised_uere")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MISSIONS = {
    "TESS": {
        "instrument": "TESS Photometric Observation",
        "observed_fraction": 0.92,
        "relative_sensitivity": 0.90,
        "noise_level": 0.0013,
        "event_coverage": 0.88,
        "largest_gap_days": 1.2,
        "cadence_days": 0.00139,
        "usable_observations": 18000,
        "total_observations": 19500,
    },
    "KEPLER": {
        "instrument": "Kepler Photometric Observation",
        "observed_fraction": 0.96,
        "relative_sensitivity": 0.95,
        "noise_level": 0.0009,
        "event_coverage": 0.94,
        "largest_gap_days": 0.8,
        "cadence_days": 0.0204,
        "usable_observations": 42000,
        "total_observations": 44000,
    },
    "GAIA": {
        "instrument": "Gaia Photometric Observation",
        "observed_fraction": 0.70,
        "relative_sensitivity": 0.65,
        "noise_level": 0.0030,
        "event_coverage": 0.35,
        "largest_gap_days": 18.0,
        "cadence_days": 0.5,
        "usable_observations": 700,
        "total_observations": 1000,
    },
}

# Each group represents the same underlying variable-star scenario.
# candidate_present describes whether that mission's observation
# produced a candidate, not whether the underlying signal exists.
SCENARIOS = {
    "CM-001": {
        "target_id": "SIM-VARIABLE-001",
        "detections": {
            "TESS": True,
            "KEPLER": True,
            "GAIA": False,
        },
    },
    "CM-002": {
        "target_id": "SIM-VARIABLE-002",
        "detections": {
            "TESS": True,
            "KEPLER": False,
            "GAIA": False,
        },
    },
    "CM-003": {
        "target_id": "SIM-VARIABLE-003",
        "detections": {
            "TESS": True,
            "KEPLER": True,
            "GAIA": True,
        },
    },
}

observations = []

for group_id, scenario in SCENARIOS.items():
    for mission, mission_data in MISSIONS.items():
        investigation_id = f"{group_id}-{mission}"

        observations.append({
            "investigation_id": investigation_id,
            "target_id": scenario["target_id"],
            "comparison_group_id": group_id,
            "mission": mission,
            "instrument": mission_data["instrument"],
            "search_scope": (
                "Controlled search for periodic stellar photometric "
                "variability near a period of 3.29 days"
            ),
            "observation": {
                "observed_fraction": mission_data["observed_fraction"],
                "relative_sensitivity": mission_data["relative_sensitivity"],
                "noise_level": mission_data["noise_level"],
                "event_coverage": mission_data["event_coverage"],
                "largest_gap_days": mission_data["largest_gap_days"],
                "cadence_days": mission_data["cadence_days"],
                "usable_observations": mission_data["usable_observations"],
                "total_observations": mission_data["total_observations"],
                "measurement_notes": [
                    "Controlled experimental observation metadata",
                    "Not measured from an actual mission data product",
                ],
            },
            "signal": {
                "candidate_present": scenario["detections"][mission],
                "period_days": 3.29,
                "depth_fraction": 0.0065,
                "duration_hours": 3.0,
                "detection_method": "Periodic photometric variability search",
                "detection_statistic": None,
                "detection_statistic_name": None,
                "independent_validation": False,
                "notes": [
                    "Controlled cross-mission experiment",
                    "Candidate outcome assigned for experiment design",
                    "Not an astronomical discovery",
                ],
            },
            "provenance": {
                "dataset_type": "controlled_simulation",
                "comparison_group_id": group_id,
                "experiment": "cross_mission_reasoning_v1",
            },
        })

evidence_payload = {
    "experiment": "THE UNSEEN Cross-Mission Reasoning Experiment",
    "dataset_type": "controlled_simulation",
    "observations": observations,
}

evidence_path = OUTPUT_DIR / "cross_mission_observations.json"

with evidence_path.open("w", encoding="utf-8") as file:
    json.dump(evidence_payload, file, indent=4)

print("=" * 65)
print("THE UNSEEN — CROSS-MISSION EXPERIMENT DATASET")
print("=" * 65)
print(f"Scenarios created: {len(SCENARIOS)}")
print(f"Missions represented: {len(MISSIONS)}")
print(f"Observations created: {len(observations)}")
print(f"Comparison groups: {len(SCENARIOS)}")
print(f"Output: {evidence_path}")
print()
print("Mission coverage:")
for mission in MISSIONS:
    count = sum(item["mission"] == mission for item in observations)
    print(f"  {mission}: {count} observations")
print()
print("This is controlled simulated evidence, not real mission data.")
