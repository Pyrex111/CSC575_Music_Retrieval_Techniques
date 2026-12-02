# Style Modelling and Evaluation

CSC 575 - Cross-Genre Song Transformer

## Overview

This workstream implements symbolic accompaniment style modelling,
Jazz/Rock classification, candidate ranking, musical preservation
evaluation and listening study analysis.

The project transforms musical accompaniment toward a target genre
while preserving the original melody, tempo, harmonic structure and
phrase boundaries.

## Objective 1: Symbolic Style Representation

### PI1: Accompaniment Feature Extraction

The feature extraction module represents MIDI accompaniment using
21 numerical features. The melody track is excluded because the
transformation focuses on accompaniment.

| Feature | Description | Count |
|---|---|---:|
| Note density | Accompaniment notes per beat | 1 |
| Average note duration | Mean note duration in seconds | 1 |
| Average polyphony | Time-weighted simultaneous note count | 1 |
| Offbeat activity | Proportion of notes away from main beats | 1 |
| Average bass interval | Mean absolute interval between consecutive bass notes | 1 |
| Onset-position histogram | Note onset distribution across four beat subdivisions | 4 |
| Pitch-class distribution | Distribution of non-drum accompaniment pitch classes | 12 |
| Total | | 21 |

Implementation: `style_features.py`

Instrument program IDs are not directly included as classifier
features. Bass tracks are identified using General MIDI programs
32-39.

#### Onset Histogram Correction

Feature sensitivity experiments identified a floating-point issue
when note onsets occurred close to beat subdivision boundaries.

The corrected implementation snaps subdivision values to the nearest
integer when the difference is within a tolerance of 1e-7.
The modulo operation ensures that values close to the next beat
are assigned to the first histogram bin.

The correction preserves the existing feature names, feature order
and function interfaces.

Validation results:

- All 33 existing synthetic regression tests passed.
- All six controlled tempo-invariance tests passed.
- Histogram L1 differences were zero across the tested tempo changes.

The correction changes some extracted numerical values. Previously
trained models must remain associated with their original feature
extractor. Model retraining is required before adopting the corrected
extractor in the integrated ranking pipeline.

### PI2: Jazz/Rock Classification

Implementation: `style_classifier.py`

The classification pipeline supports:

- MIDI feature table construction.
- Dataset loading and validation.
- Composition-aware dataset splitting and leakage checks.
- Feature validation.
- Model training and validation.
- Model selection using validation macro-F1.
- Held-out classification evaluation.
- Classification reports and confusion matrices.
- Model and result serialization.

The final classifier must be trained and evaluated using the approved
composition-level dataset split.

#### Dataset Status

The dataset contains 60 prepared instrumental excerpts with equal
representation of Jazz and Rock.

| Split | Jazz | Rock | Total |
|---|---:|---:|---:|
| Training | 15 | 15 | 30 |
| Validation | 5 | 5 | 10 |
| Testing | 10 | 10 | 20 |
| Total | 30 | 30 | 60 |

The dataset preparation branch was inspected on December 2, 2026.

Branch: `Smit/dataset_preparation`

Commit: `b58b939b66986ff52061200c2b254034d6b31223`

The latest revision includes the replacement of the problematic
jazz_020 validation excerpt and the addition of a separate B1
baseline implementation.

The updated jazz_020 manifest and annotation metadata identify
Comin Home Baby as the source composition.

| Property | Previous excerpt | Updated excerpt |
|---|---|---|
| Source composition | The Girl from Ipanema | Comin Home Baby |
| Dataset split | Validation | Validation |
| Tempo | 116 BPM | 136 BPM |
| Melody track index | 2 | 7 |
| Bars | 16 | 24 |
| Phrases | 4 | 6 |

The source MIDI excerpt, annotation JSON, excerpt manifest and
corresponding B0 output have been modified. A corresponding B1
output has also been added.

The updated manifest and annotation provenance agree on the
replacement source composition and source hash prefix.

This verification confirms the repository changes and metadata
consistency. It does not independently establish the musical
correctness of the replacement excerpt or its annotations.

