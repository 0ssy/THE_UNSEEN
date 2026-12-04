# THE UNSEEN

## Project Progress Report: From Synthetic Benchmark to Real TESS Observations

**Project:** THE UNSEEN --- An AI Benchmark for Astronomical
Non-Detection, Observation Bias and Evidence-Aware Decision Making\
**Report date:** 4 December 2026\
**Current real-data pilot target:** TIC 25155310 (WASP-126)\
**Current data source:** TESS SPOC light curves, Sectors 1--5

------------------------------------------------------------------------

## 1. Executive summary

THE UNSEEN has progressed from an initial benchmark concept and
synthetic-data prototype into a working research pipeline that can
retrieve, inspect, preprocess and analyse real astronomical
observations.

The project began with a central question:

> Can an AI system distinguish a genuine absence of an astronomical
> signal from a failure to detect that signal because the observations
> were incomplete, noisy or insufficiently sensitive?

The work has developed in two connected tracks:

1.  **Benchmark development:** designing synthetic observations,
    training and evaluating a model, testing uncertainty and abstention,
    and exploring follow-up observation strategies.
2.  **Real-data pilot:** retrieving real TESS light curves, inspecting
    their quality, preprocessing them, injecting artificial transit
    signals, conducting injection-recovery experiments, and performing a
    broad transit-like signal search followed by candidate diagnostics.

The current TESS pilot has produced a promising repeating transit-like
signal with a period of approximately **3.288746896 days**. The signal
appears across five processed TESS sectors, with a median measured event
depth of approximately **0.65067%** across 36 measurable transit events.

These are substantial research and engineering achievements. The current
result is a well-supported candidate for further investigation, not a
claim that THE UNSEEN has independently confirmed a new planet.

------------------------------------------------------------------------

## 2. The research problem and project direction

THE UNSEEN focuses on a scientific reasoning problem that is easy to
overlook: **not seeing a signal is not necessarily evidence that the
object or phenomenon is absent.**

A signal may go undetected because:

-   the observation did not cover the relevant time;
-   the instrument was not sensitive enough;
-   the data contained substantial noise;
-   the event occurred during a data gap;
-   the observation was too short or incomplete;
-   the signal was weaker than the detection threshold.

The benchmark is intended to test whether an AI system can reason about
these limitations rather than automatically treating non-detection as
absence.

The planned benchmark tasks are:

1.  **Detection versus absence:** distinguish a detected signal from
    evidence that supports absence within stated assumptions.
2.  **Observation completeness:** determine whether the observations
    adequately covered the relevant phenomenon.
3.  **Evidence reliability:** assess whether the available measurements
    are sufficiently reliable.
4.  **Next-best observation:** recommend a follow-up observation that
    could reduce uncertainty.
5.  **Scientific uncertainty:** express uncertainty and abstain when the
    evidence is insufficient.

The project also explores whether these capabilities can generalise
beyond one synthetic data generator and eventually across real
astronomical sources and instruments.

------------------------------------------------------------------------

## 3. Benchmark development: synthetic data

### 3.1 Initial prototype and limitations

The first synthetic generator and baseline agent shared decision rules.
This produced perfect evidence-label agreement, but that agreement was
circular: the agent was effectively reproducing the generator's rules.

The initial model also exposed a potential shortcut. Hidden object
presence was correlated with scenario characteristics, allowing a model
to learn relationships that did not adequately test the intended
reasoning task.

These findings motivated a redesign rather than treating early high
scores as proof of scientific reasoning.

### 3.2 Version 2

Version 2 made hidden object presence independent of the observation
conditions. It varied:

-   observed fraction;
-   relative sensitivity;
-   noise level;
-   event coverage;
-   signal strength and measured signal-to-noise proxy.

This exposed how difficult it was for a simple baseline to classify the
evidence categories under the redesigned conditions.

### 3.3 Version 3

Version 3 further refined the generator. Object presence remained
independently sampled, while observation conditions were separately
generated.

