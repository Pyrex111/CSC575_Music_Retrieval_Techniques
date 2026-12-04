# Frozen final evaluation — 3 December 2026

The [assessment](../../docs/taimoor_final_evaluation.md) explains the approved
15-primary/20-supplementary protocol, methods, outcomes and remaining handoffs.
The source and annotation records are supplied estimates, not independently
verified musical ground truth. No actual listener responses are included.

## Main evidence

- `protocol.json`, `frozen_configuration.json`: the adopted protocol and
  validation-only settings, frozen before test output generation.
- `classifier_selection.json`, `classifier_test.json`, `references.json`:
  corrected-feature model selection, source-label classification and
  training-only descriptor references.
- `validation_grid_summary.csv`: all 27 settings / 270 validation conditions.
- `comparison_results.json`, `comparison_summary.csv`, `per_composition_results.csv`:
  final outputs, complete denominators, raw audits and both overlapping summaries.
- `vinay_preservation.json`: unchanged teammate preservation evaluator, 120/120 passes.
- `paired_primary_intervals.json`, `ablation_changes.json`: descriptive paired
  composition intervals and actual note-event differences from core M.
- `outputs/`: all 120 final MIDI exports. `prepared/`: their 20 source MIDI and
  supplied annotation pairs. `midi_handoff.csv` maps all methods and source/output
  melody indices, including non-first source melodies.
- `demo_arranger_configuration.json`: core M, style 1, continuity 0.1; this differs
  from the previous UI default. `demo/` contains two new workflow logs, generated
  piano rolls and verification with the frozen configuration.
- `audio_validation.json` and `listening_preparation.json`: rendering measurements
  and proposed schedule, copied after completion. WAV/MP3 media and private method
  keys are in the separately delivered handoff archives, not committed audio files.
- `verification.json`, `evidence_manifest.json`: result checks and file hashes.

The full local fitted model, validation grid and frozen input directory remain
reproducible run artifacts. Their exact original hashes are retained; only the
final-test source subset is committed as prepared MIDI here. Input paths in the
original corpus audit describe the full generated handoff, not just this subset.

## Reproduction

Install `workstreams/taimoor/final_requirements.txt`, which also includes the
reporting dependency for Vinay's regression tests. Create clean teammate worktrees:

```bash
git fetch origin
git worktree add --detach ../smit-final 9a1eec1e8e201f868f1ecb43a43f1107353ad865
git worktree add --detach ../vinay-final 0bf80a0e43871e597078fe3c742d23d9a2284a30
git worktree add --detach ../abdullah-final a80b8689bbff5bb991642e39487d5513758983d0
```

Use fresh output folders. Preserve the freeze before running the final stage:

```bash
python -m workstreams.taimoor.team_handoff prepare --source-root ../smit-final --source-revision 9a1eec1e8e201f868f1ecb43a43f1107353ad865 --output results/local/final_handoff
python -m workstreams.taimoor.final_study freeze --handoff results/local/final_handoff --source-root ../smit-final --vinay-root ../vinay-final --output results/local/final_study
python -m workstreams.taimoor.final_study evaluate --handoff results/local/final_handoff --source-root ../smit-final --vinay-root ../vinay-final --output results/local/final_study
python -m scripts.summarize_final_study --study results/local/final_study --handoff results/local/final_handoff --vinay-root ../vinay-final --output results/local/final_evidence
python -m pytest -q
```

The preparation checks the upstream freeze and all 120 original file hashes,
then adjusts terminal endpoint metadata only where needed. No musical/control
events are altered. Baseline generation uses Smit's unchanged released scripts.
The common wrapper corrects at most one microsecond/beat of writer truncation
and restores exact excerpt/phrase metadata; exact raw baseline note events must
remain unchanged. Core M cannot receive learned scores.

For audio, install FluidSynth, FFmpeg and a GM SoundFont. Copy the committed
`proposed_listening_plan.json` into your generated study directory if recreating
the same proposed six-composition schedule. This plan was selected by case-ID
hash before the recorded final outcomes, and still needs recruitment coordination.

```bash
python -m scripts.render_final_listening --study results/local/final_study --handoff results/local/final_handoff --abdullah-root ../abdullah-final --vinay-root ../vinay-final --soundfont /path/to/TimGM6mb.sf2 --output results/local/final_audio
```

The public listening folder contains anonymous MP3s, questionnaire, blank forms
and participant pages. Twelve slots do not mean twelve people have participated.
Keep private schedules, keys, method-labelled manifests and technical scores out
of participant materials. The candidate-ranking classifier and structural proxies
are not independent evidence of perceptual improvement.