#### Frozen Manifest Verification

The SHA256 checksum of the committed excerpt manifest was compared
with the value stored in `data/manifest_frozen.json`.

Stored checksum:

```text
ab1b302b2cd5c3103aba5feb902f4ab9826b9918e483ddf6f0a905a86c3b0fbe
```

Actual checksum:

```text
c9bb08db7c4774ef39643faf97cb55b5017aeb690f4ad5e360caf1298aa044d0
```

The checksums do not match.

The frozen manifest must be updated and verified before the
dataset is treated as the final frozen evaluation revision.

#### Proposed Final Evaluation Split

The proposed evaluation protocol retains the existing training,
validation and test partitions.

Five original test excerpts were previously exposed during
development:

- rock_021
- rock_023
- jazz_022
- jazz_023
- jazz_026

The proposed reporting protocol is:

| Evaluation subset | Excerpts | Purpose |
|---|---:|---|
| Original training partition | 30 | Model fitting |
| Original validation partition | 10 | Model and configuration selection |
| Unexposed test subset | 15 | Primary held-out evaluation |
| Complete original test partition | 20 | Supplementary evaluation |

The 15-excerpt subset can be treated as held-out only if those
compositions remain unused during model fitting, feature selection,
configuration tuning and arrangement development.

The complete 20-excerpt results must disclose the previous
exposure of five test compositions.

The final protocol remains subject to team agreement and
verification of composition-level separation.

### PI3: Classifier Comparison

Two lightweight classifiers are implemented:

- Logistic Regression with feature standardization.
- Random Forest.

Model selection is based on validation macro-F1 rather than
performance on the final test set.

The synthetic classification tests achieved a macro-F1 of 1.0000.
These results verify pipeline functionality and do not represent
real-world genre classification performance.

#### December Development Classifier

The integrated development experiment was reproduced using
30 compositions from the original training pool.

| Measure | Result |
|---|---:|
| Development fitting compositions | 20 |
| Internal development check compositions | 10 |
| Selected classifier | Logistic Regression |
| Internal check macro-F1 | 0.899 |

The original validation and test partitions were not used in this
development experiment.

These results are provisional and were obtained using the original
feature extraction implementation before the onset histogram
correction.

The corrected jazz_020 excerpt belongs to the original validation
partition and was not used in these development experiments.

Final classifier performance using the corrected feature extractor
has not yet been measured.

### PI4: Error Analysis and Feature Importance

Implementation: `style_analysis.py`

The analysis module supports:

- Classification error identification.
- Permutation feature importance.
- Feature-group ablation.
- CSV and JSON result export.

The feature groups used for ablation are:

- Rhythm.
- Duration and polyphony.
- Bass intervals.
- Pitch-class distribution.

The November development analysis identified the following results:

| Excluded feature group | Macro-F1 |
|---|---:|
| None | 0.8990 |
| Rhythm | 0.7917 |
| Duration and polyphony | 0.8990 |
| Bass intervals | 0.8990 |
| Pitch-class distribution | 0.5833 |

These exploratory results suggest that pitch-class and rhythmic
features contributed to classification performance in the small
development sample.

Absolute pitch-class distributions may capture differences in musical
key rather than genre alone. Feature importance and ablation results
should therefore not be interpreted as causal evidence of genre
characteristics.

#### Feature Sensitivity Analysis

Implementation: `test_feature_controls.py`

Development experiments investigated sensitivity to:

- Instrument program substitutions.
- Tempo transformations.
- Phrase-level feature extraction.
- Onset-position histogram changes.

The experiments identified numerical instability in onset-position
histograms under tempo transformations. This motivated the
subdivision-boundary correction described under PI1.

The historical sensitivity experiments used the original feature
extractor and development model. Reproducing their original
classifier probabilities requires the corresponding original
feature implementation.

### PI5: Candidate Ranking

Implementation: `style_ranking.py`

Candidate arrangements are ranked using the predicted probability
of the requested target genre.

The ranking module:

