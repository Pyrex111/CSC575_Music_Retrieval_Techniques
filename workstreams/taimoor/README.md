# Taimoor: constrained arrangement prototype

## Frozen final study

The [final evaluation](../../docs/taimoor_final_evaluation.md) integrates the
refrozen Smit corpus/baseline generators and corrected Vinay features. Training
and validation precede a hash-bound freeze; final output generation cannot tune.
All 120 final conditions pass preservation checks. See the
[evidence and reproduction commands](../../results/taimoor_final_20261203/README.md).
The proposed listening materials contain blank responses; actual ratings remain
outstanding.

## Current team integration (1 December 2026)

The [current checkpoint](../../docs/taimoor_december_integration.md) connects
Smit's actual B0 and template JSON to the shared chord mapper, uses his updated
training annotations, and supplies a six-condition internal listening kit using
Abdullah's current renderer. The refreshed grid passes 270/270 conditions, matched
outputs pass 60/60 raw audits, 70/70 audio clips are validated, and 87 tests pass.
See the [evidence and reproduction commands](../../results/taimoor_team_integration_20261201/README.md).
The final corpus freeze and actual listener responses remain incomplete.

## Learned extension and sensitivity workflow (21 November 2026)

The optional learned scorer now integrates Vinay's pinned feature extraction,
classifier constructors and probability scoring with the existing constrained
DP. The [advanced handoff](../../docs/taimoor_advanced_handoff.md) and
[development evidence](../../results/taimoor_advanced/README.md) describe the
20-fitting/10-development-check model, 27-setting sensitivity grid, 60 matched
comparisons, split proposal, review checklist and rendering manifest. This is
development evidence, with final test and listening evaluation still pending.

Install `advanced_requirements.txt` for this optional workflow. Keep unchanged
teammate checkouts at the revisions named in the evidence README. Starting with
an existing handoff run from `team_handoff prepare`, use fresh output directories:

```bash
python -m workstreams.taimoor.advanced_study fit-development --handoff results/local/team_handoff --output results/local/advanced --vinay-root ../csc575-vinay-inputs
python -m workstreams.taimoor.advanced_study sensitivity --handoff results/local/team_handoff --output results/local/advanced --vinay-root ../csc575-vinay-inputs
python -m workstreams.taimoor.advanced_study compare-development --handoff results/local/team_handoff --output results/local/advanced --vinay-root ../csc575-vinay-inputs
python -m workstreams.taimoor.split_proposal propose --handoff results/local/team_handoff --output results/local/proposed_splits --source-root ../csc575-smit-inputs
python -m workstreams.taimoor.split_proposal readiness --output results/local/proposed_splits
```

Every original validation/test record is excluded from these development model
and arrangement commands. Code, inputs, model, feature order and protocol are
hashed; changing a frozen artifact requires a fresh run. Zero learned weight
preserves the default MIDI output. Negative/nonfinite external costs are
rejected, and B0/B1 cannot receive a learned scorer. The independent raw audit
can check explicitly named additional comparison conditions.

## Prepared team-corpus integration (20 November 2026)

The new [handoff checkpoint](../../results/taimoor_handoff/README.md) consumes
Smit's pinned 60-excerpt corpus and annotations without replacing their melody,
chord, or phrase decisions. It normalizes terminal length metadata in copies
and verifies that every other absolute MIDI event stays identical. The raw
audit supports unnamed/non-first melody instruments.

All 60 excerpts load; training-only B0/B1/M and continuity-ablation outputs pass
120/120 technical checks and raw audits. The suite passes 54 tests. No
validation/test arrangements or trained models were produced in this checkpoint.
The [team inventory](../../docs/team_progress_inventory.md) identifies a
cross-split composition variant, earlier-pilot exposure, and missing reviews
that must be resolved before final evaluation. Follow the checkpoint's commands
to reproduce the input audit and optional training-only integration check.

## Source-derived evaluation checkpoint (12 November 2026)