The V3 dataset contained 5,000 scenarios:

  Property                    Count
  ------------------------- -------
  Object present              2,481
  Object absent               2,519
  Adequate observations       3,009
  Inadequate observations     1,991

Evidence labels:

  Evidence label                           Count
  -------------------------------------- -------
  Absence supported within assumptions     1,642
  Inconclusive                               324
  Missed due to observation                1,843
  Signal detected                          1,191

The 60% adequate-observation proportion is a benchmark design choice. It
is not a claim about the frequency of adequate observations in real
astronomical surveys.

The synthetic signal model is simplified. It is not a physically
validated TESS instrument simulator.

### 3.4 Machine-learning model

A Random Forest classifier was trained using five public observation
features:

-   observed fraction;
-   relative sensitivity;
-   noise level;
-   event coverage;
-   signal-to-noise proxy.

Training used 4,000 examples, with 1,000 held out for testing.

  Metric                Training/test split
  ------------------- ---------------------
  Accuracy                           0.8550
  Balanced accuracy                  0.8549
  ROC AUC                            0.9451
  Brier score                        0.0943

An independent synthetic evaluation using 2,000 newly generated samples
from the same V3 generator produced:

  Metric                Independent synthetic evaluation
  ------------------- ----------------------------------
  Accuracy                                        0.8480
  Balanced accuracy                               0.8483
  ROC AUC                                         0.9350
  Brier score                                     0.1010

The dummy prior baseline had accuracy 0.5040, balanced accuracy 0.5000
and Brier score 0.2500 on the training/test split.

These results show that the model learns useful patterns within the V3
synthetic framework. They do **not** establish generalisation to real
TESS observations or to independently designed simulation families.

### 3.5 Robustness and abstention

The model was evaluated across observation-quality groups.

  --------------------------------------------------------------------------
  Evaluation           Accuracy       Balanced    Brier score        ROC AUC
  group                               accuracy                
  -------------- -------------- -------------- -------------- --------------
  Adequate               0.9207         0.9210         0.0589         0.9714
  observations                                                

  Inadequate             0.7423         0.7422         0.1622         0.8428
  observations                                                

  Low noise              0.9258         0.9258         0.0508         0.9834

  Moderate noise         0.8206         0.8205         0.1204         0.9064

  High noise             0.7059         0.7086         0.1871         0.7860
  --------------------------------------------------------------------------

The groups overlap where the definitions allow it; they are not all
mutually exclusive partitions.

An abstention evaluation showed the trade-off between making more
predictions and accepting only higher-confidence predictions:

  -----------------------------------------------------------------------
  Confidence               Coverage         Abstention     Accuracy among
  threshold                                                      accepted
  -------------- ------------------ ------------------ ------------------
  0.50                      100.00%              0.00%             0.8480

  0.60                       89.85%             10.15%             0.8870

  0.70                       78.55%             21.45%             0.9230

  0.80                       65.45%             34.55%             0.9542

  0.90                       51.85%             48.15%             0.9788
  -----------------------------------------------------------------------

The model's confidence score is a confidence proxy and should not
automatically be interpreted as a perfectly calibrated probability.

### 3.6 Follow-up observation experiments

A transparent heuristic was developed to identify which observation
limitation should be addressed next. It considers:

-   observation coverage;
-   sensitivity;
-   noise;
-   event coverage.

The project then simulated one-step and sequential follow-up
improvements, compared random, largest-deficiency and
simultaneous-improvement strategies, and explored illustrative
observation costs and success probabilities.

These experiments helped establish a framework for evaluating follow-up
decisions. However, the simulated improvement values, costs and success
probabilities are assumptions used for experimentation, not measured
telescope scheduling outcomes. The results do not establish that one
strategy is scientifically superior in real observing programmes.

------------------------------------------------------------------------

## 4. Transition to real astronomical observations

The project moved beyond synthetic data by retrieving real TESS
observations for **TIC 25155310**, also identified as WASP-126.

