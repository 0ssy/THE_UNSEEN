# Follow-up evaluation on IB1

**Prepared by:** Manus AI  
**Dataset:** IB1.0, seed `20261205`  
**Partition:** 500 cases from the held-out `instrument_state_shift` and `multi_window_alias` families

## Evaluation method

The existing `recommend_next_observation` heuristic was applied to public IB1 evidence. Recommendations were fixed before the evaluator opened the hidden labels. The public evidence schema and checksums were validated, and the saved IB1 quality labels were checked against the quality rule in the dataset manifest.

A primary recommendation counted as a hit when its recommended dimension was deficient under the fixed IB1 quality rule. This measures agreement with an observation-quality rule. It does not verify the physical cause of a missed signal or the scientific value of a real follow-up observation.

IB1's quality rule uses minimum observed fraction 0.60, relative sensitivity 0.50, event coverage 0.50, maximum normalized noise 0.30, and at least one usable observation. The existing recommender uses different thresholds: 0.65, 0.55, 0.55, 0.25, and no explicit usable-observation check. Those legacy thresholds are retained rather than adjusted against the test set.

The budget experiment applies one deterministic change per selected dimension. Coverage is raised to 0.80, sensitivity to 0.75, noise is reduced to 0.15, or event coverage is raised to 0.75. Each action assumes that at least one usable sample is available afterward. The experiment does not simulate new photometry or detector outcomes.

## Results

Of the 500 test cases, 347 failed at least one IB1 quality condition and 153 passed them. The recommender's primary dimension matched an IB1-deficient dimension in 347 of the 347 inadequate cases. This agreement was 193/193 for `instrument_state_shift` and 154/154 for `multi_window_alias`.

The recommender proposed a quality-improvement action on 51 of the 153 cases that already met the IB1 rule. The discrepancy follows from its stricter legacy thresholds and shows that its action rule is not identical to the benchmark's quality definition.

| Action budget | Recommender: quality cases resolved | Random deficient-dimension rule | Largest IB1 gap rule |
|---:|---:|---:|---:|
| 0 | 0/347 (0.0%) | 0/347 (0.0%) | 0/347 (0.0%) |
| 1 | 328/347 (94.5%) | 328/347 (94.5%) | 328/347 (94.5%) |
| 2 | 340/347 (98.0%) | 340/347 (98.0%) | 340/347 (98.0%) |
| 3 | 347/347 (100.0%) | 347/347 (100.0%) | 347/347 (100.0%) |
| 4 | 347/347 (100.0%) | 347/347 (100.0%) | 347/347 (100.0%) |

The simulated runs used 373 action units to resolve all 347 inadequate cases, or 1.075 actions per initially inadequate case. One action unit is bookkeeping. It is not observing time, money, or a telescope-cost estimate. The three strategies have the same totals under this deterministic response model; this is not evidence that they would perform equally with real observations.

## What this evaluation does not measure

The IB1 simulator does not generate follow-up measurements, detector outcomes, posterior updates, or information content after a follow-up. Information gain is therefore not estimable. The evaluation also cannot establish whether further observation would resolve a real astronomical uncertainty, whether a recommendation is scientifically useful, or whether an observation would be cost-effective.

The saved result is `results/independent_benchmark/ib1_follow_up_evaluation.json`. Reproduce it from the project root with:

```bash
PYTHONPATH=src python -m unseen.evaluate_follow_up_ib1 --split test --seed 20261208
```

All reported follow-up outcomes are synthetic quality-threshold results. They do not describe a real telescope schedule or a real astronomical target.