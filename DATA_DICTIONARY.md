# Initial data dictionary

## Public scenario (`scenarios.jsonl`)

| Field | Meaning |
|---|---|
| scenario_id | Unique synthetic scenario identifier |
| domain | Scenario family |
| observed_fraction | Fraction of planned observation window observed |
| relative_sensitivity | Simplified relative instrument sensitivity (0–1) |
| noise_level | Simplified noise magnitude; lower is cleaner |
| event_coverage | Fractional coverage of the relevant event window |
| snr_proxy | Simplified signal-to-noise proxy; not a physical instrument SNR |
| observation_note | Text explaining the scope of the record |

## Hidden label (`labels.jsonl`)

| Field | Meaning |
|---|---|
| scenario_id | Joins to public scenario |
| object_present | Simulated underlying object/signal state |
| signal_strength | Simulated signal strength |
| adequate_observation | Whether simplified observation criteria were met |
| label | Four-way ground-truth outcome |

Never merge hidden label fields into the model input.