The workstream now also has a 12-composition pilot using Smit's pinned MIDI
collection: four development inputs and eight compositions held out from
parameter selection, with both source folders represented. See the
[evaluation summary](../../results/taimoor_evaluation/EVALUATION_SUMMARY.md)
and [updated indicator status](../../docs/taimoor_progress.md).

The checkpoint uses provisional chord estimates and a four-bar grid; these are
not independently reviewed musical annotations. It does not claim human-rated
genre improvement or completion of the original 60-composition final study.
Earlier synthetic-only limitations below describe the initial prototype.

From the repository root, create a fresh run directory and execute:

```bash
python -m workstreams.taimoor.checkpoint prepare --output results/local/new_checkpoint
python -m workstreams.taimoor.checkpoint tune --output results/local/new_checkpoint
python -m workstreams.taimoor.checkpoint evaluate --output results/local/new_checkpoint
python -m pytest tests/test_taimoor_arranger.py tests/test_taimoor_checkpoint.py -q
```

Preparation fetches exact pinned source blobs from Smit's branch. Tuning fetches
Vinay's pinned, unchanged feature extractor and uses development inputs only.
The selection file freezes input and code hashes before evaluation. Existing
selection/evaluation records are never silently overwritten. Failed planned
cases remain in the denominator and failure log.

The current code passes 42 tests. A fresh run with the corrected code passes
48/48 exported conditions in both technical checks. The original evaluation
retains its false timing flags, and `evaluation_rechecked.json` measures those
same saved MIDI files after the timing correction without changing their hashes.
`code_at_first_run/` preserves the code that generated the original exports.
The corrected repeat is explicitly diagnostic rather than a newly untouched test
set; it selects the same style/continuity weights (1/4) using development data.

The recorded comparison can be summarized or rechecked without generating new
arrangements:

```bash
python -m scripts.recheck_taimoor_checkpoint --output results/taimoor_evaluation
python -m scripts.summarize_taimoor_checkpoint --output results/taimoor_evaluation
```

For new matched audio, install FluidSynth/FFmpeg and a General MIDI SoundFont,
then run:

```bash
python -m scripts.render_taimoor_listening --output results/taimoor_evaluation --soundfont /path/to/TimGM6mb.sf2
```

This fetches Abdullah's pinned renderer, records validation of source and four
conditions per held-out composition, and creates anonymous A/B/C/D MP3 listening
copies plus a blank ratings CSV. MP3/WAV files remain local. No listener responses
are manufactured. Smit, Vinay and Abdullah retain ownership of their components.

---

## Initial standalone prototype

This independently runnable workstream implements the arrangement and experiment-runner parts of Taimoor's design objectives. It is a progress-stage prototype, using hand-authored templates and original synthetic MIDI fixtures. It does not require Smit's dataset, Vinay's classifier, or Abdullah's renderer.

## Run it

From the repository root, with Python 3.10 or later:

```bash
python -m venv .venv
```

Activate the environment with `.venv\Scripts\activate` on Windows or `source .venv/bin/activate` on Linux/macOS. Then run:

```bash
python -m pip install -r workstreams/taimoor/requirements.txt
python -m pytest tests/test_taimoor_arranger.py -q
python -m workstreams.taimoor.run --output results/local/taimoor --plots
```

The demonstration creates four source MIDI fixtures and their reviewed-by-construction chord/phrase annotations, then runs four comparison conditions per input. Two excerpts last 32 seconds and two last 48 seconds. Generated files include source/transformed MIDI, one comparison figure per input, `results.json`, and `summary.md`. `results/taimoor_progress` contains the recorded development-environment run for the progress report; use a different output directory for new runs.

Open the MIDI in a MIDI-capable player or DAW to audition it. This component does not produce WAV, install a SoundFont, or implement the team's listening interface. Those remain integration tasks with Abdullah. No new text-to-audio model is included.

## What is implemented

