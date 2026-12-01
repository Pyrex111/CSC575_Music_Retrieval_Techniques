# Current team integration evidence — 1 December 2026

See the [objective and dependency assessment](../../docs/taimoor_december_integration.md).
This is training-pool development evidence. Final evaluation readiness is false
and listener responses collected are zero.

## Evidence

- `training_handoff_audit.json`: current 30-case training handoff, actual upstream
  manifest checksum and unresolved freeze/replacement/exposure issues.
- `development_roles.json`: 20 fitting / 10 internal check records with hashes.
- `classifier_cv.json`, `development_classifier_check.json`, `model_manifest.json`
  and `references.json`: fitting and internal model diagnostics. The local joblib
  model is reproducible and is not committed.
- `grid_summary.csv`, `strata_summary.csv` and `development_selection.json`:
  the refreshed 27-configuration / 270-condition study and provisional choice.
- `comparison_results.json` and `comparison_summary.csv`: actual Smit B0,
  Smit-JSON B1, heuristic M, no continuity, learned M and development-selected M;
  60/60 outputs pass the strict raw-event audit.
- `audio_validation.json`: actual 70-clip rendering, audio hashes, settings and
  per-file measurements. WAV masters are generated run artifacts, not committed.
- `examples/rock_001` and `examples/jazz_008`: source MIDI, current annotation and
  all six output MIDIs, covering Rock-to-Jazz and Jazz-to-Rock respectively.
- `verification.json` and `evidence_manifest.json`: checks and exported hashes.

The JSON output/annotation paths describe the generated run directories named
below. The exported `render_handoff.csv` rebases its paths relative to this CSV.
Recreate the local runs before using its 70 paths. Only the two example groups
are committed as MIDI assets; the complete outputs also accompany the separately
delivered listening archive. Historical November results are retained separately.

## Reproduction

Use Python 3.10+ and install `workstreams/taimoor/advanced_requirements.txt`.
Create clean, detached input worktrees at the exact revisions:

```bash
git fetch origin
git worktree add --detach ../smit-pinned ac9eb64673a4c6cfa086acbda5296f302dbf9ee9
git worktree add --detach ../smit-current 0e58ad34f42d3ae6996bfc94ace67f53b0d5beb8
git worktree add --detach ../vinay-current dcf7a4218243606e79055212830e08f4bfd9ff55
git worktree add --detach ../abdullah-current fb3ce6f0aa8aae2074a89d639271f345079cb519
```

The historical corpus-audit command below deliberately returns nonzero for the
known Ipanema split conflict after writing its 60-case audit. Inspect that audit;
continue only when failures are empty and the recorded conflict is the known
duplicate. The next command does not approve this split; it refreshes only the
unchanged original training MIDI crops with current annotations.

```bash
python -m workstreams.taimoor.team_handoff prepare --source-root ../smit-pinned --output results/local/dec01_handoff
python -m scripts.prepare_current_training --source-root ../smit-current --previous-handoff results/local/dec01_handoff --output results/local/dec01_current_training
python -m workstreams.taimoor.advanced_study fit-development --handoff results/local/dec01_current_training --output results/local/dec01_current_advanced --vinay-root ../vinay-current
python -m workstreams.taimoor.advanced_study sensitivity --handoff results/local/dec01_current_training --output results/local/dec01_current_advanced --vinay-root ../vinay-current
python -m workstreams.taimoor.advanced_study compare-development --handoff results/local/dec01_current_training --output results/local/dec01_current_advanced --vinay-root ../vinay-current
python -m scripts.integrate_team_baselines --handoff results/local/dec01_current_training --advanced results/local/dec01_current_advanced --smit-root ../smit-current --vinay-root ../vinay-current --output results/local/dec01_current_team_v2
```

For audio, install FluidSynth, FFmpeg and a GM SoundFont. The recorded run used
FluidSynth 2.4.4, FFmpeg 7.1.5 and TimGM6mb; exact executable version strings and
the SoundFont hash are in `audio_validation.json`. Binary versions can affect
waveform hashes. Every clip within this run uses identical synthesis settings.

```bash
python -m scripts.render_advanced_listening --comparison results/local/dec01_current_team_v2 --abdullah-root ../abdullah-current --soundfont /usr/share/sounds/sf2/TimGM6mb.sf2 --output results/local/dec01_listening
python -m pytest -q
```

The public kit is `results/local/dec01_listening/public_kit/index.html`. Keep
`private_method_key.csv` outside the material shared with listeners. This is an
internal six-method diagnostic, not Vinay's final balanced three-method schedule.
No ratings are filled by the generator. Use fresh output folders for new runs.

Taimoor's integration changes no upstream teammate source files. Original B0
generation times and the wrapper's integration times are separate fields; copied
M outputs are not newly benchmarked transformations. Internal classifier scores
and structural distances do not independently measure musical quality.
