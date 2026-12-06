# Project lock for the 11 December presentation and 16 December walkthrough

Planning checkpoint: 5 December 2026. This branch consolidates the current team
work and aligns the demonstration with the frozen core-M configuration. It is a
release candidate until the actual presentation-machine check is recorded.

Confirmed format: the 11 December presentation is **13 minutes with four speakers**.
The **live walkthrough is separate, on 16 December**. Slide and speaker-script
creation is deliberately deferred until this project-lock stage is complete.

## Freeze scope

- Core M is the presentation method: style 1, continuity 0.1, no learned scorer.
- B0/B1/M comparison, corrected features, 15-case primary / 20-case supplementary
  results, experimental variants and their limitations are retained as published.
- Use the established bundled Rock-to-Jazz and Jazz-to-Rock examples for the main
  functional demonstration. The final evaluation source/output examples are also
  available under `results/taimoor_final_20261203` for an uploaded-input walkthrough.
- The application accepts MIDI and supplied chord/phrase JSON; it does not infer
  reviewed harmony from arbitrary audio. Show the supported flow accurately.
  The selected melody instrument must isolate the intended tune: any backing
  inside that instrument is preserved too. See
  [the external mixed-track diagnosis](mixed_melody_input_diagnosis.md) for the
  6 December input warning and provisional preparation utility.
- No new genres, models, feature families or post-test parameter tuning before
  either presentation. Only a reproducible presentation-blocking defect warrants
  a new candidate, with affected checks rerun.
- Final paper writing is deferred. Keep the evaluation scope and objective-score
  limitations in the existing records; do not present them as listener judgments.

## Schedule and owners

| Date | Deliverable | Owner |
| --- | --- | --- |
| 5–6 December | Confirm candidate, install it on the presentation machine, run the smoke check and agree on one immutable release | All; Abdullah leads machine/demo checks |
| 7 December | Agree presentation storyline, speaker roles and result claims | Team; Taimoor covers arranger/experiments |
| 8 December | First complete slide deck and demonstration sequence | Assigned speakers |
| 9–10 December | Timed rehearsals, transitions, backup demonstration and final slides | All presenters |
| 11 December | 13-minute presentation by four speakers, using the agreed release's results | All four speakers |
| 12–15 December | Rehearse the deeper walkthrough using the same release; resolve only blocking defects | Demo owners |
| 16 December | Walkthrough demonstration | Team |

Keep the live walkthrough separate from the 13-minute presentation. Presentation
content and speaker timing will be prepared after the project lock.

## One setup path

Use Python 3.11+ (the candidate was checked with Python 3.12). From the extracted
project root, create and activate a virtual environment, then install:

```bash
python -m venv .venv
# Activate .venv using the command for your shell.
python -m pip install -r requirements.txt
```

Install FluidSynth and FFmpeg for the presentation machine's OS, or use already
installed executables. Supply a General MIDI SoundFont. The optional downloadable
presentation folder includes TimGM6mb and its notice under `assets/soundfonts`.

Set these variables when the files are outside the default paths:

| Variable | Value |
| --- | --- |
| `CSC575_SOUNDFONT` | Absolute path to `TimGM6mb.sf2` |
| `CSC575_FLUIDSYNTH` | FluidSynth executable path, or `fluidsynth` when on PATH |
| `CSC575_FFMPEG` | FFmpeg executable path, or `ffmpeg` when on PATH |

Run the actual-machine check and start the interface:

```bash
python -m scripts.project_preflight --smoke
python -m streamlit run workstreams/abdullah/app.py
```

The preflight verifies dependencies, renderer availability, the refrozen manifest,
all 120 source-file hashes, all 120 final MIDI hashes, backend hashes, locked
settings, and both real arrangement/rendering paths. Its JSON records the machine
and observed environment. A successful cloud run does not verify the actual
presentation laptop.

## Main demonstration for the 16 December walkthrough

1. Open the local Streamlit URL and confirm the SoundFont and executable paths.
2. Keep **Generate arrangement**, then select **Bundled examples**.
3. Select **Rock → Jazz · rock_001** and click **Transform and render**.
4. Show source/output playback and the shared-axis piano roll. Point to the
   preserved blue melody and changed orange accompaniment.
5. Download the transformed MIDI and run bundle; show that the log records the
   frozen style/continuity settings and preservation checks.
6. Select **Jazz → Rock · jazz_008** and repeat briefly.

For the deeper 16 December walkthrough, also show the supplied annotation JSON,
the explicit melody selection, the B0/B1/M distinctions, one selection trace, and
replaying a downloaded run. Explain the null continuity ablation and mixed style
diagnostics accurately. Choose how much to show after the allotted time is known.

## Before calling the project locked

- Abdullah/team records a successful actual-machine preflight and tests audible
  playback through the actual speakers/headphones or presentation connection.
- Each presenter has the same candidate/release identifier and the same deck.
- Keep a local backup of the two successful run bundles, piano rolls and audio.
  Use saved outputs if live synthesis or the presentation environment fails.
- Confirm that the application starts after a restart without downloading models
  or relying on a teammate's home-directory paths.
- Agree that remaining paper work does not reopen the frozen experiment or add
  presentation features. Human-listening recruitment is not part of this lock plan.

## Tests

```bash
python -m pytest -q
python workstreams/vinay/test_style_evaluation.py
```

Root pytest collects the integration suite in `tests/`. Vinay's standalone runner
is separate because some of its functions are executable experiments rather than
pytest fixture-based tests. Set `CSC575_TEST_SOUNDFONT` and
`CSC575_TEST_FLUIDSYNTH` to enable real-render checks at custom paths.
