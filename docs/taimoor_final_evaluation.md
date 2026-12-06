# Taimoor: frozen final evaluation and remaining handoffs

## Evaluation-scope update

The participant listening component was omitted because of the project time
limit. The [objective rubric assessment](../results/taimoor_objective_scores/ASSESSMENT.md)
adds separate criterion-based scores and a fresh 120-output raw-MIDI audit.
Its target-descriptor bins are descriptive and its harmony score is agreement
with the supplied map; neither is a substitute for perceptual ratings. Final
reporting must retain that scope limitation. The original frozen results below
are unchanged; references below to listener recruitment describe the earlier plan.

Checkpoint: 3 December 2026. The approved project objectives are retained. The
final symbolic/technical evaluation is complete under the protocol adopted by
Taimoor in the project conversation. Perceptual conclusions await actual ratings.

## Latest team inputs checked

| Member | Branch revision | Confirmed change |
| --- | --- | --- |
| Smit | `9a1eec1e8e201f868f1ecb43a43f1107353ad865` | Corrected Comin Home Baby source/crop for `jazz_020`; refrozen excerpt manifest and 120 matching MIDI/annotation hashes; separate B1 generator, 40 development exports and final-baseline runner. |
| Vinay | `0bf80a0e43871e597078fe3c742d23d9a2284a30` | Corrected onset histogram, preservation/evaluation modules and three/six-method listening framework. His unchanged model constructors, corrected features and ranking API are used here. |
| Abdullah | `a80b8689bbff5bb991642e39487d5513758983d0` | Complete automatic core-M demonstration, supplied annotations, playback/downloads, logs/replay and phrase-aligned piano rolls. His renderer and workflow are reused unchanged. |

The earlier checksum and duplicate-excerpt blockers are resolved. The latest B0
and B1 directories contain 40 development exports each, but their current logs
contain only the most recently regenerated case. This study therefore generates
complete new baseline logs/results using the pinned released generators. All ten
validation B1 exports match the released baseline note events.

## Adopted evaluation protocol

- Keep the original **30 train / 10 validation / 20 test** composition split.
- Report **15 unexposed original-test compositions** as primary: seven Jazz-to-Rock
  and eight Rock-to-Jazz cases. Report all original 20 as a supplementary,
  overlapping analysis. These are not 35 independent compositions.
- Exclude `jazz_022`, `jazz_023`, `jazz_026`, `rock_021` and `rock_023` from the
  primary subset because of earlier pilot exposure. They remain in the
  supplementary summary with exposure explicitly identified.
- Use B0, B1 and core heuristic M as the primary methods. No continuity, learned
  M at matched continuity, and the validation-selected learned configuration are
  experimental conditions.
- Use the corrected feature extractor consistently during new classifier fitting,
  reference construction and learned ranking. Earlier models are not reused.
- Use supplied automatically estimated chord/phrase annotations. Harmony measures
  establish agreement with that supplied map, not independently verified musical
  correctness. The study does not establish artist-independent generalization.

## Selection and freeze

Logistic regression and random forest were each fitted on the 30 training source
excerpts. Both achieved validation macro-F1 **0.670** on the ten validation source
excerpts; the prespecified tie-break selected logistic regression. Scaling is
inside its training pipeline. Target-reference centers/scales use training only.

The nine continuity values `[0, .1, .25, .5, .8, 1, 2, 4, 8]` crossed with learned
weights `[0, .25, 1]` produce 27 settings / **270 validation conditions**, all
passing technical and raw-event checks. Selection uses the documented structural
proxy and does not use test outcomes. Style weight stays 1.

| Condition | Frozen continuity | Learned weight |
| --- | ---: | ---: |
| Core M | **0.1** | **0** |
| No-continuity ablation | 0 | 0 |
| Matched learned M | 0.1 | 1 |
| Validation-selected learned configuration | 0 | 1 |

The freeze records model, feature code, baseline code, input and protocol hashes
before the final generation stage. The final command rejects artifact drift and
refuses to overwrite an existing test run. Its own locally fitted model is loaded
only after verification. The frozen configuration is the research configuration;
Abdullah's previous UI default of continuity 0.8 is a different demonstration
setting and should not be labelled as this final configuration.

## Final results

All **120/120 outputs** across 20 compositions and six conditions pass the raw-MIDI
and symbolic checks. The primary subset contains **90/90 passing conditions**.
Vinay's unchanged preservation implementation independently checks the exported
files: **120/120** preserve melody, tempo, bar count and phrase boundaries. Actual
output markers and raw MIDI endpoints are passed to that evaluator.

