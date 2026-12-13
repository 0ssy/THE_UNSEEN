# Bayesian follow-up model-misspecification stress test

## Purpose

The first Bayesian follow-up experiment evaluates expected information gain under a matched synthetic model: the policy's assumed Gaussian likelihood and the follow-up outcome generator use the same model family. That is useful as a controlled reference, but it can be optimistic when the assumed likelihood is wrong.

This experiment holds the policy model fixed and deliberately changes the follow-up outcome generator. It asks how the expected-information-gain policy and its baselines behave when follow-up measurements are noisier, signals are weaker, or noise has heavier tails than the policy assumes.

## Policy model versus outcome model

The policy continues to:
- use the declared signal-presence prior;
- calculate expected information gain under a Gaussian follow-up likelihood with noise sigma 1.35;
- assume signal-mean scale 1.0;
- update the posterior under that same Gaussian likelihood;
- select actions using its model-expected information gain per simulated cost unit.

The follow-up outcome generator can instead use the following scenarios:

| Scenario | Actual noise | Actual signal mean | Actual noise family |
|---|---:|---:|---|
| `matched` | 1.0 × policy sigma | 1.0 × policy signal | Gaussian |
| `higher_noise` | 1.5 × policy sigma | 1.0 × policy signal | Gaussian |
| `weaker_signal` | 1.0 × policy sigma | 0.7 × policy signal | Gaussian |
| `heavy_tailed_noise` | 1.0 × policy sigma | 1.0 × policy signal | Student-t, df=3 |
| `combined_mismatch` | 1.5 × policy sigma | 0.7 × policy signal | Student-t, df=3 |

Student-t noise is rescaled to unit variance before applying the noise multiplier. These are explicit stress-test perturbations, not empirically fitted TESS noise models.

The mismatch applies to follow-up measurements only. The initial public evidence and initial posterior use the same IB1 likelihood across scenarios. Action effects and cost units are not misspecified in this experiment.

## Repeated-seed design

The default experiment uses five independent IB1.0 dataset seeds:
`20261215` through `20261219`, with 250 cases per scenario family. The same dataset seed and policy seed are paired across outcome-model scenarios. This keeps the initial evidence, initial posterior and first actions fixed while changing only the follow-up outcome generator.

The dataset draws come from the same seven IB1.0 scenario families and the same two held-out test families. They are new random draws within the existing family design, not unseen-family generalization.

The report includes:
- per-seed and aggregate strategy metrics;
- mean and population standard deviation across dataset seeds;
- paired expected-information-gain versus random differences for Brier score, log loss and accuracy;
- the number of seeds where expected information gain has lower Brier score than random;
- the change in expected-information-gain Brier score relative to the matched scenario.

Seed-level standard deviations are descriptive. Five seeds do not provide strong inferential power, and these summaries are not confidence intervals or significance tests.

## Reproduction

Full default run (five seeds and all five outcome scenarios):

```bash
python -m unseen.evaluate_bayesian_follow_up_misspecification \
  --per-family 250 --draws 64 \
  --output results/independent_benchmark/ib1_bayesian_follow_up_model_misspecification.json
```

A shorter smoke run:

```bash
python -m unseen.evaluate_bayesian_follow_up_misspecification \
  --dataset-seeds 20261215 20261216 --per-family 40 --draws 16 \
  --scenarios matched combined_mismatch \
  --output results/independent_benchmark/ib1_bayesian_follow_up_model_misspecification_smoke.json
```

The GitHub Actions workflow runs the five default dataset seeds for the matched, higher-noise and combined-mismatch scenarios and uploads the JSON report as an artifact.

## Interpretation limits

- This is a synthetic follow-up measurement stress test, not a physical TESS/Kepler/Gaia instrument simulator.
- Only follow-up measurement noise family, noise scale and signal-mean scale are perturbed. Initial evidence likelihood, action effects, action costs and the IB1 scenario generator remain as declared.
- The policy continues to use the baseline Gaussian likelihood even when the actual outcome generator differs. The experiment measures consequences of that deliberate mismatch; it does not automatically recalibrate the policy.
- The same seven scenario families and two held-out test families are used across seeds. No new-family or real-astronomy generalization is established.
- Ground-truth physical presence is used only by the follow-up outcome simulator to select the null/signal branch and by final scoring. It is not passed to the action policy. Hidden physical depth is not passed to the outcome simulator; signal parameters are sampled from the current model posterior.
- Cost units are synthetic bookkeeping, not telescope time or money. The experiment is not an observing scheduler.
- Results must not be described as calibrated real-world uncertainty, mission completeness, or astronomical discovery performance.