- Extracts accompaniment features from candidate MIDI files.
- Calculates target-genre probabilities.
- Sorts candidates by descending style score.
- Exports ranked candidates as JSON.

The classifier score was also integrated into the arrangement
pipeline as a learned ranking component.

#### December Ranking Experiments

The reproduced development experiments included:

- 270 sensitivity configurations.
- 60 arrangement outputs across ten development compositions.
- Six experimental conditions.

All 270 sensitivity runs and all 60 arrangement outputs passed
their reported technical and raw MIDI audits.

| Condition | Target reference distance | Texture change | Mean bass jump |
|---|---:|---:|---:|
| Instrument only | 0.9432 | 6.3767 | 3.3100 |
| Fixed | 1.3642 | 0.6233 | 3.5133 |
| Adaptive | 1.4309 | 1.3133 | 3.2333 |
| No continuity | 1.4080 | 3.4633 | 3.7800 |
| Learned | 1.4380 | 1.0717 | 3.3533 |
| Development selected | 1.3596 | 2.9917 | 3.8800 |

The learned ranking component changed three of the ten arrangements
relative to core adaptive ranking.

The affected compositions were:

- rock_001
- rock_006
- rock_009

All three changes occurred in the Rock-to-Jazz direction and
produced lower total accompaniment note density.

The learned variant reduced mean texture change by approximately
18.4 percent but slightly increased target reference distance and
mean bass jump.

The continuity component reduced mean texture change and bass jumps
relative to the no-continuity condition.

These results demonstrate that the learned component influences
arrangement selection. They do not establish that learned ranking
is superior to core adaptive ranking.

The classifier used to guide generation must not be treated as an
independent evaluator of the same generated arrangements.

## Objective 2: Musical Preservation and Evaluation

### PI1: Musical Preservation

Implementation:

- `preservation_evaluation.py`
- `chord_evaluation.py`
- `annotation_adapter.py`
- `evaluate_development_preservation.py`

The preservation evaluation checks:

- Melody note count.
- Melody pitches.
- Melody onset times.
- Melody note durations.
- Tempo events.
- Bar count.
- Phrase boundaries and markers.
- Harmonic compatibility with supplied chord annotations.

The annotation adapter supports the prepared dataset's melody,
tempo, chord and phrase information.

#### Annotation Review Status

According to the dataset preparation workstream, two excerpts
have been manually reviewed:

- jazz_001
- rock_001

The remaining excerpts use automatically generated annotations.

The limited manual review must be disclosed in the final report.
Harmonic compatibility results measure agreement with the supplied
annotations rather than independently verified musical harmony.

#### Independent Development Evaluation

The November and December arrangement outputs were evaluated
using the preservation implementation.

| Measure | November | December |
|---|---:|---:|
| Arrangement outputs evaluated | 60 | 60 |
| Melody preservation | 60/60 | 60/60 |
| Tempo preservation | 60/60 | 60/60 |
| Bar count preservation | 60/60 | 60/60 |
| Phrase marker preservation | 60/60 | 60/60 |
| Overall structural preservation | 60/60 | 60/60 |

The December evaluation independently checked the source and
output MIDI file hashes against the supplied metadata.

The evaluator does not independently verify annotation hashes
or the musical correctness of the supplied annotations.

These results apply to the evaluated November and December
development outputs. They do not establish preservation results
for the newly released B1 baseline outputs or final test cases.

#### December Harmonic Compatibility

Harmonic compatibility measures the proportion of non-melody,
non-drum notes whose pitch classes belong to the supplied chord
for the bar containing the note onset.

| Condition | Mean harmonic compatibility |
|---|---:|
| Original source | 0.8193 |
| Instrument only | 0.8193 |
| Fixed | 1.0000 |
| Adaptive | 1.0000 |
| No continuity | 1.0000 |
| Learned | 1.0000 |
| Development selected | 1.0000 |

The instrument-only baseline retained the original accompaniment
note content. The generated accompaniment conditions achieved
complete onset-based chord membership against the supplied
annotations.

