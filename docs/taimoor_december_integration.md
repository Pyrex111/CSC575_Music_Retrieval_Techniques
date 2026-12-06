# Taimoor: current team integration, 1 December 2026

This checkpoint integrates the team's available code and refreshes Taimoor's
development experiments. The approved objectives are unchanged. Final held-out
evaluation and human listening results remain incomplete.

## Team branches checked

| Workstream | Pinned revision | Available contribution and current limitation |
| --- | --- | --- |
| Smit, `Smit/dataset_preparation` | `0e58ad34f42d3ae6996bfc94ace67f53b0d5beb8` | B0 generator and 40 train/validation exports; six fixed-pattern templates with loader/checker; titles/artists populated for 60 manifest rows; changes to several annotations. No separate B1 MIDI generator/export batch is present in this branch. |
| Vinay, `vinay/style-evaluation` | `dcf7a4218243606e79055212830e08f4bfd9ff55` | Same feature/model/evaluation code used by the November development prototype. No new trained artifact or completed listening study appears in the branch. |
| Abdullah, `abdullah/demo-integration` | `fb3ce6f0aa8aae2074a89d639271f345079cb519` | Current renderer plus source/transformed playback and download interface. The UI accepts a prepared transformed MIDI; automatic arrangement/annotation integration is still a later stage. |

Attribution: Smit supplies the unchanged B0 implementation and template
serialization. Taimoor supplies chord adaptation, selection, development fitting,
experiment integration, strict MIDI audits and the six-condition listening-kit
wrapper. Vinay supplies unchanged feature extraction, classifier constructors
and probability scoring. Abdullah supplies the unchanged rendering function.

## Work completed in this checkpoint

- Prepared a new handoff containing **only the original 30 training cases** at
  Smit's latest pinned revision. The MIDI crops match the earlier corpus audit;
  current annotations are copied without changing their chord estimates.
  Thirteen training annotation files changed; twelve contain chord changes and
  one has provenance-only changes. One also changes phrase annotations.
- Re-fitted the development prototype using 20 fitting and 10 internal check
  compositions. Grouped CV and configuration selection remain inside the
  original training pool. The source-label internal check macro-F1 remains
  **0.899**; this is not final test performance or a transfer-quality score.
- Re-ran the 27-setting sensitivity study: **270/270** conditions pass technical
  checks and raw-event audits. Continuity **0.5**, learned weight **1**, style
  weight **1** remain the provisional development choice.
- Integrated Smit's actual B0 generator and B1 template JSON. All six patterns
  are checked against M's bank. B1 uses the regular pattern with Taimoor's
  existing `adapt()` function, so voicing, ranges, dynamics and durations are
  controlled. The fixed baseline produces exactly the earlier fixed-method
  note events on all ten matched inputs.
- Completed **60/60** matched development outputs across six conditions, with
  **60/60** raw-MIDI audit passes and exact source-note preservation for B0.
- Rendered **70/70** validated clips: ten sources and sixty comparison outputs.
  Each matched group has equal WAV frame counts. The unchanged current Abdullah
  renderer uses TimGM6mb, 44.1 kHz stereo PCM16, a -23 LUFS target, a -2 dBTP
  ceiling and 0.5-second tail. The portable MP3 copies are independently measured
  for finite loudness and peak control. No human ratings are supplied.
- Passed **87 automated tests**, including controls for changed note velocities,
  excessive tempo changes, incomplete method sets, mixed rendering settings,
  changed MIDI hashes, failed audits and test-set inputs.

### B0 integration correction

Smit's B0 script identifies additional low-pitched accompaniment tracks as bass
using mean pitch below 50; Taimoor's earlier internal comparator used bass
program/name only. This checkpoint uses Smit's role rule and records each role.