Five SPOC light curves were downloaded:

  TESS sector     Original cadences
  ------------- -------------------
  Sector 1                   19,261
  Sector 2                   18,699
  Sector 3                   19,412
  Sector 4                   15,973
  Sector 5                   17,971
  **Total**              **91,316**

The downloaded products used 120-second cadence data.

The retrieval stage also saved search provenance and downloaded FITS
products. The raw data are retained separately from processed outputs.

### 4.1 Data inspection

The light curves were inspected for:

-   missing flux values;
-   quality flags;
-   cadence spacing;
-   time coverage;
-   large time gaps;
-   sector-specific data differences.

The initial inspection identified 80,966 rows with valid SAP flux
measurements across the five sectors. Quality flags and missing values
were not treated as interchangeable: a cadence can have a recorded flux
value and still carry a quality flag.

### 4.2 Preprocessing

The initial preprocessing used PDCSAP flux, normalised by the median
flux within each sector.

The initial usable-data selection required:

-   valid time;
-   valid PDCSAP flux;
-   `QUALITY == 0`.

The processed files retained the original rows and relevant quality
information. No interpolation was used to fill missing observations.

A total of **80,954 cadences** were selected for the initial analysis.

This is a conservative pilot filter, not a final scientifically
validated quality mask. Quality-bit meanings and the effects of the
selection on the time sampling still require review.

------------------------------------------------------------------------

## 5. Injection and recovery experiments

Artificial box-shaped transit signals were injected into the processed
TESS light curves.

The initial injection grid used:

-   periods of 2, 4 and 7 days;
-   depths of 0.1%, 0.3% and 0.5%;
-   a duration of 2 hours;
-   five TESS sectors.

This produced **45 injection experiments**.

A Box Least Squares (BLS) search then evaluated whether the injected
period could be recovered within the defined period tolerance.

### 5.1 Preliminary recovery results

  Injected depth     Recovered experiments   Recovery rate
  ---------------- ----------------------- ---------------
  0.1%                                0/15            0.0%
  0.3%                                7/15           46.7%
  0.5%                               14/15           93.3%
  **All depths**                 **21/45**       **46.7%**

By injected period:

  Period     Recovered experiments   Recovery rate
  -------- ----------------------- ---------------
  2 days                     10/15           66.7%
  4 days                      7/15           46.7%
  7 days                      4/15           26.7%

These results demonstrate that recovery depends on signal depth and
period in this pilot setup. The lower recovery at longer periods is
consistent with the limited number of repeated events available in
individual sectors.

This was a restricted recovery search around the known injected period,
not a blind planet-discovery experiment. The injections used a
simplified box-shaped signal and one deterministic epoch per
sector-period combination. The 46.7% result is therefore a preliminary
experiment, not a general TESS completeness estimate.

------------------------------------------------------------------------

## 6. Broad blind search for transit-like signals

A major project decision was to avoid building the main search around a
known planet or a preselected period.

The search was therefore designed to examine a broad period range rather
than being instructed to look only for the known WASP-126 b period.

The combined processed light curve contained:

-   **80,954 usable cadences**;
-   a time baseline of approximately **138.327 days**;
-   a search period range of **0.5 to 13 days**;
-   approximately **883,119 trial periods** in the BLS search grid.

The search completed and produced a ranked candidate list.

### 6.1 Leading candidate peaks

The highest-ranked peaks clustered around a period of approximately
3.2887 days.

  Candidate        Period (days)   Measured depth (%)
  -------------- --------------- --------------------
  CANDIDATE_01       3.288746896               0.6497
  CANDIDATE_02       3.288888217               0.6483
  CANDIDATE_03       3.288605586               0.6472
  CANDIDATE_04       3.287404947               0.5874
  CANDIDATE_05       3.286017064               0.4461
  CANDIDATE_06       3.291599231               0.4415
  CANDIDATE_07       6.577483388               0.6396
  CANDIDATE_08       6.577860250               0.6383
  CANDIDATE_09       1.644410078               0.3343
  CANDIDATE_10       1.644457187               0.3337