| Direction | Source | Generated accompaniment |
|---|---:|---:|
| Jazz to Rock | 0.7734 | 1.0000 |
| Rock to Jazz | 0.8651 | 1.0000 |

Harmonic compatibility is an annotation-based structural measure.
It does not evaluate sustained-note overlap across chord changes
or establish perceptual harmonic quality.

Musically valid non-chord tones may occur in original compositions.
Consequently, lower source compatibility does not imply that the
original music is harmonically incorrect.

Phrase marker preservation verifies structural boundaries and
labels rather than perceived musical phrasing.

### PI2: Listening Evaluation

Implementation: `listening_evaluation.py`

The listening framework supports blinded, balanced and reproducible
presentation of transformed arrangements.

The proposed primary comparison methods are:

| Method | Description |
|---|---|
| B0 | Instrument-only substitution |
| B1 | Fixed target-style accompaniment |
| M | Core adaptive accompaniment |

An extended experimental configuration also supports:

- No-continuity variant.
- Learned ranking variant.
- Development-selected variant.

The framework generates:

- Participant-specific listening trials.
- Anonymous trial identifiers.
- Private method mapping.
- Rating response templates.
- Presentation balance summaries.
- Questionnaire and study metadata.

Participants evaluate each arrangement using three five-point
rating scales:

1. Target-style fit.
2. Source recognizability.
3. Musical coherence.

The original source audio can be included as a reference.

The default three-method protocol and extended six-method protocol
have both been tested using simulated study data.

Method-identifying audio filenames and private method mappings
must not be exposed to participants.

The final listening configuration requires agreement from the team.

### PI3: Listening Study Data Collection

Actual participant ratings have not yet been collected.

The listening framework is ready to accept ratings once the final
arrangements, rendered audio and study protocol are available.

Simulated ratings are used only for software validation and must
not be reported as actual listening study results.

### PI4: Statistical Analysis

Implementation: `listening_analysis.py`

The listening analysis module supports:

- Response validation.
- Missing-rating handling.
- Participant coverage summaries.
- Method-level means and medians.
- Paired method comparisons.
- Participant- and composition-clustered bootstrap intervals.
- CSV and JSON result export.

The paired comparisons evaluate differences between methods for
the same participant and composition.

Bootstrap confidence intervals are exploratory estimates.
The implementation does not provide formal significance tests
or multiple-comparison corrections.

The analysis pipeline has been tested with simulated three-method
and six-method listening data.

### PI5: Comparative Evaluation and Generalization

Implementation:

- `batch_evaluation.py`
- `evaluation_report.py`

The batch evaluation module combines available style scores and
preservation results for B0, B1 and M.

It supports:

- Per-composition evaluation tables.
- Method-level summaries.
- Paired style score comparisons.
- Missing evaluation handling.
- CSV and Markdown reports.

The evaluation report module supports reporting of preservation
and listening study results.

The final evaluation will distinguish between:

- Classifier-based target-genre confidence.
- Structural and harmonic preservation.
- Independent human-rated target-style fit.
- Source recognizability and musical coherence.

Classifier confidence and descriptor distances are supplementary
quantitative measures rather than independent evidence of
perceptual improvement.

The blinded listening study is the proposed primary independent
perceptual style assessment.

The proposed held-out quantitative evaluation will report results
for the 15 unexposed test excerpts separately from the complete
20-excerpt test partition.

The five previously exposed excerpts must not be presented as
independent held-out evidence.

Final generalization results remain pending the approved held-out
dataset, frozen models, final arrangements and actual ratings.

## Implementation Structure

