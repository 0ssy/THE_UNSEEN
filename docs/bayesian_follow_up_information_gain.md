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

## First reproducible run

The first corrected 64-draw run used frozen IB1.0 seed 20261205, the held-out test partition (500 cases), and the 326 eligible primary non-detections. The physical-signal prevalence in those eligible cases was 0.3374. The initial posterior had Brier score 0.1272, log loss 0.3998, accuracy 0.8282, and mean predicted presence probability 0.2892.

| Policy | Brier score | Log loss | Accuracy | Mean simulated cost | Mean model EIG (nats) |
|---|---:|---:|---:|---:|---:|
| No follow-up | 0.1272 | 0.3998 | 0.8282 | 0.0000 | 0.0000 |
| Random | 0.0448 | 0.1493 | 0.9356 | 2.6304 | 0.1933 |
| Largest quality gap | 0.0811 | 0.2793 | 0.8926 | 1.4801 | 0.1327 |
| Legacy recommender | 0.0751 | 0.2412 | 0.9018 | 1.7577 | 0.1466 |
| Expected information gain | 0.0256 | 0.0924 | 0.9663 | 2.9003 | 0.2848 |

In this single run, the expected-information-gain policy had the lowest Brier score among the five policies, while random follow-up was the closest comparator. This single run has no bootstrap confidence interval. A separate five-dataset-seed sensitivity experiment is reported below; its five-seed descriptive comparison is not a confirmatory significance test. These are matched-model synthetic results, not real-observation performance.

