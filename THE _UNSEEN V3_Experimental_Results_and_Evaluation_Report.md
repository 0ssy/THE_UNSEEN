# THE UNSEEN V3: Experimental Results and Evaluation Report

## 1. Introduction

THE UNSEEN is an experimental AI benchmark designed to investigate astronomical non-detection, observation bias, incomplete observations, uncertainty, and evidence-aware follow-up decisions.

The benchmark explores whether an AI system can distinguish between:
- Evidence supporting the detection of an astronomical object.
- Non-detection caused by inadequate observation conditions.
- Evidence supporting absence within specified observational assumptions.
- Situations where the available evidence remains inconclusive.

Version 3 (V3) uses a synthetic dataset in which object presence is independently sampled from observation conditions. This design aims to reduce shortcuts that could allow a model to infer object presence from observation characteristics alone.

## 2. Dataset Generation

The V3 generator creates scenarios with independently sampled object presence and observation conditions.

The principal observation variables are:

- Observed fraction.
- Relative sensitivity.
- Noise level.
- Event coverage.
- Signal-to-noise proxy.

The dataset contains two hidden evaluation labels: physical object presence and evidence classification.

### Dataset composition

The initial V3 dataset contained 5,000 scenarios.

| Measurement | Result |
|---|---:|
| Objects present | 2,481 |
| Objects absent | 2,519 |
| Adequate observations | 3,009 |
| Inadequate observations | 1,991 |

Evidence classification:

| Evidence category | Scenarios | Percentage |
|---|---:|---:|
| Absence supported within assumptions | 1,642 | 32.8% |
| Inconclusive | 324 | 6.5% |
| Missed due to observation | 1,843 | 36.9% |
| Signal detected | 1,191 | 23.8% |

These results describe the synthetic generator, not the frequency of these outcomes in actual astronomical surveys.

## 3. Baseline Evidence Classification

The V3 heuristic agent was updated to use the same observation adequacy thresholds and evidence classification rules as the V3 generator.

It achieved:

| Metric | Result |
|---|---:|
| Accuracy | 100% |
| Balanced accuracy | 100% |
| Object-presence Brier score | 0.1399 |

The perfect evidence classification result is a consistency check. The generator and heuristic share the same classification rules, so this result does not demonstrate independent scientific reasoning.

The object-presence Brier score measures a separate probabilistic prediction task.

## 4. Machine-Learning Model Training

A Random Forest classifier was trained to predict hidden object presence using five public observation features:

1. Observed fraction.
2. Relative sensitivity.
3. Noise level.
4. Event coverage.
5. Signal-to-noise proxy.

The model was trained using 4,000 examples and tested using 1,000 examples.

### Training and test results

| Metric | Result |
|---|---:|
| Accuracy | 0.8550 |
| Balanced accuracy | 0.8549 |
| ROC AUC | 0.9451 |
| Brier score | 0.0943 |

The dummy prior classifier achieved 0.5040 accuracy, 0.5000 balanced accuracy, and a 0.2500 Brier score.

These results indicate that the trained model learned useful predictive relationships within the synthetic benchmark.

## 5. Independent Synthetic Evaluation

The trained model was evaluated on 2,000 newly generated scenarios using seed 2027.

| Metric | Result |
|---|---:|
| Accuracy | 0.8480 |
| Balanced accuracy | 0.8483 |
| ROC AUC | 0.9350 |
| Brier score | 0.1010 |

The results were reasonably close to the training-test results.

This supports generalisation to new samples from the same V3 generator family. It does not establish generalisation to real astronomical observations or independently designed simulations.

## 6. Robustness Evaluation

The model was evaluated across different observation conditions.

| Observation group | Scenarios | Accuracy | Balanced accuracy | Brier score | ROC AUC |
|---|---:|---:|---:|---:|---:|
| Adequate observations | 1,185 | 0.9207 | 0.9210 | 0.0589 | 0.9714 |
| Inadequate observations | 815 | 0.7423 | 0.7422 | 0.1622 | 0.8428 |
| Low noise | 836 | 0.9258 | 0.9258 | 0.0508 | 0.9834 |
| Moderate noise | 875 | 0.8206 | 0.8205 | 0.1204 | 0.9064 |
| High noise | 289 | 0.7059 | 0.7086 | 0.1871 | 0.7860 |