Several peaks are close to harmonics or alternate period representations
of the leading signal. They should not be counted as ten independent
astronomical objects.

The leading candidate's reported `depth_snr` values were unusually low.
A later diagnostic review highlighted a possible unit-consistency issue
in the original depth/uncertainty calculation. This is why the master
validation work includes a unit audit. The original `depth_snr` values
should not be presented as formal detection significances.

------------------------------------------------------------------------

## 7. Candidate diagnostics

The leading candidate was then examined using several complementary
diagnostics.

### 7.1 Combined phase-folded light curve

The phase-folded light curve shows a repeating flux decrease centred on
the predicted transit phase.

The measured combined depth in the earlier diagnostic was approximately
0.65069%.

The diagnostic also measured:

-   3,117 in-transit cadences;
-   77,837 out-of-transit cadences;
-   out-of-transit robust scatter of approximately 0.00135032 in
    relative flux.

The ratio of transit depth to out-of-transit scatter was reported as a
descriptive diagnostic only. It is not a formal detection significance
or false-alarm probability.

### 7.2 Sector-level consistency

The earlier sector validation reported:

  Sector           Measured depth (%)   Observed events
  -------------- -------------------- -----------------
  1                            0.6473               8/8
  2                            0.6577               8/8
  3                            0.6712               6/6
  4                            0.6542               6/8
  5                            0.6338               8/8
  **Combined**             **0.6516**         **36/42**

The later master diagnostic uses a different event-counting convention:
it counts predicted event centres within each individual sector's time
range. It consequently reports 38 predicted events across the sector
ranges, rather than the earlier overall-baseline count of 42.

These counts answer slightly different coverage questions and should not
be treated as contradictory measurements.

### 7.3 Consolidated master validation

A single master script was created to bring the principal diagnostics
together.

Its latest run reported:

  Measurement                                                  Result
  --------------------------------------- ---------------------------
  Candidate period                                   3.288746896 days
  Transit epoch                                      1327.521626 BTJD
  Assumed duration                                        3.000 hours
  Predicted events across sector ranges                            38
  Fully covered events                                             35
  Partially covered events                                          1
  Unobserved events                                                 2
  Measurable event depths                                          36
  Median event depth                                         0.65067%
  Robust event-depth scatter                0.02298 percentage points
  Odd-even median-depth difference          0.00408 percentage points
  Out-of-transit robust scatter                             0.0013503

The sector-level median depths were:

  Sector     Fully covered / predicted   Median event depth
  -------- --------------------------- --------------------
  1                                8/8             0.63963%
  2                                8/8             0.66631%
  3                                5/6             0.66218%
  4                                6/8             0.66103%
  5                                8/8             0.64499%

The odd-even depth difference is small relative to the measured
event-depth scatter. This is encouraging as a diagnostic, but it is not
a formal odd-even statistical test.

### 7.4 Secondary-phase diagnostic

A phase-0.5 region was examined for a possible secondary brightness dip.

The earlier vetting run measured a secondary-depth diagnostic of
approximately -0.0005301%. The script explicitly did not claim a
significant secondary eclipse.

A non-detection in this diagnostic does not by itself rule out an
eclipsing binary or other astrophysical alternatives.

### 7.5 Diagnostic outputs

The master script saves:

-   `master_transit_event_measurements.csv`
-   `master_sector_summary.csv`
-   `master_validation_summary.json`
-   `master_validation_diagnostics.png`

These files are written to:

`data/processed/tess_master_validation/`

This provides a repeatable output record for the current pilot.

------------------------------------------------------------------------

## 8. What has been achieved

The project has completed a substantial set of technical and research
milestones.

### Benchmark and modelling

-   Defined the scientific problem of distinguishing absence from
    non-detection.