1. **Input contract:** constant-tempo 4/4 MIDI plus an explicit melody-track index, reviewed chord per bar, excerpt length, and supplied phrase boundaries.
2. **Chord adaptation:** bass template indices map to supplied chord tones. Chord voicings stay within defined registers. The chord progression is not inferred or changed.
3. **Context-aware candidates:** three team-authored patterns per target preset, arranged into five phrase plans: sparse, regular, busy, build, release.
4. **Selection:** exact dynamic programming over phrase candidates, with continuity cost and a repeated-label constraint. Repeated A phrases reuse the same pattern plan relative to their phrase boundary, adapted to each occurrence's chord map.
5. **Protection:** melody notes and associated expressive MIDI controls are copied from the selected source instrument. Exported MIDI is reopened to check pitch, timing, tempo, duration, phrase markers, bounds, and accompaniment chord membership.
6. **Evidence:** per-input/per-method output hashes, configuration, selection traces, Python/package versions, source-code hashes, and transformation times.

The initial pitch ranges are bass MIDI 36–60 and chords MIDI 48–84. MIDI programs are zero-based. Only the accompaniment instruments are changed; the melody instrument is retained.

## Selection method

Each phrase has five candidate plans built from the same target-style pattern library. Local cost penalizes disagreement with a transparent accompaniment-density profile based on melody activity, plus a preset-specific offbeat profile. Sparse melody sections favour more active accompaniment, while dense sections favour less activity. These profiles and weights are engineering defaults, not fitted parameters or learned genre descriptions.

The sequence objective is:

```text
style_weight * sum(local_cost for each phrase)
  + continuity_weight * sum(transition_cost between adjacent phrases)
```

Transition cost combines the bass pitch jump across the phrase boundary and the change in accompaniment event density. The search state retains the previous candidate and live assignments for repeated phrase labels. A repeated label must select the same plan. Once that label's final occurrence is processed, its assignment can be discarded. A configurable state limit raises an explicit error instead of silently changing to an approximate search.

A unit test independently enumerates all valid candidate combinations for an A/B/A/C example and verifies that the dynamic-programming solution attains the minimum defined cost. Another test verifies that a sufficiently large continuity weight changes the chosen sequence and reduces the transition term. This establishes correctness for the defined objective, not musical superiority.

## Comparison conditions

| Runner method | Meaning | Relationship to the project plan |
| --- | --- | --- |
| `instrument_only` | Retain source accompaniment events and change pitched accompaniment programs. | Minimal B0 reference comparator. |
| `fixed` | Use the regular target-style template throughout. | Minimal B1 comparator using this workstream's candidate library. |
| `adaptive` | Select phrase plans with context and continuity, preserving repeated-label assignments. | First prototype of M. |
| `no_continuity` | Run the same selection with continuity weight zero. | Taimoor's continuity ablation. |

The comparators make this demonstration self-contained. They are not evidence that Smit has implemented his assigned baseline/data work. `fixed` also represents removal of adaptive choice. B1 and M share palettes, chord maps, melody, duration, and pattern library. All methods preserve the selected melody; preservation alone cannot distinguish genre quality.

## Use a team-provided MIDI excerpt

