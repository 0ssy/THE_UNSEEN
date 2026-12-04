
"""Transparent evidence-aware baseline for THE UNSEEN V3.

This is a heuristic baseline, not a trained AI model or a validated
astronomical detection pipeline.
"""


def observation_is_adequate(case):
    return (
        float(case["observed_fraction"]) >= 0.65
        and float(case["relative_sensitivity"]) >= 0.55
        and float(case["noise_level"]) <= 0.25
        and float(case["event_coverage"]) >= 0.55
    )


def predict(case):
    coverage = float(case["observed_fraction"])
    sensitivity = float(case["relative_sensitivity"])
    noise = float(case["noise_level"])
    event_coverage = float(case["event_coverage"])
    snr = float(case["snr_proxy"])

    adequate = observation_is_adequate(case)

    if snr >= 3.0 and event_coverage >= 0.55:
        label = "signal_detected"
        p_present = 0.95

        reasoning = (
            "A strong measured signal is present with sufficient "
            "event coverage. This supports detection, although "
            "independent verification is still necessary."
        )

        next_action = (
            "Verify the candidate using an independent detection "
            "pipeline and additional observations."
        )

    elif not adequate:
        label = "missed_due_to_observation"
        p_present = 0.50

        reasoning = (
            "Observation conditions do not satisfy the benchmark's "
            "adequacy criteria. The evidence is insufficient to "
            "establish absence."
        )

        next_action = (
            "Obtain additional observations with improved coverage, "
            "sensitivity, or lower noise."
        )

    elif snr < 1.5:
        label = "absence_supported_within_assumptions"
        p_present = 0.15

        reasoning = (
            "Observations satisfy the simplified adequacy criteria "
            "and the measured signal is weak. Absence is supported "
            "only within the defined search scope and assumptions."
        )

        next_action = (
            "Document the non-detection, sensitivity limits, "
            "observation coverage, and search assumptions."
        )

    else:
        label = "inconclusive"
        p_present = 0.50

        reasoning = (
            "Observations are adequate, but the measured signal "
            "does not support a confident detection or absence "
            "conclusion."
        )

        next_action = (
            "Collect follow-up observations or apply an independent "
            "analysis pipeline to resolve the ambiguous evidence."
        )

    return {
        "scenario_id": case["scenario_id"],
        "predicted_label": label,
        "probability_object_present": p_present,
        "reasoning_summary": (
            f"Coverage={coverage:.2f}, "
            f"sensitivity={sensitivity:.2f}, "
            f"noise={noise:.2f}, "
            f"event coverage={event_coverage:.2f}, "
            f"measured SNR={snr:.2f}. "
            f"{reasoning}"
        ),
        "recommended_next_action": next_action,
    }
