# Abdullah: complete demonstration workflow

Presentation-release update: the interface now explicitly loads the frozen core-M
weights (style 1, continuity 0.1). See the [current release guide](presentation_release.md).
The 0.8 default and verification below describe this earlier checkpoint.

This checkpoint implements Objective 2 PI3 and PI5 and exercises the complete workflow for PI4 on the team's two committed development examples. Final agreement on reviewed demonstration inputs is still pending. The examples and technical results do not establish genre quality or a completed listening study.

## Shared components and ownership

The demonstration uses Taimoor's unchanged `load_song`, `arrange`, `write_midi`, symbolic metrics and raw-MIDI audit from commit `5931b4245256aad05d8cd2b5a954ac9c459321a7`. Their file hashes are checked against `workstreams/abdullah/backend_provenance.json` before each automatic run. The current team integration was merged into the local demonstration branch so those components and examples are included; teammate source files were not rewritten.

Abdullah's additions are the workflow adapter, application integration, run export/replay, phrase-aligned view, tests and this demonstration guide. The audio continues to use Abdullah's existing `render_midi` implementation. The automatic interface runs heuristic adaptive M with its documented defaults (style weight 1, continuity 0.8, maximum 100,000 states); no learned model is required or trained here. These are reproducible demonstration settings, not a new claim of final parameter selection.

## Setup

Use Python 3.11 or newer, FluidSynth, FFmpeg and a General MIDI `.sf2` bank. Python 3.12 was used for this checkpoint. Install the Python dependencies from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r workstreams/abdullah/demo_requirements.txt
```

On Ubuntu, the existing installation route is:

```bash
sudo apt install fluidsynth ffmpeg timgm6mb-soundfont
export CSC575_SOUNDFONT=/usr/share/sounds/sf2/TimGM6mb.sf2
```

On macOS with Homebrew already installed:

```bash
brew install python@3.12 fluid-synth ffmpeg
```

Create the environment using `python3.12` in that case. Supply your installed SoundFont path, or use `assets/soundfonts/TimGM6mb.sf2` when working from the separately supplied download folder. SoundFonts are installed separately from the Git checkout. Their notices and provenance remain in `results/abdullah_soundfont_comparison`.

Official Homebrew formulae: [Python](https://formulae.brew.sh/formula/python@3.12), [FluidSynth](https://formulae.brew.sh/formula/fluid-synth), [FFmpeg](https://formulae.brew.sh/formula/ffmpeg). A macOS execution has not been verified in this checkpoint.

Launch from the repository root:

```bash
python -m streamlit run workstreams/abdullah/app.py
```

Open the local URL printed by Streamlit. In the sidebar, select the SoundFont file. If necessary, set executable paths in **Renderer paths**, or set `CSC575_FLUIDSYNTH` and `CSC575_FFMPEG` before launching. The environment variable prefix remains CSC575 to preserve the existing backend interface.

## Reproduce the demonstration in the interface

1. Select **Generate arrangement** and **Bundled examples**.
2. Select **Rock → Jazz · rock_001**. The app loads the supplied source and annotation, selects melody instrument 1 and target Jazz, and displays the input metadata.
3. Click **Transform and render**. The app validates the inputs, executes M, reopens and audits the exported MIDI, draws the comparison, then renders the source and output with the same settings.
4. Confirm two audio players, four MIDI/WAV downloads, the piano-roll image, and the run bundle/log/image downloads. Blue notes mark the selected melody; orange notes mark pitched accompaniment. Drums are omitted from the pitch view. The phrase boundaries and bar axis are shared between panels.
5. Download a run bundle. It contains exact source and annotation bytes, transformed MIDI, both WAVs, the comparison PNG, its beat-coordinate data, a JSON run log and replay instructions.
6. Select **Jazz → Rock · jazz_008** and repeat. Its supplied melody instrument index is 4; the generated output puts that protected melody at index 0. The raw audit checks the corresponding indices rather than assuming the source melody is the first instrument.

These are the committed examples under `results/taimoor_team_integration_20261201/examples`. They are training-pool development material with provisional chord and phrase annotations. They have not been relabelled as final reviewed examples.

## Use another prepared excerpt

Choose **Upload files**. Upload a cropped `.mid`/`.midi` and its version-1 annotation JSON. The annotated melody index becomes the initial selection. To select another melody instrument, provide an annotation for that choice. The app refuses a mismatch rather than silently changing the supplied annotation decision.

The annotation contract is the one in [Taimoor's input model](../workstreams/taimoor/model.py): a safe case ID; Jazz/Rock source style; split and provenance; melody index; tempo; 4/4 metre; complete bar count; one chord per bar; and contiguous phrase objects. Chords contain `root_pc` and distinct `intervals`; phrases contain `label`, `start_bar` and `bars`. Repeated labels must have the same length. The two bundled JSON files are complete examples.

The explicit source upload is authoritative. For staging, the adapter binds `midi_path` to that upload inside a temporary directory; it never reads a path from the user's machine named by uploaded JSON. The original uploaded JSON remains unchanged in the downloads, with its original hash in the log. Matching structure, tempo and length cannot establish that the supplied chord labels are musically correct; that remains an input-review responsibility.

Supported input limitations:

- Synchronous type-0/type-1 MIDI, beat-based timing, constant tempo and 4/4 metre. MIDI defaults of 120 BPM and 4/4 are supported when the corresponding metadata is absent and the annotations agree.
- The raw audit requires one channel/program per note-bearing track. Mixed-instrument raw tracks are rejected rather than mapped by guesswork.
- Declared tempo/metre metadata must match the shared audit convention: a single declaration at beat zero. Tempo changes, late declarations and conflicting/repeated metre declarations are outside this automatic path.
- The selected melody must be nonempty and pitched, fit inside the annotated excerpt, and match the annotation index. Its values use `PrettyMIDI.instruments`, not raw MIDI track numbers.
- The MIDI endpoint must agree with the complete-bar annotation within the backend's one-tick tolerance. Crop/preparation corrections belong in the preparation handoff; the app does not silently recrop the source.
- MP3/WAV input, chord inference, automatic musical review and learned style assessment are not part of this interface.

Malformed inputs show a clear error. A run that fails after starting returns a failed JSON log identifying the stage. Failed validation or rendering does not leave earlier audio presented as the new output. Changing source, annotations, melody, target, example, mode or renderer settings clears the previous result. The alternative **Play prepared MIDI** mode retains the earlier source-only and paired playback workflow.

## Command-line reproduction and replay

The same backend runs without the UI. Use a new output folder:

```bash
python -m workstreams.abdullah.workflow \
  --source results/taimoor_team_integration_20261201/examples/rock_001/rock_001.mid \
  --annotation results/taimoor_team_integration_20261201/examples/rock_001/rock_001.json \
  --target-style jazz \
  --soundfont /path/to/TimGM6mb.sf2 \
  --output results/local/my_rock_demo
