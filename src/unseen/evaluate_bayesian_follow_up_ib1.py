"""Bayesian follow-up experiment with synthetic measurements and posterior updates.

This experiment is specific to IB1.0's simplified scalar detector model. It
estimates model-based expected information gain for four controlled actions,
then simulates independent follow-up statistics. It is not an astronomical
instrument model or a telescope scheduling optimizer.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from unseen.evaluate_independent_benchmark import audit_public_evidence
from unseen.generalise_evidence import GeneralisedUERE
from unseen.next_observation import recommend_next_observation


ACTIONS = ("coverage", "sensitivity", "noise", "event_coverage")
ACTION_COSTS = {"coverage": 1.0, "sensitivity": 1.5, "noise": 1.0, "event_coverage": 1.0}
ACTION_EFFECTS = {
    "coverage": ("observed_fraction", 0.15, "increase"),
    "sensitivity": ("relative_sensitivity", 0.15, "increase"),
    "noise": ("noise_level", 0.10, "decrease"),
    "event_coverage": ("event_coverage", 0.20, "increase"),
}
DEFAULT_BUDGET = 3.0
DEFAULT_SEED = 20261214
DEFAULT_DRAWS = 64
DETECTOR_NOISE_SIGMA = 1.35
PRIOR_SIGNAL_PRESENCE = 0.5
DEPTH_PRIOR = (0.0004, 0.018)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _stable_seed(seed, *parts):
    payload = "|".join([str(seed), *(str(part) for part in parts)]).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:4], "big")


def _entropy(probability):
    p = float(np.clip(probability, 1e-12, 1.0 - 1e-12))
    return float(-p * math.log(p) - (1.0 - p) * math.log(1.0 - p))


def _log_normal_density(values, means, sigma):
    values = np.asarray(values, dtype=float).reshape(-1)
    means = np.asarray(means, dtype=float).reshape(-1)
    matrix = -0.5 * ((values[:, None] - means[None, :]) / sigma) ** 2
    matrix -= math.log(sigma * math.sqrt(2.0 * math.pi))
    maximum = np.max(matrix, axis=1)
    return maximum + np.log(np.mean(np.exp(matrix - maximum[:, None]), axis=1))


def _signal_means(metrics, depths, event_counts):
    sigma_fraction = 0.00025 + 0.0045 * float(metrics["noise_level"])
    effective_events = np.maximum(
        0.05,
        np.asarray(event_counts, dtype=float)
        * float(metrics["observed_fraction"])
        * float(metrics["event_coverage"]),
    )
    return (
        np.asarray(depths, dtype=float)
        / sigma_fraction
        * float(metrics["relative_sensitivity"])
        * np.sqrt(effective_events)
    )


def _normal_logpdf(statistic, means):
    means = np.asarray(means, dtype=float)
    return (
        -0.5 * ((float(statistic) - means) / DETECTOR_NOISE_SIGMA) ** 2
        - math.log(DETECTOR_NOISE_SIGMA * math.sqrt(2.0 * math.pi))
    )


def _logsumexp(values, axis=None):
    values = np.asarray(values, dtype=float)
    maximum = np.max(values, axis=axis, keepdims=True)
    result = maximum + np.log(np.sum(np.exp(values - maximum), axis=axis, keepdims=True))
    if axis is None:
        return float(result.reshape(-1)[0])
    return np.squeeze(result, axis=axis)


def _softmax_log_weights(log_weights):
    values = np.asarray(log_weights, dtype=float)
    maximum = float(np.max(values))
    weights = np.exp(values - maximum)
    return weights / np.sum(weights)


def initialize_bayesian_state(
    statistic,
    metrics,
    *,
    seed=0,
    draws=DEFAULT_DRAWS,
    prior=PRIOR_SIGNAL_PRESENCE,
):
    """Initialize a binary-state posterior and conditional latent-particle weights."""
    if not 0.0 < float(prior) < 1.0:
        raise ValueError("prior must be strictly between zero and one.")
    rng = np.random.default_rng(seed)
    depths = rng.uniform(DEPTH_PRIOR[0], DEPTH_PRIOR[1], size=draws)
    event_counts = rng.integers(1, 15, size=draws)
    means = _signal_means(metrics, depths, event_counts)

    # The exact primary statistic is observed. Use its ordinary, untruncated
    # density rather than truncating it again. Given statistic < 5, the
    # candidate=false flag additionally says no independent false-alarm flag
    # fired; that factor is state-independent at fixed public noise level and
    # therefore cancels from the physical-presence likelihood ratio.
    log_h1_particles = _normal_logpdf(statistic, means)
    log_h0 = float(_normal_logpdf(statistic, np.asarray([0.0]))[0])
    log_h1 = _logsumexp(log_h1_particles) - math.log(draws)
    log_present = math.log(float(prior)) + log_h1
    log_absent = math.log1p(-float(prior)) + log_h0
    normalizer = float(np.logaddexp(log_present, log_absent))
    return {
        "p_present": float(np.clip(math.exp(log_present - normalizer), 1e-12, 1.0 - 1e-12)),
        "depth_particles": depths,
        "event_count_particles": event_counts,
        "latent_weights": _softmax_log_weights(log_h1_particles),
    }


def update_bayesian_state(state, statistic, metrics):
    """Update binary-state probability and latent signal-parameter weights."""
    means = _signal_means(
        metrics,
        state["depth_particles"],
        state["event_count_particles"],
    )
    log_likelihood_particles = _normal_logpdf(statistic, means)
    log_h1 = _logsumexp(
        np.log(np.maximum(state["latent_weights"], 1e-300)) + log_likelihood_particles
    )
    log_h0 = float(_normal_logpdf(statistic, np.asarray([0.0]))[0])
    prior = float(np.clip(state["p_present"], 1e-12, 1.0 - 1e-12))
    log_present = math.log(prior) + log_h1
    log_absent = math.log1p(-prior) + log_h0
    normalizer = float(np.logaddexp(log_present, log_absent))
    return {
        "p_present": float(np.clip(math.exp(log_present - normalizer), 1e-12, 1.0 - 1e-12)),
        "depth_particles": state["depth_particles"],
        "event_count_particles": state["event_count_particles"],
        "latent_weights": _softmax_log_weights(
            np.log(np.maximum(state["latent_weights"], 1e-300)) + log_likelihood_particles
        ),
    }


def posterior_probability(
    statistic,
    metrics,
    prior=PRIOR_SIGNAL_PRESENCE,
    *,
    seed=0,
    draws=DEFAULT_DRAWS,
):
    """Return the initial IB1 binary posterior under the untruncated statistic likelihood."""
    return initialize_bayesian_state(
        statistic,
        metrics,
        seed=seed,
        draws=draws,
        prior=prior,
    )["p_present"]


def _log_weighted_normal_density(values, means, weights):
    values = np.asarray(values, dtype=float).reshape(-1)
    means = np.asarray(means, dtype=float).reshape(-1)
    weights = np.asarray(weights, dtype=float).reshape(-1)
    matrix = -0.5 * ((values[:, None] - means[None, :]) / DETECTOR_NOISE_SIGMA) ** 2
    matrix -= math.log(DETECTOR_NOISE_SIGMA * math.sqrt(2.0 * math.pi))
    matrix += np.log(np.maximum(weights, 1e-300))[None, :]
    return _logsumexp(matrix, axis=1)


def apply_action(metrics, action):
    if action not in ACTION_EFFECTS:
        raise ValueError(f"Unsupported follow-up action: {action}")
    updated = dict(metrics)
    field, amount, direction = ACTION_EFFECTS[action]
    if direction == "increase":
        updated[field] = min(1.0, float(updated[field]) + amount)
    else:
        updated[field] = max(0.01, float(updated[field]) - amount)
    return updated


def expected_information_gain(state, metrics, action, *, seed=0, draws=DEFAULT_DRAWS):
    """Estimate mutual information using the current posterior over latent particles."""
    p = float(np.clip(state["p_present"], 1e-9, 1.0 - 1e-9))
    updated = apply_action(metrics, action)
    field = ACTION_EFFECTS[action][0]
    if math.isclose(float(updated[field]), float(metrics[field])):
        return 0.0

    means = _signal_means(
        updated,
        state["depth_particles"],
        state["event_count_particles"],
    )
    weights = np.asarray(state["latent_weights"], dtype=float)
    rng = np.random.default_rng(seed)
    z_absent = rng.normal(0.0, DETECTOR_NOISE_SIGMA, size=draws)
    selected_particles = rng.choice(len(means), size=draws, p=weights)
    z_present = means[selected_particles] + rng.normal(0.0, DETECTOR_NOISE_SIGMA, size=draws)

    log_h0_absent = -0.5 * (z_absent / DETECTOR_NOISE_SIGMA) ** 2
    log_h0_absent -= math.log(DETECTOR_NOISE_SIGMA * math.sqrt(2.0 * math.pi))
    log_h1_absent = _log_weighted_normal_density(z_absent, means, weights)
    log_mix_absent = np.logaddexp(
        math.log1p(-p) + log_h0_absent,
        math.log(p) + log_h1_absent,
    )

    log_h0_present = -0.5 * (z_present / DETECTOR_NOISE_SIGMA) ** 2
    log_h0_present -= math.log(DETECTOR_NOISE_SIGMA * math.sqrt(2.0 * math.pi))
    log_h1_present = _log_weighted_normal_density(z_present, means, weights)
    log_mix_present = np.logaddexp(
        math.log1p(-p) + log_h0_present,
        math.log(p) + log_h1_present,
    )

    information = (
        (1.0 - p) * float(np.mean(log_h0_absent - log_mix_absent))
        + p * float(np.mean(log_h1_present - log_mix_present))
    )
    return float(max(0.0, information))

def _quality_gaps(metrics, quality_rule):
    return {
        "coverage": max(0.0, (quality_rule["observed_fraction_min"] - metrics["observed_fraction"]) / quality_rule["observed_fraction_min"]),
        "sensitivity": max(0.0, (quality_rule["relative_sensitivity_min"] - metrics["relative_sensitivity"]) / quality_rule["relative_sensitivity_min"]),
        "noise": max(0.0, (metrics["noise_level"] - quality_rule["noise_level_max"]) / quality_rule["noise_level_max"]),
        "event_coverage": max(0.0, (quality_rule["event_coverage_min"] - metrics["event_coverage"]) / quality_rule["event_coverage_min"]),
    }


def _available_actions(metrics):
    available = []
    for action in ACTIONS:
        updated = apply_action(metrics, action)
        field = ACTION_EFFECTS[action][0]
        if not math.isclose(float(updated[field]), float(metrics[field])):
            available.append(action)
    return available


def _choose_action(strategy, state, bayesian_state, quality_rule, *, seed, draws):
    metrics = state["metrics"]
    available = _available_actions(metrics)
    if not available or strategy == "no_followup":
        return None, 0.0

    if strategy == "random":
        selected = str(np.random.default_rng(seed).choice(available))
    elif strategy == "largest_quality_gap":
        gaps = _quality_gaps(metrics, quality_rule)
        deficient = [name for name in available if gaps[name] > 0]
        if not deficient:
            return None, 0.0
        selected = max(deficient, key=lambda name: gaps[name])
    elif strategy == "legacy_recommender":
        recommendation = recommend_next_observation({
            "scenario_id": state["scenario_id"],
            "observed_fraction": metrics["observed_fraction"],
            "relative_sensitivity": metrics["relative_sensitivity"],
            "noise_level": metrics["noise_level"],
            "event_coverage": metrics["event_coverage"],
            "snr_proxy": state["detection_statistic"],
        })
        selected = recommendation["recommended_dimension"]
        if selected not in available:
            return None, 0.0
    elif strategy == "expected_information_gain":
        scores = {
            action: expected_information_gain(
                bayesian_state, metrics, action,
                seed=_stable_seed(seed, state["scenario_id"], action),
                draws=draws,
            ) / ACTION_COSTS[action]
            for action in available
        }
        selected = max(available, key=lambda action: scores[action])
    else:
        raise ValueError(f"Unknown policy strategy: {strategy}")

    information = expected_information_gain(
        bayesian_state, metrics, selected,
        seed=_stable_seed(seed, state["scenario_id"], selected, "selected"),
        draws=draws,
    )
    return selected, information


def _followup_measurement(
    signal_present,
    bayesian_state,
    metrics,
    *,
    seed,
    noise_scale=1.0,
    signal_scale=1.0,
    noise_distribution="normal",
    student_t_df=3.0,
):
    """Generate a follow-up statistic; mismatch parameters affect outcomes, not policy likelihood."""
    rng = np.random.default_rng(seed)
    if signal_present:
        particle = int(rng.choice(
            len(bayesian_state["depth_particles"]),
            p=bayesian_state["latent_weights"],
        ))
        depth = float(bayesian_state["depth_particles"][particle])
        event_count = int(bayesian_state["event_count_particles"][particle])
        sigma_fraction = 0.00025 + 0.0045 * float(metrics["noise_level"])
        effective_events = max(
            0.05,
            event_count * float(metrics["observed_fraction"]) * float(metrics["event_coverage"]),
        )
        signal_mean = (
            depth / sigma_fraction
            * float(metrics["relative_sensitivity"])
            * math.sqrt(effective_events)
            * float(signal_scale)
        )
    else:
        signal_mean = 0.0

    actual_sigma = DETECTOR_NOISE_SIGMA * float(noise_scale)
    if noise_distribution == "normal":
        noise = rng.normal(0.0, actual_sigma)
    elif noise_distribution == "student_t":
        # Scale Student-t noise to unit variance before applying actual_sigma.
        noise = (
            rng.standard_t(float(student_t_df))
            * math.sqrt((float(student_t_df) - 2.0) / float(student_t_df))
            * actual_sigma
        )
    else:
        raise ValueError("noise_distribution must be 'normal' or 'student_t'.")
    return float(signal_mean + noise)



def _run_policy(
    strategy,
    public_state,
    initial_bayesian_state,
    truth_present,
    quality_rule,
    *,
    seed,
    budget,
    draws,
    initial_action=None,
    outcome_noise_scale=1.0,
    outcome_signal_scale=1.0,
    outcome_noise_distribution="normal",
    outcome_student_t_df=3.0,
    minimum_eig_per_cost=0.0,
    posterior_confidence_threshold=None,
):
    metrics = dict(public_state["metrics"])
    bayesian_state = {
        "p_present": float(initial_bayesian_state["p_present"]),
        "depth_particles": initial_bayesian_state["depth_particles"].copy(),
        "event_count_particles": initial_bayesian_state["event_count_particles"].copy(),
        "latent_weights": initial_bayesian_state["latent_weights"].copy(),
    }
    remaining = float(budget)
    spent = 0.0
    expected_information = 0.0
    actions = []
    current_statistic = float(public_state["detection_statistic"])
    step = 0
    stop_reason = "budget_exhausted"
    while remaining > 0:
        if strategy == "expected_information_gain" and posterior_confidence_threshold is not None:
            if max(bayesian_state["p_present"], 1.0 - bayesian_state["p_present"]) >= posterior_confidence_threshold:
                stop_reason = "posterior_confident"
                break
        if step == 0:
            action = initial_action
            information = 0.0
            if action is not None:
                information = expected_information_gain(
                    bayesian_state,
                    metrics,
                    action,
                    seed=_stable_seed(seed, public_state["scenario_id"], action, "selected"),
                    draws=draws,
                )
        else:
            action, information = _choose_action(
                strategy,
                {
                    "scenario_id": public_state["scenario_id"],
                    "metrics": metrics,
                    "detection_statistic": current_statistic,
                },
                bayesian_state,
                quality_rule,
                seed=_stable_seed(seed, public_state["scenario_id"], step),
                draws=draws,
            )
        if action is None:
            stop_reason = "no_available_action"
            break
        cost = ACTION_COSTS[action]
        if strategy == "expected_information_gain" and minimum_eig_per_cost > 0:
            if information / cost < minimum_eig_per_cost:
                stop_reason = "expected_information_gain_below_threshold"
                break
        if cost > remaining + 1e-12:
            stop_reason = "insufficient_budget_for_next_action"
            break

        metrics = apply_action(metrics, action)
        measurement_seed = _stable_seed(seed, public_state["scenario_id"], step, "measurement")
        statistic = _followup_measurement(
            truth_present,
            bayesian_state,
            metrics,
            seed=measurement_seed,
            noise_scale=outcome_noise_scale,
            signal_scale=outcome_signal_scale,
            noise_distribution=outcome_noise_distribution,
            student_t_df=outcome_student_t_df,
        )
        bayesian_state = update_bayesian_state(bayesian_state, statistic, metrics)
        current_statistic = statistic
        remaining -= cost
        spent += cost
        expected_information += information
        actions.append(action)
        step += 1

    final_probability = bayesian_state["p_present"]
    return {
        "posterior_signal_probability": final_probability,
        "final_entropy_nats": _entropy(final_probability),
        "realized_entropy_reduction_nats": _entropy(initial_bayesian_state["p_present"]) - _entropy(final_probability),
        "expected_information_gain_nats": expected_information,
        "simulated_cost_units": spent,
        "actions": actions,
        "stop_reason": stop_reason,
    }



def _score_predictions(predictions, truth):
    p = np.clip(np.asarray(predictions, dtype=float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(truth, dtype=float)
    return {
        "brier_score": float(np.mean((p - y) ** 2)),
        "log_loss": float(np.mean(-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))),
        "accuracy_at_0_5": float(np.mean((p >= 0.5) == (y >= 0.5))),
        "mean_posterior_probability": float(np.mean(p)),
        "mean_posterior_entropy_nats": float(np.mean([_entropy(value) for value in p])),
    }


def evaluate(
    dataset_dir,
    *,
    split="test",
    output_path=None,
    seed=DEFAULT_SEED,
    budget=DEFAULT_BUDGET,
    draws=DEFAULT_DRAWS,
    outcome_noise_scale=1.0,
    outcome_signal_scale=1.0,
    outcome_noise_distribution="normal",
    outcome_student_t_df=3.0,
    minimum_eig_per_cost=0.0,
    posterior_confidence_threshold=None,
):
    if budget < 0:
        raise ValueError("budget must be non-negative.")
    if draws < 8:
        raise ValueError("draws must be at least 8.")
    if not math.isfinite(float(outcome_noise_scale)) or float(outcome_noise_scale) <= 0:
        raise ValueError("outcome_noise_scale must be positive and finite.")
    if not math.isfinite(float(outcome_signal_scale)) or float(outcome_signal_scale) <= 0:
        raise ValueError("outcome_signal_scale must be positive and finite.")
    if outcome_noise_distribution not in {"normal", "student_t"}:
        raise ValueError("outcome_noise_distribution must be 'normal' or 'student_t'.")
    if not math.isfinite(float(outcome_student_t_df)) or float(outcome_student_t_df) <= 2:
        raise ValueError("outcome_student_t_df must be finite and greater than 2.")
    if not math.isfinite(float(minimum_eig_per_cost)) or float(minimum_eig_per_cost) < 0:
        raise ValueError("minimum_eig_per_cost must be finite and non-negative.")
    if posterior_confidence_threshold is not None:
        if (
            not math.isfinite(float(posterior_confidence_threshold))
            or not 0.5 < float(posterior_confidence_threshold) < 1.0
        ):
            raise ValueError("posterior_confidence_threshold must be greater than 0.5 and less than 1.")

    dataset_dir = Path(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    evidence_path = dataset_dir / manifest["public_evidence_file"]
    partitions_path = dataset_dir / manifest["partition_index_file"]
    labels_path = dataset_dir / manifest["hidden_labels_file"]

    for path in (evidence_path, partitions_path):
        if _sha256(path) != manifest["files_sha256"][path.name]:
            raise ValueError(f"SHA-256 mismatch for {path.name}.")
    evidence_doc = json.loads(evidence_path.read_text(encoding="utf-8"))
    partitions_doc = json.loads(partitions_path.read_text(encoding="utf-8"))
    if manifest.get("dataset_version") != "IB1.0":
        raise ValueError("The Bayesian follow-up likelihood is defined only for IB1.0.")
    if partitions_doc.get("dataset_version") != manifest.get("dataset_version"):
        raise ValueError("Partition and manifest dataset versions differ.")
    if split not in partitions_doc.get("partitions", {}):
        raise ValueError(f"Unknown partition: {split}")

    family_names = set().union(*map(set, manifest["scenario_families_by_partition"].values()))
    records = audit_public_evidence(evidence_doc, GeneralisedUERE(), family_names)
    by_id = {record["investigation_id"]: record for record in records}
    selected_ids = partitions_doc["partitions"][split]
    if len(selected_ids) != len(set(selected_ids)) or not set(selected_ids).issubset(by_id):
        raise ValueError("Partition identifiers must be unique and present in evidence.")

    # Eligible cases are explicit primary non-detections with usable data.
    public_states = {}
    for identifier in selected_ids:
        record = by_id[identifier]
        signal = record.get("signal") or {}
        observation = record["observation"]
        if signal.get("candidate_present") is not False:
            continue
        if int(observation.get("usable_observations") or 0) < 1:
            continue
        statistic = signal.get("detection_statistic")
        if not isinstance(statistic, (int, float)) or isinstance(statistic, bool) or not math.isfinite(statistic):
            continue
        public_states[identifier] = {
            "scenario_id": identifier,
            "metrics": {
                "observed_fraction": float(observation["observed_fraction"]),
                "relative_sensitivity": float(observation["relative_sensitivity"]),
                "noise_level": float(observation["noise_level"]),
                "event_coverage": float(observation["event_coverage"]),
            },
            "detection_statistic": float(statistic),
        }
    if not public_states:
        raise ValueError("No eligible non-detection cases with usable observations in this partition.")

    # Freeze initial posterior particles and every policy's first action before opening labels.
    initial_states = {}
    initial_actions = {}
    strategies = ("no_followup", "random", "largest_quality_gap", "legacy_recommender", "expected_information_gain")
    quality_rule = manifest["independent_quality_rule"]
    for identifier, state in public_states.items():
        bayesian_state = initialize_bayesian_state(
            state["detection_statistic"],
            state["metrics"],
            seed=_stable_seed(seed, identifier, "initial"),
            draws=draws,
        )
        initial_states[identifier] = bayesian_state
        initial_actions[identifier] = {}
        for strategy in strategies:
            action, _ = _choose_action(
                strategy, state, bayesian_state, quality_rule,
                seed=_stable_seed(seed, identifier, strategy, "initial-action"),
                draws=draws,
            )
            initial_actions[identifier][strategy] = action

    # Ground truth is opened only after all initial posteriors and first actions are frozen.
    if _sha256(labels_path) != manifest["files_sha256"][labels_path.name]:
        raise ValueError("SHA-256 mismatch for hidden labels.")
    labels_doc = json.loads(labels_path.read_text(encoding="utf-8"))
    if labels_doc.get("dataset_version") != manifest.get("dataset_version"):
        raise ValueError("Label and manifest dataset versions differ.")
    hidden_truth = labels_doc.get("truth", {})
    if not set(public_states).issubset(hidden_truth):
        raise ValueError("Hidden truth is incomplete for eligible non-detections.")

    physical_truth = [bool(hidden_truth[key]["physical_signal_present"]) for key in public_states]
    initial_predictions = [initial_states[key]["p_present"] for key in public_states]
    initial_scores = _score_predictions(initial_predictions, physical_truth)

    strategy_reports = {}
    for strategy in strategies:
        case_results = []
        predictions = []
        truth_values = []
        for identifier in public_states:
            result = _run_policy(
                strategy,
                public_states[identifier],
                initial_states[identifier],
                bool(hidden_truth[identifier]["physical_signal_present"]),
                quality_rule,
                seed=_stable_seed(seed, identifier, strategy),
                budget=budget, draws=draws,
                initial_action=initial_actions[identifier][strategy],
                outcome_noise_scale=outcome_noise_scale,
                outcome_signal_scale=outcome_signal_scale,
                outcome_noise_distribution=outcome_noise_distribution,
                outcome_student_t_df=outcome_student_t_df,
                minimum_eig_per_cost=minimum_eig_per_cost,
                posterior_confidence_threshold=posterior_confidence_threshold,
            )
            case_results.append(result)
            predictions.append(result["posterior_signal_probability"])
            truth_values.append(bool(hidden_truth[identifier]["physical_signal_present"]))

        score = _score_predictions(predictions, truth_values)
        action_counts = {}
        for item in case_results:
            for action in item["actions"]:
                action_counts[action] = action_counts.get(action, 0) + 1
        strategy_reports[strategy] = {
            "metrics": score,
            "mean_simulated_cost_units": float(np.mean([item["simulated_cost_units"] for item in case_results])),
            "total_simulated_cost_units": float(sum(item["simulated_cost_units"] for item in case_results)),
            "mean_model_expected_information_gain_nats": float(np.mean([item["expected_information_gain_nats"] for item in case_results])),
            "mean_realized_entropy_reduction_nats": float(np.mean([item["realized_entropy_reduction_nats"] for item in case_results])),
            "action_counts": action_counts,
            "stop_reason_counts": {
                reason: sum(item["stop_reason"] == reason for item in case_results)
                for reason in sorted({item["stop_reason"] for item in case_results})
            },
            "mean_action_count": float(np.mean([len(item["actions"]) for item in case_results])),
            "case_count": len(case_results),
        }

    result = {
        "dataset_version": manifest["dataset_version"],
        "partition": split,
        "eligible_case_definition": "Primary detector explicitly reports candidate_present=false and at least one usable observation is available.",
        "evaluation_count": len(public_states),
        "physical_presence_prior": PRIOR_SIGNAL_PRESENCE,
        "physical_signal_prevalence_in_evaluated_cases": float(np.mean(physical_truth)),
        "followup_outcome_model": {
            "noise_distribution": outcome_noise_distribution,
            "noise_scale_multiplier": float(outcome_noise_scale),
            "signal_mean_scale_multiplier": float(outcome_signal_scale),
            "student_t_degrees_of_freedom": (
                float(outcome_student_t_df)
                if outcome_noise_distribution == "student_t" else None
            ),
            "policy_likelihood_unchanged": True,
            "policy_assumed_noise_model": "Normal(mean=0, sigma=1.35)",
            "policy_assumed_signal_scale_multiplier": 1.0,
        },
        "initial_posterior_metrics": initial_scores,
        "stopping_policy": {
            "minimum_expected_information_gain_nats_per_cost_unit": float(minimum_eig_per_cost),
            "posterior_confidence_threshold": (
                None if posterior_confidence_threshold is None
                else float(posterior_confidence_threshold)
            ),
            "applies_to": "expected_information_gain strategy only",
            "thresholds_are_calibration_parameters": False,
        },
        "strategies": strategy_reports,
        "information_gain": {
            "status": "model_based_synthetic_expected_information_gain",
            "definition": "Mutual information between binary physical-signal presence and a future scalar detector statistic under the declared IB1 likelihood and the current particle posterior over depth and event count; reported in nats.",
            "likelihood_assumptions": {
                "absence_statistic": "Normal(mean=0, sigma=1.35)",
                "presence_depth_prior": {"distribution": "uniform", "minimum_fraction": DEPTH_PRIOR[0], "maximum_fraction": DEPTH_PRIOR[1]},
                "event_count_prior": "Uniform integer 1..14 for expected information gain and follow-up simulation",
                "primary_non_detection_selection": "Cases are filtered to candidate_present=false. The exact scalar statistic is observed and scored with its untruncated density. Given statistic < 5, candidate=false additionally records that the independent false-alarm flag did not fire; its probability is state-independent at fixed public noise level and cancels from the physical-presence likelihood ratio. No second truncation factor is applied.",
                "signal_mean": "depth / (0.00025 + 0.0045 * noise_level) * relative_sensitivity * sqrt(max(0.05, event_count * observed_fraction * event_coverage))",
                "followup_statistic_noise_sigma_assumed_by_policy": DETECTOR_NOISE_SIGMA,
            },
            "monte_carlo_draws": draws,
        },
        "actions": {
            "effects": {
                action: {
                    "metric": ACTION_EFFECTS[action][0],
                    "change": ACTION_EFFECTS[action][1],
                    "direction": ACTION_EFFECTS[action][2],
                    "cost_units": ACTION_COSTS[action],
                }
                for action in ACTIONS
            },
            "budget_cost_units": float(budget),
            "cost_units_are_not_telescope_time_or_money": True,
        },
        "decision_boundary": {
            "ground_truth_passed_to_action_policy": False,
            "initial_posteriors_and_first_actions_frozen_before_hidden_labels_opened": True,
            "hidden_truth_used_only_by_followup_measurement_simulator_and_final_scoring": True,
            "hidden_physical_depth_not_used_by_followup_simulator": True,
            "followup_signal_parameters_sampled_from_current_model_posterior": True,
            "policy_input_fields": [
                "scenario_id", "observed_fraction", "relative_sensitivity",
                "noise_level", "event_coverage", "current_posterior_signal_probability",
                "current_detection_statistic",
            ],
        },
        "input_file_sha256": {
            evidence_path.name: manifest["files_sha256"][evidence_path.name],
            partitions_path.name: manifest["files_sha256"][partitions_path.name],
            labels_path.name: manifest["files_sha256"][labels_path.name],
        },
        "random_seed": int(seed),
        "interpretation": (
            "This is a controlled Bayesian decision experiment under an assumed IB1 likelihood. "
            "The follow-up outcome generator may be deliberately mismatched to the policy likelihood; "
            "the policy continues to update under its declared Gaussian model. Expected information gain "
            "is conditional on the policy prior, likelihood, and action effects. No result is calibrated "
            "to real TESS, Kepler, Gaia, or other mission observations and this is not a telescope scheduler."
        ),
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Evaluate model-based Bayesian follow-up on IB1 non-detections.")
    parser.add_argument("--dataset-dir", default=str(project_root / "data" / "benchmark" / "independent_v1"))
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument("--output", default=str(project_root / "results" / "independent_benchmark" / "ib1_bayesian_follow_up.json"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--budget", type=float, default=DEFAULT_BUDGET)
    parser.add_argument("--draws", type=int, default=DEFAULT_DRAWS)
    parser.add_argument(
        "--minimum-eig-per-cost",
        type=float,
        default=0.0,
        help="Stop EIG follow-up below this expected nats per simulated cost unit; 0 disables this rule.",
    )
    parser.add_argument(
        "--posterior-confidence-threshold",
        type=float,
        help="Stop EIG follow-up when max(p_present, 1-p_present) reaches this value (strictly between 0.5 and 1).",
    )
    args = parser.parse_args()
    if args.budget < 0 or args.draws < 8:
        parser.error("--budget must be non-negative and --draws must be at least 8")
    result = evaluate(
        args.dataset_dir, split=args.split, output_path=args.output,
        seed=args.seed, budget=args.budget, draws=args.draws,
        minimum_eig_per_cost=args.minimum_eig_per_cost,
        posterior_confidence_threshold=args.posterior_confidence_threshold,
    )
    print(json.dumps({
        "dataset_version": result["dataset_version"],
        "partition": result["partition"],
        "evaluation_count": result["evaluation_count"],
        "initial_brier_score": result["initial_posterior_metrics"]["brier_score"],
        "physical_signal_prevalence": result["physical_signal_prevalence_in_evaluated_cases"],
        "initial_mean_posterior_probability": result["initial_posterior_metrics"]["mean_posterior_probability"],
        "expected_information_gain_status": result["information_gain"]["status"],
        "strategies": {
            name: {
                **report["metrics"],
                "mean_simulated_cost_units": report["mean_simulated_cost_units"],
                "mean_model_expected_information_gain_nats": report["mean_model_expected_information_gain_nats"],
                "mean_realized_entropy_reduction_nats": report["mean_realized_entropy_reduction_nats"],
                "action_counts": report["action_counts"],
            }
            for name, report in result["strategies"].items()
        },
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