| Primary subset, n=15 | Technical passes | Mean target-reference descriptor distance | Mean phrase texture change, notes/bar |
| --- | ---: | ---: | ---: |
| B0 | 15/15 | 0.881 | 9.421 |
| B1 | 15/15 | 1.333 | 0.327 |
| Core M | 15/15 | 1.372 | 1.957 |
| No continuity | 15/15 | 1.372 | 1.957 |
| Matched learned M | 15/15 | 1.338 | 2.281 |
| Selected learned configuration | 15/15 | 1.338 | 2.281 |

Core M changes note events relative to B1 on **8/15** primary compositions. Learned
ranking changes **4/15** versus core M. Removing continuity at the selected weak
weight changes **0/15** primary arrangements. That null ablation is retained;
parameters were not retuned after viewing the final outcomes. The two learned
conditions also coincide on this sample despite different continuity weights.

The selected classifier's source-folder-label macro-F1 is **0.667** on the primary
15 and **0.649** on the supplementary 20. These modest classification diagnostics
are not an independent assessment of perceived transformation quality.

B0 has lower descriptor distance than the generated variants. Learned ranking
slightly reduces that distance relative to core M, but its classifier also guides
generation. Neither observation establishes perceptual superiority. Texture and
bass-jump metrics describe changes; smaller values are not automatically better
music. Paired composition bootstrap intervals are descriptive and are not
multiple-comparison-corrected significance tests.

Recorded transformation times are single-run observations through method-specific
integration paths, including extra baseline verification/serialization. Learned
conditions also share a score cache. They are not a controlled standalone speed
benchmark. Rendering times are recorded separately.

## Audio, listening and demonstration handoffs

The rendering job covers **80 source/B0/B1/core-M clips** for all 20 test excerpts,
using Abdullah's unchanged renderer, one TimGM6mb SoundFont, 44.1-kHz stereo PCM16,
the same release tail, -23 LUFS target and peak ceiling. Its verification record
is saved after all clips finish. The other experimental outputs are supplied as
MIDI for additional rendering if required.

A **proposed** blinded listening subset was selected by case-ID hash before final
outcomes: three primary compositions per transfer direction. Vinay's unchanged
framework supplies the three-method balanced schedule, questionnaire and blank
responses. Twelve participant slots are planned, with eighteen ratings per slot;
these are not recruited participants or completed responses. Each participant
page supports playback and downloading their own response CSV. Only its public
folder should be shared with listeners; the method key stays private.

Abdullah's unchanged workflow was also run on `jazz_028` and `rock_025` with frozen
core settings (style 1, continuity 0.1). Both passed, and their generated MIDI hashes
match the final-study M outputs exactly. Logs, replay bundles and piano rolls are
included in the handoff. Presentation-machine verification remains with Abdullah.

## Status against Taimoor's indicators

| Indicator | Status |
| --- | --- |
| O1 PI1 basic: representation/interfaces | Implemented, documented and used with the final corpus |
| O1 PI2 basic: constrained adaptation | Implemented; final preservation and bounds checks pass |
| O1 PI3 expected: retrieval and development-only tuning | Completed with corrected features and validation-only selection |
| O1 PI4 expected: phrase selection/continuity/repeats | Implemented and exercised in both final transfer directions |
| O1 PI5 advanced: learned comparison | Completed as a frozen held-out experimental comparison, with limitations |
| O2 PI1 basic: matched research question/controls | Implemented; actual released B0/B1 generators used |
| O2 PI2 basic: reproducible runner/logging | Implemented with frozen artifacts, full denominators and output hashes |
| O2 PI3 expected: held-out comparisons | Completed: 15-case primary and 20-case supplementary summaries |
| O2 PI4 expected: ablations and musical interpretation | Technical/per-composition analysis complete; actual listener interpretation pending |
| O2 PI5 advanced: sensitivity/final trade-offs | Completed: 270 validation conditions and frozen final comparisons |

## What still needs teammates

- **Vinay/team/listeners:** agree the proposed listening subset and recruitment,
  collect real responses, then run the existing paired analysis. No participant
  ratings have been generated or inferred by this work.
- **Abdullah:** use the supplied frozen core configuration for a matching demo,
  verify it on the presentation machine and finish presentation instructions.
- **Smit:** no further code/data handoff blocks this completed run. Retain the
  pinned baseline release and actual provenance/annotation limitations in the
  final report. His own advanced baseline-variant deliverable is separate.
- **Taimoor:** integrate actual listening findings and these results into the final
  academic report, with contribution attribution and the observed null/mixed results.

See the [final evidence and reproduction instructions](../results/taimoor_final_20261203/README.md).
