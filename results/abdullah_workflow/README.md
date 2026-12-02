# Abdullah: complete-workflow evidence

Objective 2 PI3 and PI5 implementation; PI4 technical validation on the supplied development examples.

These are newly executed end-to-end runs, separate from Taimoor's published 70-clip integration. No model was trained and no annotation was relabelled reviewed. The application reuses his unchanged arranger and Abdullah's existing renderer.

## Recorded checks

- **128 tests passed**, including 41 Abdullah test methods and 87 other collected test cases. The pytest runner also reports 34 passing subtests. There were no skips. Actual run time: **103.09 seconds**. See `tests.log`.
- The normal Streamlit entry point was exercised through AppTest in both directions, using bundled and uploaded source/annotation inputs. Checks cover two players, one comparison image, exact MIDI/WAV/log/image/bundle download bytes, source/annotation/selection/renderer changes, and failure handling.
- A headless server returned **HTTP 200 / ok** on its health endpoint when checked in the same execution session. This is a startup check; a live browser visual inspection and execution on macOS were not performed.
- Both exported piano rolls were inspected. Dynamic pitch bounds and correct non-first source melody indices also have automated tests.

| Case | Direction | MIDI duration (s) | WAV frames per clip | Source/output LUFS | Raw melody-event differences | Total workflow (s) |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| rock_001 | Rock → Jazz | 31.219456 | 1,398,828 | -23.00 / -23.00 | 0 | 6.342 |
| jazz_008 | Jazz → Rock | 32.000000 | 1,433,250 | -23.00 / -23.01 | 0 | 6.935 |

All four WAVs are nonempty, unclipped 44.1-kHz stereo PCM16. Frame counts match within each pair. Both raw-MIDI audits pass, including exact melody pitch/onset/end/velocity agreement, tempo, metre, phrase markers, duration, bounds and generated accompaniment constraints. Chord compatibility is measured against the supplied map; it does not validate that map musically.

## Replay

The CLI replayed each exported run from its exact source/annotation bytes and run.json. For both cases, transformed MIDI, source WAV, transformed WAV, comparison PNG and comparison JSON hashes were **identical** in this environment. See `replay_verification.json`. This observation is not a guarantee of identical WAV bytes under different FluidSynth/FFmpeg versions.

The tested FluidSynth executable is 2.3.4 and runtime library is 2.4.4; FFmpeg reports its exact build in each run.json. TimGM6mb is identified by its hash. All paired clips use one renderer, one bank, 44.1-kHz PCM16, the same tail/fade and loudness policy. Processing times are single-run observations on the recorded platform, not a benchmark.

## Files

- `rock_001/` and `jazz_008/`: run.json, transformed.mid, comparison.png, and its exact beat-coordinate data. Source MIDI/annotations are in the committed team example folders.
- `verification.json`: code/test hashes, test denominator, startup check, run summaries and explicit status by indicator.
- `replay_verification.json`: newly measured results and replay identities.
- `startup_verification.json` and `startup.log`: headless launch evidence.
- Full outputs, including WAVs and replay run logs, are generated in `results/local/abdullah_workflow/`. The downloadable work folder includes these.

## Completion limits

**PI3 and PI5 are implemented. PI4 technical validation and reproduction are complete for these supplied development examples; final reviewed-example agreement remains pending.** Neither the source annotations nor the final corpus/splits were approved by this work. No human ratings, genre classifier scores or claims of better musical quality are produced.

See [the demonstration guide](../../docs/abdullah_demo.md) for setup, supported inputs, exact reproduction commands, current defaults, ownership, and remaining teammate handoffs.
