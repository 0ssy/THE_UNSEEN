
"""Evidence-aware next-best-observation recommendations for THE UNSEEN V3.

Uses public observation metadata only. This is a transparent heuristic
decision aid, not a validated astronomical scheduling optimizer.
"""


def recommend_next_observation(case):
    coverage = float(case["observed_fraction"])
    sensitivity = float(case["relative_sensitivity"])
    noise = float(case["noise_level"])
    event_coverage = float(case["event_coverage"])
    snr = float(case["snr_proxy"])

    priorities = []

    # Lower values indicate larger gaps relative to benchmark thresholds.
    if coverage < 0.65:
        priorities.append((
            (0.65 - coverage) / 0.65,
            "coverage",
            "Extend the observation window to improve temporal coverage."
        ))

    if sensitivity < 0.55:
        priorities.append((
            (0.55 - sensitivity) / 0.55,
            "sensitivity",
            "Use a more sensitive instrument or observing configuration."
        ))

    if noise > 0.25:
        priorities.append((
            (noise - 0.25) / 0.25,
            "noise",
            "Obtain cleaner observations or apply improved noise reduction."
        ))

    if event_coverage < 0.55:
        priorities.append((
            (0.55 - event_coverage) / 0.55,
            "event_coverage",
            "Observe more of the relevant event window."
        ))

    if priorities:
        priorities.sort(reverse=True, key=lambda item: item[0])

        primary = priorities[0]
        recommendations = [item[2] for item in priorities]

        return {
            "scenario_id": case["scenario_id"],
            "recommended_dimension": primary[1],
            "recommended_next_action": primary[2],
            "additional_actions": recommendations[1:],
            "reasoning": (
                "The observation does not satisfy all benchmark "
                "adequacy criteria. Follow-up should address the "
                "largest normalized observation-quality gap first."
            ),
            "priority_score": round(primary[0], 4),
        }

    if snr >= 3.0:
        return {
            "scenario_id": case["scenario_id"],
            "recommended_dimension": "independent_verification",
            "recommended_next_action": (
                "Verify the detected candidate using an independent "
                "analysis pipeline and additional observations."
            ),
            "additional_actions": [],
            "reasoning": (
                "The measured signal exceeds the benchmark detection "
                "threshold. Independent verification is the next step."
            ),
            "priority_score": None,
        }

    if snr < 1.5:
        return {
            "scenario_id": case["scenario_id"],
            "recommended_dimension": "documentation",
            "recommended_next_action": (
                "Document the non-detection, sensitivity limits, "
                "observation coverage, and search assumptions."
            ),
            "additional_actions": [],
            "reasoning": (
                "The observation satisfies the benchmark adequacy "
                "criteria and has a weak measured signal. Record the "
                "scope and limitations of the non-detection."
            ),
            "priority_score": None,
        }

    return {
        "scenario_id": case["scenario_id"],
        "recommended_dimension": "follow_up",
        "recommended_next_action": (
            "Collect independent follow-up observations to investigate "
            "the inconclusive evidence."
        ),
        "additional_actions": [],
        "reasoning": (
            "The observation meets the simplified adequacy criteria, "
            "but the measured signal remains inconclusive."
        ),
        "priority_score": None,
    }