The original B0 export also truncates the encoded tempo by one microsecond per
beat in `rock_004` and `jazz_015`, which passes its two-millisecond note check but
fails our exact tempo audit. The integration wrapper restores that single
microsecond from the source, plus the common endpoint and phrase-marker metadata.
It rejects larger tempo differences or changed source note events. Smit's source
file remains unchanged. The first attempted integration recorded 58/60 raw passes;
the corrected, separately generated batch records 60/60.

### Current development interpretation

With updated annotations, learned selection changes **3/10** arrangements versus
heuristic M, rather than the earlier 4/10. Its mean target-reference descriptor
distance is approximately **1.438**, versus **1.431** for heuristic M and **0.943**
for B0. The development-selected configuration has distance **1.360**. These
internal structural proxies do not establish superiority, genre fit or listener
preference. They must not be presented as perceptual ratings.

## Status against Taimoor's approved objectives

| Indicator | Status after this checkpoint | Remaining evidence |
| --- | --- | --- |
| O1 PI1 basic: representation/interfaces | Implemented and exercised with current team annotations | Final reviewed annotation handoff |
| O1 PI2 basic: constrained chord adaptation | Implemented; source melody and bounds verified | Repeat checks on the corrected final inputs |
| O1 PI3 expected: retrieval/development-only parameters | Implemented; refreshed training-pool sensitivity selection | Freeze the final configuration on the agreed development split |
| O1 PI4 expected: phrase selection, continuity and repeats | Implemented and demonstrated in both directions | Final reviewed phrase annotations and demonstration selection |
| O1 PI5 advanced: learned reranker/model comparison | Implemented; refreshed matched development comparison | Final agreed comparison and independent interpretation |
| O2 PI1 basic: hypothesis and matched controls | Implemented; actual Smit B0 and B1 templates now integrated | Confirm the final experiment protocol |
| O2 PI2 basic: reproducible experiment runner | Implemented with hashes, denominators, failures and separate timing fields | Run the frozen final configuration |
| O2 PI3 expected: held-out comparisons | Earlier exploratory pilot exists; final study still pending | Corrected corpus, agreed split and final held-out run |
| O2 PI4 expected: ablations and musical interpretation | Symbolic comparisons and playable materials complete | Actual observations/listener responses and their analysis |
| O2 PI5 advanced: sensitivity and robustness | Updated 27-setting development study complete | Freeze the configuration and report final trade-offs |

## Inputs still required from teammates

| Owner | Required handoff | Effect on Taimoor's work |
| --- | --- | --- |
| Smit, with team agreement | Correct `jazz_020` source identity, prepared MIDI and annotations. The new source file exists, but the prepared excerpt is unchanged and its manifest source ID/hash still name Ipanema. Recreate its baseline output after replacement. | Required before treating the corpus as 60 distinct compositions or completing final evaluation. |
| Smit, with team agreement | Update the frozen manifest checksum after edits and resolve the five previously exposed test compositions (`rock_021`, `rock_023`, `jazz_022`, `jazz_023`, `jazz_026`). The existing split proposal remains available for review. | Required before claiming a frozen, previously unexposed final test set. |
| Smit / designated reviewers | Record actual melody, chord, phrase, genre and provenance reviews with hashes of the corrected files. Populated song titles and automatic annotation edits do not by themselves complete this review. | Required for final harmony/structure claims to concern reviewed inputs. |
| Vinay / evaluation team | Review the development model/feature assumptions, finalize independent evaluation controls and collect/analyze real listening responses. | Code work can continue now; independent quality conclusions remain pending. |
| Abdullah | Confirm eventual automatic demo integration and selected final examples. | Rendering of these development outputs no longer depends on new renderer code; that integration is complete here. |

There is no remaining B1-code dependency for Taimoor's experiments: this wrapper
already applies Smit's templates using the shared chord mapper. The team still
needs to agree which implementation is the canonical baseline deliverable.

The [evidence bundle](../results/taimoor_team_integration_20261201/README.md)
contains run summaries, audits, model-selection records and MIDI examples in
both directions. The full listening package contains blank forms and a separate
private method key. Its ten cases are internal development inputs, not the final
participant study.