| File | Responsibility |
|---|---|
| style_features.py | Accompaniment feature extraction |
| style_classifier.py | Classifier training and evaluation |
| style_analysis.py | Error analysis, importance and ablation |
| style_ranking.py | Candidate style scoring and ranking |
| annotation_adapter.py | Dataset annotation compatibility |
| preservation_evaluation.py | Musical preservation checks |
| chord_evaluation.py | Harmonic compatibility evaluation |
| evaluate_development_preservation.py | Development MIDI evaluation |
| listening_evaluation.py | Listening study preparation |
| listening_analysis.py | Listening study statistical analysis |
| batch_evaluation.py | Comparative batch evaluation |
| evaluation_report.py | Evaluation reporting |
| test_annotation_compatibility.py | Annotation validation |
| test_chord_compatibility.py | Chord validation |
| test_feature_controls.py | Experimental feature sensitivity analysis |
| test_style_evaluation.py | Main synthetic regression tests |

## Dependencies

The implementation uses Python and the following libraries:

- pretty_midi
- mido
- NumPy
- pandas
- scikit-learn
- joblib
- matplotlib
- tabulate

The integrated arrangement and audio rendering pipelines may
require additional dependencies documented by their respective
workstreams.

## Running the Implementation

Run commands from the repository root.

### Synthetic Regression Tests

```powershell
python workstreams/vinay/test_style_evaluation.py
```

The standalone test runner currently passes all 33 synthetic tests.

### Annotation Compatibility

```powershell
python workstreams/vinay/test_annotation_compatibility.py
```

### Chord Compatibility

```powershell
python workstreams/vinay/test_chord_compatibility.py
```

### December Development Preservation Evaluation

The following command assumes the December arrangement worktree
and reproduced development results are available in the sibling
directory shown below.

```powershell
python workstreams/vinay/evaluate_development_preservation.py --taimoor-root ../csc575-taimoor-dec01 --handoff ../csc575-taimoor-dec01/results/local/dec01_current_training --comparison ../csc575-taimoor-dec01/results/local/dec01_current_team_v2 --output workstreams/vinay/results/development_dec01
```

Generated reports:

- development_preservation_results.csv
- development_preservation_summary.csv
- development_harmony_summary.csv
- development_harmony_by_direction.csv

### Candidate Ranking

```powershell
python workstreams/vinay/style_ranking.py MODEL_PATH CANDIDATES_JSON jazz --output workstreams/vinay/results/candidate_ranking.json
```

The model must have been trained using the same feature extraction
implementation used during candidate scoring.

### Listening Study Preparation

```powershell
python workstreams/vinay/listening_evaluation.py MANIFEST_CSV --participants 12 --seed 42 --output workstreams/vinay/results/listening_study
```

The manifest must contain:

- composition_id
- target_genre
- method
- audio_path

An optional source_audio_path column provides the original
reference audio.

The default protocol uses B0, B1 and M.

The extended experimental protocol can be enabled using
the --extended argument.

The participant count of 12 is a configurable example and does
not represent actual participant recruitment.

### Listening Study Analysis

```powershell
python workstreams/vinay/listening_analysis.py RESPONSES_CSV PRIVATE_TRIAL_KEY_CSV --bootstrap 2000 --seed 42 --output workstreams/vinay/results/listening_analysis
```

### Batch Evaluation

```powershell
python workstreams/vinay/batch_evaluation.py MANIFEST_CSV --output workstreams/vinay/results/batch_evaluation
```

The batch manifest identifies the composition, target genre,
method and available evaluation JSON files.

## Validation Summary

| Validation | Result |
|---|---|
| Main synthetic regression suite | 33/33 passed |
| Corrected onset histogram tempo tests | 6/6 passed |
| Annotation compatibility | Tested |
| Chord compatibility | Tested |
| November development preservation | 60/60 passed |
| December development preservation | 60/60 passed |
| December development classifier macro-F1 | 0.899 |
| December sensitivity experiments | 270/270 passed |
| December arrangement technical audits | 60/60 passed |
| Three-method listening framework | Tested with simulated data |
| Six-method listening framework | Tested with simulated data |
| Updated jazz_020 repository files | Verified |
| Updated jazz_020 metadata consistency | Verified |
| Frozen dataset manifest checksum | Mismatch |
| New B1 baseline implementation | Released by dataset workstream |
| New B1 independent preservation evaluation | Pending |
| Final classifier training | Pending |
| Final held-out classifier evaluation | Pending |
| Actual listening study | Pending |
| Final comparative evaluation | Pending |