-   Established five benchmark task categories.
-   Built and revised a synthetic observation generator.
-   Identified and corrected an early circular-labeling problem.
-   Made hidden object presence independent of observation conditions in
    the redesigned generator.
-   Trained a machine-learning baseline.
-   Evaluated it on held-out and independent samples from the same
    generator.
-   Examined performance under different observation-quality conditions.
-   Evaluated abstention and confidence-coverage trade-offs.
-   Built follow-up observation heuristics and simulation experiments.

### Real-data pipeline

-   Installed and used the astronomy data libraries.
-   Retrieved five real TESS SPOC light curves.
-   Preserved raw downloads and provenance information.
-   Inspected data quality, missing flux and quality flags.
-   Preprocessed and normalised sector light curves.
-   Created synthetic transit injections in real light curves.
-   Ran BLS injection-recovery experiments.
-   Built a broad-period blind-search pipeline.
-   Ranked transit-like candidate peaks.
-   Examined the leading candidate's phase-folded light curve.
-   Compared the signal across individual TESS sectors.
-   Measured event-depth consistency.
-   Compared odd and even transit events.
-   Examined the secondary phase and out-of-transit variability.
-   Consolidated the checks into one master validation script.

This is a meaningful transition from a conceptual benchmark and
synthetic prototype to a working real-observation analysis pipeline.

------------------------------------------------------------------------

## 9. What the current evidence supports

The current pilot supports the following carefully bounded statements:

1.  A broad BLS search of the processed TESS light curve identified a
    prominent repeating transit-like signal near 3.288746896 days.
2.  The signal appears in the five processed sector light curves.
3.  Thirty-six event depths were measurable in the latest consolidated
    diagnostic.
4.  The median measured event depth was approximately 0.65067%.
5.  The measured event depths show relatively modest scatter across the
    observed events.
6.  The odd-even median-depth difference is small compared with the
    measured event-depth scatter.
7.  The real-data workflow is now capable of producing repeatable search
    and diagnostic outputs.

These statements describe what the analysis measured. They do not claim
that the pipeline has independently discovered or confirmed a planet.

TIC 25155310 is associated with WASP-126, which has a known transiting
planet, WASP-126 b. This makes the target useful as a known-signal
validation case. The blind-search result should still be distinguished
from catalogue knowledge: a catalogue match is external context, not
independent confirmation by this pipeline.

------------------------------------------------------------------------

## 10. Remaining scientific limitations

The limitations below are not evidence that the work has failed. They
identify the next scientific tests needed to strengthen the result.

### 10.1 False-alarm probability

The current BLS and diagnostic scripts do not calculate a formal
false-alarm probability. A future analysis should compare the candidate
statistic with an appropriate null distribution, using methods such as
carefully designed permutation, bootstrap or injection-based tests.

### 10.2 Correlated noise

The current scatter summaries are descriptive. They do not fully model
time-correlated instrumental noise, stellar variability or other
systematic effects.

### 10.3 Eclipsing-binary alternatives

The small odd-even depth difference is useful, but it does not rule out
an eclipsing binary. Further checks should include centroid behaviour,
pixel-level diagnostics, morphology and additional astrophysical
vetting.

### 10.4 Pixel and centroid diagnostics

The next important real-data step is to determine whether the apparent
flux decrease is centred on the target star or could be caused by a
nearby contaminating source.

### 10.5 Preprocessing choices

The current `QUALITY == 0` selection and sector median normalisation are
initial pilot choices. Their effects on data coverage, signal shape and
recovery should be tested against alternative defensible preprocessing
approaches.

### 10.6 Independent validation

The synthetic model has so far been evaluated on new samples from the
same V3 generator. This is not the same as evaluation on an
independently designed simulator or on a broad real astronomical
dataset.

### 10.7 Scope of the pilot

The real-data pilot currently uses one target star across five TESS
sectors. It demonstrates a working analysis pipeline, but it does not
yet establish performance across many stars, instruments or observing
programmes.