The exact run output and action counts are preserved in `results/independent_benchmark/ib1_bayesian_follow_up_summary.json`. The GitHub Actions run is [49006279601](https://github.com/0ssy/THE_UNSEEN/actions/runs/49006279601).


### Five-seed results

Five independent dataset seeds (20261215–20261219) produced between 325 and 338 eligible primary non-detections per held-out test partition. The same seven scenario families and same two held-out families were used in every generated dataset.

| Policy | Accuracy at 0.5 | Brier score | Log loss | Mean simulated cost |
|---|---:|---:|---:|---:|
| No follow-up | 0.8195 ± 0.0194 | 0.1329 ± 0.0088 | 0.4211 ± 0.0232 | 0.0000 |
| Random | 0.9223 ± 0.0059 | 0.0600 ± 0.0023 | 0.2077 ± 0.0026 | 2.6107 ± 0.0120 |
| Largest quality gap | 0.8834 ± 0.0195 | 0.0877 ± 0.0125 | 0.2902 ± 0.0369 | 1.4004 ± 0.0488 |
| Legacy recommender | 0.8941 ± 0.0076 | 0.0804 ± 0.0106 | 0.2709 ± 0.0418 | 1.7350 ± 0.0505 |
| Expected information gain | 0.9580 ± 0.0131 | 0.0319 ± 0.0088 | 0.1117 ± 0.0277 | 2.8914 ± 0.0087 |

Values are mean ± population standard deviation across the five dataset seeds, not confidence intervals. Expected information gain had a lower Brier score than random follow-up in all five seeds. The mean paired Brier improvement (random minus EIG; positive favours EIG) was 0.0280 with population SD 0.0108. With only five seed-level comparisons, this is descriptive evidence within the same generator, not a statistical significance claim.

The EIG policy also used more of the available synthetic budget on average than random (2.891 versus 2.611 units). The comparison therefore describes the policies under a shared budget ceiling, not at identical realized spend. The matched-model simulator, prior and likelihood assumptions remain in force; none of these results validates a real observing strategy.

The complete per-seed metrics, paired differences, and aggregate results are in `results/independent_benchmark/ib1_bayesian_follow_up_seed_sensitivity_summary.json`. The dedicated five-seed CI run is [49007730763](https://github.com/0ssy/THE_UNSEEN/actions/runs/49007730763); the full regression suite passed on Python 3.10, 3.11, and 3.12 in [49007730742](https://github.com/0ssy/THE_UNSEEN/actions/runs/49007730742).

## Uncertainty-aware stopping rules

The evaluator now supports two optional stopping criteria for the expected-information-gain policy:

- **Posterior-confidence stop:** stop when max(p_present, 1 - p_present) reaches a user-specified threshold.
- **Marginal-value stop:** stop when the best selected action's estimated expected information gain divided by its simulated cost falls below a user-specified nats-per-cost-unit threshold.

Example sensitivity run:

```bash
python -m unseen.evaluate_bayesian_follow_up_ib1 \
  --split test --seed 20261214 --budget 3 --draws 64 \
  --minimum-eig-per-cost 0.02 \
  --posterior-confidence-threshold 0.95
```

A threshold of zero disables the marginal-value rule; omitting the posterior threshold disables the confidence rule. Both rules apply only to the EIG strategy, not the random, quality-gap, or legacy baselines. The report records stop reasons, action counts, and realized simulated cost. The thresholds are experimental sensitivity parameters, not calibrated mission decision limits. A high posterior can be confidently wrong under model misspecification, so confidence stopping must be assessed alongside the mismatch stress test rather than presented as a universal safe stopping rule. Simulated cost units are not telescope time or money.

## Leakage boundary

Eligible cases are public primary non-detections with at least one usable observation. The initial posterior and each policy's first action are calculated from public evidence before the hidden labels file is opened. Hidden physical truth is used only by the follow-up measurement simulator and final scoring; it is not passed to the action-selection function. The simulator reads only the physical-presence bit to choose the null or signal-present branch; the hidden physical depth is not used. Signal depth and event count for a simulated follow-up are sampled from the current model posterior. The final metrics compare posterior probabilities with the simulator's physical-presence variable, not with the five-class UERE outcome label.

## Interpretation and limitations

This is a controlled Bayesian experiment under an assumed IB1 likelihood. The depth prior, event-count prior, scalar Gaussian noise, action effects, costs, and prior signal prevalence are design assumptions. The event-count prior is an approximation because the IB1 generator caps event counts in some long-period/family cases. The model is not calibrated against TESS or any other mission, does not simulate raw photometry, correlated stellar variability, instrumental systematics, or real observing constraints, and does not estimate telescope time or financial cost.

The IB1 generator caps event counts for some long-period and family-specific cases. The non-detection evidence does not expose the hidden period or scenario family to the action policy, so this experiment uses a uniform 1–14 event-count prior instead. This is an explicit likelihood approximation and possible source of model mismatch. This is a matched-model synthetic experiment: the follow-up outcome simulator uses the same likelihood family as the policy's information-gain calculation. That alignment can make performance optimistic relative to model misspecification or real observations. A random-action baseline is included for comparison. Expected information gain is conditional on the stated prior and likelihood. It is not a universal ranking of follow-up observations. The action-unit costs are bookkeeping only. Do not describe this result as validated observatory scheduling or mission performance. A later real-data study requires instrument-aware likelihood calibration and domain review.


## Multi-seed follow-up sensitivity

The companion command regenerates IB1.0 independently for five dataset seeds (20261215–20261219), keeping the same seven scenario families and the same two held-out test families. It reruns all five policies for each dataset build and reports seed-level metrics, means, population standard deviations, and paired EIG-versus-random Brier differences.

```bash
python -m unseen.evaluate_bayesian_follow_up_seed_sensitivity --per-family 250 --draws 64
```

This is within-generator dataset-seed sensitivity, not new-family generalisation. The reported population standard deviations describe variation across five generated test draws; they are not confidence intervals. The paired seed comparison is descriptive with only five seed-level observations. The same matched-model likelihood assumptions and synthetic action costs apply. The exact per-seed records and aggregate metrics are saved in `results/independent_benchmark/ib1_bayesian_follow_up_seed_sensitivity_summary.json`.


## Outcome-model misspecification stress test

The companion [model-misspecification protocol](bayesian_follow_up_model_misspecification.md) keeps the policy likelihood fixed while changing the follow-up outcome generator's noise scale, signal strength and noise family. It uses paired dataset seeds so initial evidence, initial posterior and first actions are held constant across outcome scenarios. The stress test is deliberately synthetic and does not validate a real mission likelihood.