The classifier and arrangement development experiments were
reproduced from the integrated arrangement workstream.
They are not independent final evaluation results.

## Assumptions and Limitations

- The project focuses on prepared instrumental Jazz and Rock
  excerpts with steady tempo and 4/4 metre.
- The melody track index must be supplied correctly.
- Bass identification depends on General MIDI instrument programs.
- Average note duration in seconds remains tempo-dependent.
- Offbeat activity is a simplified rhythmic measure.
- Absolute pitch-class distributions may introduce musical key
  confounding.
- Full-excerpt classification and phrase-level ranking may have
  different feature distributions.
- The development sample is small and does not establish
  held-out generalization.
- Corrected feature extraction requires compatible retraining.
- Structural preservation does not establish perceptual quality.
- Harmonic compatibility depends on annotation correctness.
- Only two excerpts have been reported as manually reviewed.
  The remaining annotations are automatically generated.
- Five original test excerpts were previously exposed during
  development and cannot be treated as independent held-out cases.
- The proposed 15-excerpt primary test subset provides a smaller
  evaluation sample than the complete original test partition.
- The updated dataset manifest checksum does not currently match
  the frozen manifest record.
- Classifier probabilities used during generation are not
  independent measures of generated style quality.
- Actual listener ratings are required for perceptual conclusions.

## Integration and Remaining Dependencies

### Dataset and Baselines

The latest dataset preparation revision includes:

- Replacement of the problematic jazz_020 validation excerpt.
- Updated source metadata and corresponding annotations.
- Updated B0 output for jazz_020.
- A separate B1 implementation in `b1_baseline.py`.
- B1 outputs and configuration files in the `b1` directory.

The dataset preparation workstream has reported manual review of
jazz_001 and rock_001. The remaining annotations are automatic.

The final evaluation still requires:

- Regeneration and verification of the frozen manifest checksum.
- Team agreement on the proposed 15-excerpt primary held-out
  evaluation and supplementary 20-excerpt evaluation.
- Confirmation of composition-level separation and previous
  test exposure.
- Agreement on the canonical B1 implementation for final
  comparison.
- Independent evaluation of the final baseline outputs.

The newly released B1 implementation and outputs have not yet
been independently evaluated by this workstream.

### Arrangement Pipeline

The final arrangement evaluation requires:

- Agreement on adopting the corrected feature extractor.
- Compatible classifier retraining if the correction is adopted.
- Consistent feature extraction during training and candidate
  ranking.
- Frozen arrangement configurations.
- Final B0, B1 and M outputs for the approved evaluation cases.

Core adaptive M is the proposed primary transformation method.
Learned ranking and other configurations remain experimental
variants unless the team agrees otherwise.

Final model and arrangement configuration selection must be
completed without using the primary held-out test subset.

### Audio Rendering and Listening Study

The listening study requires:

- Consistently rendered source and transformed audio.
- Agreement on the final evaluated methods and compositions.
- Blinded participant-facing audio identifiers.
- Participant recruitment and completed ratings.

The proposed primary listening comparison uses B0, B1 and core
adaptive M.

Actual listener ratings will provide independent perceptual
evidence alongside the structural and classifier-based measures.

## Current Status

The main style modelling, ranking, preservation evaluation,
listening study preparation and statistical analysis modules
are implemented.

Development experiments have been reproduced and independently
checked for structural preservation and harmonic compatibility.

The onset histogram correction is implemented locally and has
passed all 33 regression tests and all six controlled
tempo-invariance tests.

The latest dataset preparation revision has been inspected.
The corrected jazz_020 excerpt and updated metadata are present,
and the separate B1 implementation has been released.

The frozen dataset manifest checksum remains inconsistent with
the updated excerpt manifest.

Final classifier training, held-out evaluation, transformation
comparison and perceptual evaluation remain dependent on the
approved frozen dataset, compatible feature extraction, integrated
arrangements and actual listener ratings.

No claim of final genre transformation superiority is made
from the current development results.