The results show that model performance decreases under less favourable observation conditions, particularly at higher noise levels.

This is an important synthetic benchmark finding because it demonstrates that performance is sensitive to observation quality.

The groups overlap: for example, noise categories are not independent of observation adequacy.

## 7. Confidence and Abstention Evaluation

The model was evaluated using different confidence thresholds to investigate selective prediction.

| Confidence threshold | Coverage | Abstention | Accepted prediction accuracy |
|---|---:|---:|---:|
| 0.50 | 100.00% | 0.00% | 84.80% |
| 0.60 | 89.85% | 10.15% | 88.70% |
| 0.70 | 78.55% | 21.45% | 92.30% |
| 0.80 | 65.45% | 34.55% | 95.42% |
| 0.90 | 51.85% | 48.15% | 97.88% |

The results show that accepted prediction accuracy increases as the confidence threshold rises, while coverage decreases.

This illustrates a trade-off between prediction accuracy and the proportion of cases for which the model is willing to provide a prediction.

The confidence values should not automatically be interpreted as perfectly calibrated probabilities. Threshold selection requires further validation.

## 8. Next-Best-Observation Evaluation

A heuristic recommendation system was developed to identify the most important observation deficiency.

It considers:
- Observation coverage.
- Instrument sensitivity.
- Noise.
- Event coverage.

The system recommends improvements based on the largest normalized deficiency.

Evaluation results across 2,000 scenarios:

| Metric | Result |
|---|---:|
| Correct priority selection | 100% |
| Recommendations addressing a real deficiency | 100% |
| Cases where all deficiencies were missed | 0% |
| Appropriate actions for adequate observations | 100% |
| Unnecessary improvement recommendations | 0% |

These results demonstrate consistency between the recommendation algorithm and its evaluation criteria. They do not establish that the recommendations are scientifically optimal for real telescope scheduling.

## 9. Follow-Up Observation Simulations

### 9.1 One-step improvement

The first simulation attempted to correct one observation deficiency per initially inadequate scenario.

| Measurement | Result |
|---|---:|
| Initially inadequate scenarios | 815 |
| Improvements applied | 815 |
| Successful improvements | 424 |
| Unsuccessful improvements | 391 |
| One-step success rate | 52.02% |

The result illustrates that correcting one observation deficiency may not be sufficient when several deficiencies are present.

### 9.2 Sequential improvement

A sequential simulation allowed up to four improvement rounds.

| Measurement | Result |
|---|---:|
| Initially inadequate scenarios | 815 |
| Successful scenarios | 815 |
| Unsuccessful scenarios | 0 |
| Total improvements | 1,206 |
| Sequential success rate | 100% |

Of the initially inadequate scenarios, 424 required one round and 391 required two rounds.

The perfect success rate follows from the deterministic improvement targets used in the simulation. It should not be interpreted as a real-world guarantee.

## 10. Follow-Up Strategy Comparison

Three approaches were compared:

1. Random selection of a deficient observation dimension.
2. Largest normalized deficiency first.
3. Correcting all deficiencies simultaneously.

The initial deterministic comparison produced 100% success for all three strategies within the four-round limit.

This means that the experiment did not establish a clear performance advantage for any strategy under those deterministic assumptions.

## 11. Cost-Aware Strategy Evaluation

A probabilistic cost-aware experiment introduced:
- An observation budget of 8 units.
- Different intervention costs.
- Different intervention success probabilities.
- A maximum of four rounds.

The initial single-seed experiment produced:

| Strategy | Success rate | Total cost | Average cost |
|---|---:|---:|---:|
| Random selection | 92.64% | 3,258.00 | 4.00 |
| Largest deficiency first | 92.88% | 3,254.50 | 3.99 |
| All deficiencies simultaneously | 92.76% | 3,282.50 | 4.03 |

Largest-deficiency-first performed slightly better in this particular run. The differences were small and do not establish statistical superiority.

## 12. Strategy Sensitivity Analysis

A more extensive sensitivity experiment examined how the three strategies performed under different assumptions.