```

For the other direction, use the files inside `examples/jazz_008` and target `rock`. The melody index defaults to the supplied annotation. `--fluidsynth` and `--ffmpeg` accept custom executable paths.

To replay a downloaded or CLI-created run, execute from the project root with paths into that run:

```bash
python -m workstreams.abdullah.workflow \
  --source /path/to/downloaded-run/source.mid \
  --annotation /path/to/downloaded-run/annotation.json \
  --config /path/to/downloaded-run/run.json \
  --soundfont /path/to/TimGM6mb.sf2 \
  --output results/local/my_replay
```

Replay checks the exact input hashes, arranger revision/file hashes, configuration and SoundFont hash. The run log also retains package and executable versions, source analysis, annotation provenance, selection trace, preservation measurements, output hashes and separate analysis/arrangement/validation/visualization/rendering times. The same MIDI is reproducible under the tested environment; WAV bytes can depend on synthesis-tool versions.

Both previews use 44.1-kHz stereo PCM16, SoundFont gain 0.2, disabled chorus/reverb, a 0.5-second tail, the existing final fade and the documented -23 LUFS/-2 dBTP procedure. Legitimate peak-limited files are explicitly identified. These are the same renderer controls used by the existing workstream.

## Validation evidence and remaining handoffs

The new evidence is in [`results/abdullah_workflow`](../results/abdullah_workflow/README.md). It distinguishes newly executed checks from Taimoor's earlier published results. It includes the two run records, generated MIDI, piano rolls, test logs, replay comparisons, input/backend/code hashes and startup verification. Generated WAVs and complete run bundles remain under the ignored `results/local/` tree and are included in the downloadable work folder.

Run the Abdullah tests with real rendering enabled:

```bash
CSC575_TEST_SOUNDFONT=/path/to/TimGM6mb.sf2 \
CSC575_TEST_FLUIDSYNTH=/path/to/fluidsynth \
python -m unittest discover -s tests -p 'test_abdullah*.py' -v
```

The complete merged repository also contains Taimoor's tests. Install `workstreams/taimoor/advanced_requirements.txt` and pytest to run `python -m pytest -q`. A core arranger/interface run does not require the optional trained classifier.

| Indicator | This checkpoint | Remaining condition |
| --- | --- | --- |
| PI3 | Implemented: input analysis, supplied annotations, M, two validation paths, rendering, configuration/error logging and replay | Unsupported inputs remain explicitly bounded above |
| PI4 | Technical workflow verified in both directions on the supplied development examples; setup and reproduction documented | Team agreement on final examples and actual hash-bound musical reviews remain pending |
| PI5 | Implemented: shared-axis, phrase-aligned source/output piano roll with correct source/output melody indices, dynamic pitch limits and export | Its phrase labels remain as supplied; the view does not certify their musical review |

Smit/designated reviewers still own melody, chord, phrase, genre and provenance review. The team's `jazz_020` replacement, frozen-manifest/split decisions and independent listening evaluation remain open as described in [Taimoor's December handoff](taimoor_december_integration.md). They were not completed or approved by the interface work. No human ratings or genre-quality scores are generated here.