------------------------------------------------------------------------

## 11. Recommended next steps

The following sequence is recommended.

### Priority 1 --- Pixel and centroid validation

-   Examine target pixel files where available.
-   Check whether the flux decrease is accompanied by a centroid shift.
-   Inspect nearby sources and possible contamination.
-   Compare sector-level centroid behaviour.

### Priority 2 --- Statistical significance and correlated noise

-   Develop a suitable null model for the BLS search.
-   Estimate false-alarm behaviour using an appropriate resampling or
    simulation design.
-   Examine time-correlated residuals.
-   Compare candidate strength against realistic noise alternatives.

### Priority 3 --- Independent catalogue cross-match

-   Compare the blind-search period and epoch with authoritative
    astronomical catalogues.
-   Record catalogue matches separately from pipeline-generated
    evidence.
-   Preserve the distinction between recovering a known signal and
    independently confirming its astrophysical interpretation.

### Priority 4 --- Improve injection and recovery

-   Add more injection epochs and a broader range of periods and
    durations.
-   Include a more realistic transit shape where appropriate.
-   Evaluate recovery over a broader parameter grid.
-   Track missed events and data gaps.
-   Avoid treating the current 45-experiment result as a general
    completeness curve.

### Priority 5 --- Expand the real-data sample

-   Select additional TESS targets with different observation
    conditions.
-   Include targets with known signals and carefully selected
    non-detection cases.
-   Keep source-level separation between development and evaluation
    samples.
-   Record observation completeness and sensitivity for every target.

### Priority 6 --- Connect the real-data work to THE UNSEEN benchmark

-   Translate real observation conditions into benchmark features.
-   Preserve the distinction between object presence and whether the
    available data could reveal it.
-   Develop evidence-grounded explanations and abstention criteria.
-   Evaluate whether the benchmark's next-observation recommendations
    remain useful on real observations.

------------------------------------------------------------------------

## 12. Research integrity and reporting principles

THE UNSEEN should continue to follow these principles:

-   A non-detection is not automatically evidence of absence.
-   An unobserved event is not a missed detection.
-   A promising periodic signal is not automatically a planet.
-   A known catalogue match is not an independent discovery.
-   Synthetic performance must not be presented as real astronomical
    performance.
-   Diagnostic scatter ratios must not be presented as formal detection
    significances.
-   Simulated follow-up success must not be presented as a measured
    telescope outcome.
-   Limitations should be reported alongside results.
-   Every result should retain its data provenance, assumptions and
    analysis settings.

These principles are central to the project's purpose. THE UNSEEN is
intended to assess whether AI systems reason responsibly when evidence
is incomplete, uncertain or constrained by observation conditions.

------------------------------------------------------------------------

## 13. Conclusion

THE UNSEEN has made substantial progress.

It now has a revised synthetic benchmark, a trained and evaluated
baseline model, robustness and abstention experiments, follow-up
observation simulations, and a working pipeline for real TESS
observations.

The real-data pilot has progressed through data retrieval, quality
inspection, preprocessing, signal injection, recovery testing, broad
blind search and multi-sector candidate diagnostics. The leading
blind-search candidate shows a repeating transit-like signal near
3.288746896 days, with a median measured depth of approximately 0.65067%
across 36 measurable events in five TESS sectors.

The appropriate conclusion is not that the project has already confirmed
a new planet. The appropriate conclusion is that **THE UNSEEN has
reached a working real-data research stage and has produced a promising,
repeatable candidate-analysis result that now merits deeper statistical
and astrophysical validation.**

The next phase should strengthen the evidence, test alternative
explanations and expand the sample. This will move the project closer to
its larger objective: building and evaluating AI systems that understand
not only what astronomical observations reveal, but also what they
cannot yet establish.

------------------------------------------------------------------------

**Project status:** Synthetic benchmark and baseline evaluation
completed; real TESS pilot pipeline operational; leading transit-like
candidate undergoing further validation.