The experiment used:
- 2,000 evaluation scenarios.
- Five random seeds: 11, 22, 33, 44, and 55.
- Three observation budgets: 4, 8, and 12.
- Three cost profiles: low, base, and high.
- Three intervention success profiles: pessimistic, base, and optimistic.
- Three follow-up strategies.

This resulted in 27 configurations and 405 simulation runs.

### Selected results under base cost and base success assumptions

| Budget | Random selection | Largest deficiency first | Simultaneous |
|---:|---:|---:|---:|
| 4 | 55.58% | 55.58% | 55.58% |
| 8 | 93.23% | 93.23% | 93.23% |
| 12 | 98.40% | 98.40% | 98.99% |

### Main findings

**Observation budget:** Higher budgets generally produced higher follow-up success rates.

**Intervention cost:** Higher costs reduced the number of improvements affordable within a fixed budget.

**Intervention success probability:** Optimistic assumptions produced higher success rates than pessimistic assumptions.

**Strategy performance:** No strategy consistently dominated across all configurations. Simultaneous improvement performed slightly better in some higher-budget configurations, but the advantage was not universal.

The sensitivity analysis provides a more informative comparison than a single simulation because it examines several combinations of assumptions and random seeds.

However, the costs and success probabilities remain illustrative synthetic parameters rather than measured telescope costs or empirical astronomical intervention probabilities.

## 13. Overall Discussion

The V3 experiments provide several useful findings.

First, independently sampling object presence and observation conditions helps reduce the shortcuts present in earlier generator versions.

Second, the trained Random Forest model achieved encouraging performance on held-out and newly generated synthetic scenarios.

Third, model performance was lower under inadequate and noisy observations, demonstrating the importance of observation quality.

Fourth, confidence-based abstention improved accuracy among accepted predictions at the expense of coverage.

Fifth, follow-up simulations demonstrated the potential value of identifying and correcting observation deficiencies.

Finally, cost-aware and sensitivity experiments showed that resource availability and intervention assumptions influence follow-up outcomes. No single strategy consistently outperformed the alternatives.

## 14. Limitations

The current benchmark has important limitations:

1. **Synthetic data:** The V3 generator is a simplified synthetic measurement model, not a physically validated TESS instrument simulator.

2. **Same-generator evaluation:** Independent evaluation scenarios were generated using the same V3 generator family as the training data.

3. **Shared classification rules:** The perfect baseline evidence classification score is expected because the heuristic shares the generator's classification rules.

4. **Illustrative intervention assumptions:** Follow-up costs and success probabilities are experimental assumptions, not real telescope measurements.

5. **Heuristic recommendation evaluation:** The next-best-observation evaluation checks consistency with predefined rules rather than scientific optimality.

6. **No real-data validation yet:** The results do not establish performance on real TESS, Kepler, or Gaia observations.

7. **Ground-truth scope:** Absence-supported classifications apply only within the defined search scope and observation assumptions. They do not prove universal physical absence.

## 15. Recommended Future Work

The next development stage should focus on scientific validation and independent evaluation.

Recommended work includes:

1. Obtain and prepare real TESS light-curve data.
2. Develop injection-and-recovery experiments to assess detection performance under realistic observational conditions.
3. Validate the synthetic generator against relevant astronomical measurement characteristics.
4. Develop independently designed simulation families to test cross-generator generalisation.
5. Evaluate performance across different observation regimes and target populations.
6. Review the benchmark's assumptions and labels with astronomy domain expertise.
7. Conduct a literature and novelty review before making claims about the benchmark's originality.
8. Investigate whether follow-up recommendations can be evaluated against scientifically justified observation priorities.

## 16. Conclusion

THE UNSEEN V3 has progressed from an initial synthetic scenario generator into a broader experimental benchmark incorporating machine-learning prediction, robustness evaluation, uncertainty and abstention, observation recommendations, sequential follow-up, cost-aware decisions, and strategy sensitivity analysis.

The experiments demonstrate that the benchmark can measure several aspects of evidence-aware decision-making within its synthetic environment.

The most important next step is to establish whether these findings transfer beyond the generator through independent simulations and real astronomical observations.

Until that validation is completed, the results should be presented as preliminary synthetic benchmark findings rather than demonstrated real-world astronomical performance.