Create an annotation JSON alongside a cropped constant-tempo 4/4 MIDI file. A complete example is generated in `results/local/taimoor/fixtures/development_rock.json`. Important fields are:

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1`. |
| `case_id` | Stable filename-safe identifier: starts with a letter/digit, followed by letters, digits, underscores, dots, or hyphens. Directory separators are rejected. |
| `source_style` | `rock` or `jazz`; the runner selects the opposite target. |
| `split` | Provenance label, e.g. `development` or `test`; merely setting this field does not establish a valid experimental split. |
| `midi_path` | File path relative to the annotation JSON. |
| `melody_track` | Zero-based index in `pretty_midi.PrettyMIDI(...).instruments`, not a raw MIDI track number or MIDI channel. |
| `tempo_bpm` | Must match the MIDI's constant tempo. |
| `time_signature` | `[4, 4]`. |
| `bars` | Total complete bars. MIDI end-of-track time must match. |
| `chords` | One object per bar: `root_pc` 0–11, distinct `intervals` including 0, e.g. C major `{ "root_pc": 0, "intervals": [0, 4, 7] }`. |
| `phrases` | Contiguous objects with `label`, `start_bar` (zero-based), and `bars`. A repeated label must have the same length. |

Supported chord intervals are supplied pitch classes, not a chord-symbol parser. Major/minor triads and seventh-chord interval sets are tested. Chord changes within a bar, automatic melody detection, tempo changes, and unprepared full-song cropping are not supported by this version. Melody notes must remain inside the excerpt. The 30–60-second target describes the demonstration/evaluation scope; the loader also accepts shorter fixtures for debugging.

```bash
python -m workstreams.taimoor.run --annotation path/to/reviewed_excerpt.json --output results/local/reviewed_excerpt --plots
```

To explore a different documented configuration without altering the recorded results:

```bash
python -m workstreams.taimoor.run --output results/local/continuity_check --continuity-weight 2.0
```

No configuration has been selected on real-song validation data yet. The command is an engineering exploration, not a completed advanced sensitivity study.

## Integration boundaries

| Teammate | Provisional handoff |
| --- | --- |
| Smit | Reviewed MIDI/annotation JSON and provenance. His pattern library can replace the small authored templates through the `Pattern` representation after agreeing an adapter. |
| Vinay | Selection traces and exported MIDI for independent descriptors/evaluation. The present local score does not call a classifier; a learned reranker needs a separate, reviewed interface and validation plan. |
| Abdullah | Transformed MIDI plus fixed tempo, length, and phrase markers for consistent SoundFont rendering and playback. |

The Python entry point is `arrange(song, target_style, method, weights)`, returning a `pretty_midi.PrettyMIDI` object and a JSON-serializable trace. `load_song(annotation_path)` prepares `song`; `write_midi(...)` preserves the excerpt endpoint and supplied phrase markers. This is a proposed initial contract, not a claim that the team has agreed it already.

## Evidence limits

- Every recorded input is generated by `fixtures.py`. The source-style names indicate authored presets, not independently annotated real genres.
- The verification fixtures share the generator and template assumptions with development fixtures. They are engineering verification cases, not an independent held-out real-music corpus.
- Four fixtures and 16 method runs establish reproducible execution and invariant checks only. They do not replace the planned 60-composition collection, held-out evaluation, or listening study.
- The arrangement library contains no GMD or Lakh data yet. No classifier, pretrained model, learned reranker, or text-to-audio generation has been trained or run.
- Transition cost is a hand-designed proxy. A lower cost is not evidence that listeners prefer an arrangement. All genre/coherence claims remain untested.
- Recorded repository results were produced in the listed Linux/Python environment with coding assistance. Taimoor subsequently reported a successful local run and preliminary listening, and supplied a plot and summary. A structured external listening comparison remains pending.

The authoritative design specification remains the repository's root README. Detailed status, observed evidence, proposed advanced-objective refinements, and report text are in `docs/taimoor_progress.md`.

The [verification protocol](../../docs/taimoor_verification.md) adds a separate raw-MIDI audit and a concrete blinded listening plan. Run the audit on local outputs with `python -m workstreams.taimoor.independent_audit --results results/local/taimoor`.

## Optional independent audio-model diagnostic

`scripts/assess_taimoor_audio.py` runs a pinned, quantized CLAP model locally on
rendered WAVs; no project audio is sent to a service. The extra dependencies are
in `audio_assessment_requirements.txt`. The downloadable model encoders total
about 161 MB, with additional tokenizer/configuration files. It does not change
arranger parameters or generate human ratings.

The recorded [audio assessment](../../results/taimoor_audio_assessment/AUDIO_ASSESSMENT.md)
contains 32 output-clip machine assessments, eight source clips and four
source-development controls. The forced Jazz/Rock control result is 2/4, so the
model is not used as a reliable final genre judge for these renderings. Two
additional artist-labelled reference clips are documented separately.

A guided listening package can be built with
`scripts/build_taimoor_assessment_kit.py` after preparing the audio diagnostics
and licensed reference excerpts. It supplies a plain-language form and CSV
export. Team responses and external responses remain explicitly distinguished;
unrated and unsure fields are retained rather than filled automatically.
