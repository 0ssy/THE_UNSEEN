# Bayesian follow-up information-gain experiment on IB1

## Purpose

The earlier IB1 follow-up evaluation changes observation-quality metrics deterministically. It measures agreement with a fixed quality rule, but it does not simulate new measurements or posterior updates. This experiment adds a separate model-based decision study for primary non-detections with usable observations.

The task is deliberately narrow: estimate the expected information gain of four synthetic follow-up actions under an explicit likelihood model, simulate new scalar detector statistics, update a posterior probability of physical-signal presence, and compare policies under a fixed action-unit budget.

## Reproduction

```bash
python -m unseen.generate_independent_benchmark --per-family 250 --seed 20261205
python -m unseen.evaluate_bayesian_follow_up_ib1 --split test --seed 20261214 --budget 3 --draws 64
```

The output is written to `results/independent_benchmark/ib1_bayesian_follow_up.json`.

## Decision model

The prior probability of physical-signal presence is fixed at 0.5 for this controlled experiment. Eligible cases are filtered to primary non-detections, but the exact scalar detector statistic is also observed. The statistic therefore uses its ordinary, untruncated density under each hypothesis. Applying a truncated density while retaining the population prior would double-count the selection condition. The false-alarm non-trigger factor is common to both physical-state hypotheses at a fixed noise level and cancels in the likelihood ratio. Follow-up statistics are treated as newly observed scalar measurements. The simplified model is:
- absence: Normal(mean 0, standard deviation 1.35);
- presence: a mixture over a uniform depth prior from 0.0004 to 0.018 and integer event counts 1–14;
- signal mean: depth divided by the noise-dependent scale, multiplied by relative sensitivity and the square root of effective event coverage;
- future measurements have independent Normal noise with standard deviation 1.35.

The initial measurement updates both the binary signal-presence probability and a particle approximation to the conditional depth/event-count distribution under the signal-present hypothesis. Each later follow-up statistic updates the same latent-particle weights, so the next action's expected information gain is conditional on the accumulated synthetic evidence. Each follow-up measurement updates those latent-particle weights again. The follow-up simulator uses the hidden physical-presence indicator only to select the null or signal-present branch; when signal-present, it samples depth and event count from the current model posterior rather than reading the hidden physical depth.

The expected information gain is the mutual information between binary signal presence and a future scalar statistic, conditional on the current binary posterior and latent-particle weights. It is estimated by Monte Carlo and reported in nats. The action policy selects the available action with the largest expected information gain per simulated cost unit.

Four actions change one public observation metric:
- coverage: observed fraction +0.15, cost 1.0;
- sensitivity: relative sensitivity +0.15, cost 1.5;
- noise: normalized noise −0.10, cost 1.0;
- event coverage: event coverage +0.20, cost 1.0.

The experiment compares expected-information-gain, random, largest-quality-gap, legacy heuristic, and no-follow-up policies under a budget of three simulated cost units. Each action generates a new scalar measurement using the same uniform 1–14 event-count prior, and the posterior is updated sequentially.

## Leakage boundary

Eligible cases are public primary non-detections with at least one usable observation. The initial posterior and each policy's first action are calculated from public evidence before the hidden labels file is opened. Hidden physical truth is used only by the follow-up measurement simulator and final scoring; it is not passed to the action-selection function. The simulator reads only the physical-presence bit to choose the null or signal-present branch; the hidden physical depth is not used. Signal depth and event count for a simulated follow-up are sampled from the current model posterior. The final metrics compare posterior probabilities with the simulator's physical-presence variable, not with the five-class UERE outcome label.

## Interpretation and limitations

This is a controlled Bayesian experiment under an assumed IB1 likelihood. The depth prior, event-count prior, scalar Gaussian noise, action effects, costs, and prior signal prevalence are design assumptions. The event-count prior is an approximation because the IB1 generator caps event counts in some long-period/family cases. The model is not calibrated against TESS or any other mission, does not simulate raw photometry, correlated stellar variability, instrumental systematics, or real observing constraints, and does not estimate telescope time or financial cost.

The IB1 generator caps event counts for some long-period and family-specific cases. The non-detection evidence does not expose the hidden period or scenario family to the action policy, so this experiment uses a uniform 1–14 event-count prior instead. This is an explicit likelihood approximation and possible source of model mismatch. This is a matched-model synthetic experiment: the follow-up outcome simulator uses the same likelihood family as the policy's information-gain calculation. That alignment can make performance optimistic relative to model misspecification or real observations. A random-action baseline is included for comparison. Expected information gain is conditional on the stated prior and likelihood. It is not a universal ranking of follow-up observations. The action-unit costs are bookkeeping only. Do not describe this result as validated observatory scheduling or mission performance. A later real-data study requires instrument-aware likelihood calibration and domain review.
