"""Match Smit's pinned baselines to Taimoor's training-pool development study.

No final-test generation, annotation review or perceptual result is performed.
Smit's original files are imported unchanged; B1 pitch adaptation is Taimoor's.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import asdict
import hashlib
import importlib.util
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pretty_midi
import mido

from workstreams.taimoor.advanced_study import COMPARISON_METHODS, output_metrics, verify_training_inputs
from workstreams.taimoor.arranger import PALETTES, Pattern, adapt, patterns
from workstreams.taimoor.independent_audit import audit_case, parse
from workstreams.taimoor.learned_ranking import load_vinay
from workstreams.taimoor.model import load_song, protected_output, write_midi
from workstreams.taimoor.team_handoff import dump, inside, sha


SMIT_REVISION = '0e58ad34f42d3ae6996bfc94ace67f53b0d5beb8'
SMIT_BLOBS = {
    'b0_baseline.py': '4ff5df25ae8e3ba73401248a8a6dd9327b41a1dd',
    'b1_templates.py': '8ff427d915a34d6c5d36345da7f256b40bac1840',
    'b1_templates.json': 'a2a9163c05776ab864ff2aaba32c7dff8bf94a8a',
}


def git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def load_smit(checkout):
    checkout = Path(checkout).resolve()
    actual = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != SMIT_REVISION:
        raise ValueError('Use the pinned Smit checkout: '+SMIT_REVISION)
    for name, expected in SMIT_BLOBS.items():
        if git_blob(checkout/name) != expected:
            raise ValueError('Pinned baseline changed: '+name)
    modules = []
    for name in ('b0_baseline', 'b1_templates'):
        spec = importlib.util.spec_from_file_location('csc575_smit_'+name, checkout/(name+'.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    b0, templates = modules
    problems = templates.check()
    if problems:
        raise ValueError('Invalid teammate templates: '+repr(problems))
    doc = json.loads((checkout/'b1_templates.json').read_text())
    for style, (bass, chords) in PALETTES.items():
        expected = {'bass': bass, 'chords': chords, 'drums': 0}
        if b0.PALETTES[style] != expected or doc['palettes'][style] != {
                'bass_program': bass, 'chords_program': chords, 'drum_kit_program': 0}:
            raise ValueError('B0/B1/M palette mismatch')
        converted = {t['name']: Pattern(t['name'], t['bass'], t['chords'], t['drums'])
                     for t in templates.load_templates().values() if t['style'] == style}
        if converted != {p.name: p for p in patterns(style)}:
            raise ValueError('B1 and M pattern banks differ')
        if templates.b1_default(style)['name'] != 'regular':
            raise ValueError('B1 must use the fixed regular template')
    return b0, templates


def fixed_from_template(song, style, template):
    """Share M's exact chord mapping, registers, dynamics and note durations."""
    pattern = Pattern(template['name'], template['bass'], template['chords'], template['drums'])
    output = protected_output(song)
    tracks = {
        'bass': pretty_midi.Instrument(PALETTES[style][0], name='bass'),
        'chords': pretty_midi.Instrument(PALETTES[style][1], name='chords'),
        'drums': pretty_midi.Instrument(0, is_drum=True, name='drums'),
    }
    for bar, chord in enumerate(song.chords):
        for event in adapt(pattern, chord, bar):
            tracks[event.role].notes.append(pretty_midi.Note(
                event.velocity, event.pitch, event.start*song.seconds_per_beat,
                (event.start+event.duration)*song.seconds_per_beat))
    output.instruments.extend(tracks.values())
    return output


def note_signature(path):
    """All source notes, including velocity, in exact rational beat coordinates."""
    raw = parse(path)
    # Track/channel numbers may be reassigned by serialization; instrument order is fixed.
    order = {track: i for i, track in enumerate(raw['instrument_tracks'])}
    return Counter((order[t], pitch, start, end, velocity)
                   for t, _, pitch, start, end, velocity in raw['notes'])


def restore_b0_metadata(song, raw_path, output):
    """Restore only the one-microsecond tempo truncation from PrettyMIDI's writer.

    Reading/re-writing that truncated tempo without this correction compounds it.
    Raw note beat positions are checked separately before and after the repair.
    """
    if note_signature(song.midi_path) != note_signature(raw_path):
        raise ValueError('Unwrapped B0 changed source note events')
    expected = parse(song.midi_path)['tempos']
    raw = mido.MidiFile(raw_path)
    actual = parse(raw_path)['tempos']
    if len(expected)!=1 or len(actual)!=1 or expected[0][0]!=actual[0][0] or abs(expected[0][1]-actual[0][1])>1:
        raise ValueError('B0 tempo change exceeds the documented one-microsecond repair policy')
    for track in raw.tracks:
        for event in track:
            if event.type=='set_tempo':
                event.tempo = expected[0][1]
    buffer = BytesIO()
    raw.save(file=buffer)
    buffer.seek(0)
    write_midi(pretty_midi.PrettyMIDI(buffer), output, song.duration_beats, song.phrases)
    if note_signature(song.midi_path)!=note_signature(output):
        raise ValueError('B0 shared metadata normalization changed note events')
    return {'raw_tempo_microseconds_per_beat':actual[0][1],
            'restored_source_tempo_microseconds_per_beat':expected[0][1],
            'tempo_truncation_repaired':actual[0][1]!=expected[0][1]}


def compare(handoff, advanced, smit_root, vinay_root, output):
    if output.exists() and any(output.iterdir()):
        raise ValueError('Use a new empty integration directory')
    b0, templates = load_smit(smit_root)
    roles = json.loads((advanced/'development_roles.json').read_text())
    records = roles['checks']
    verify_training_inputs(handoff, records)
    current_rows = {r['case_id']: r for r in csv.DictReader(
        (smit_root/'data/excerpt_manifest.csv').open(encoding='utf-8'))}
    # Metadata additions need not invalidate old training inputs, but event/annotation drift does.
    for row in records:
        current = current_rows[row['case_id']]
        if current['split'] != 'train' or current['source_style'] != row['source_style']:
            raise ValueError('Current team split/style no longer matches the development input')
        source = inside(smit_root, current['excerpt_path'])
        if sha(source) != row['original_excerpt_sha256'] or sha(source.with_suffix('.json')) != row['original_annotation_sha256']:
            raise ValueError('Training excerpt or annotation changed: '+row['case_id'])
    original_path = advanced/'comparison/comparison_results.json'
    original = json.loads(original_path.read_text())
    if original['failures'] or len(original['runs']) != len(records)*len(COMPARISON_METHODS):
        raise ValueError('Incomplete original development comparison')
    if not all(r['technical_pass'] for r in original['runs']+original['raw_midi_audit']):
        raise ValueError('Original development comparison has technical failures')
    references = json.loads((advanced/'references.json').read_text())
    team = load_vinay(vinay_root)
    output.mkdir(parents=True)
    runs, audits, failures = [], [], []
    for record in records:
        song = load_song(handoff/record['annotation'])
        target = 'jazz' if song.source_style == 'rock' else 'rock'
        for condition in COMPARISON_METHODS:
            path = output/'outputs'/song.case_id/(condition+'.mid')
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                prior = next(r for r in original['runs'] if r['case_id'] == song.case_id and r['condition'] == condition)
                previous = advanced/'comparison/outputs'/song.case_id/(condition+'.mid')
                if sha(previous) != prior['output_sha256']:
                    raise ValueError('Previous development output changed')
                started = time.perf_counter()
                details = {}
                if condition == 'instrument_only':
                    raw = output/'raw_b0'/f'{song.case_id}.mid'
                    raw.parent.mkdir(exist_ok=True)
                    roles_used = b0.make_b0(song.midi_path, raw, b0.PALETTES[target], song.melody_track)
                    problems = b0.verify(song.midi_path, raw, b0.PALETTES[target], song.melody_track)
                    if problems:
                        raise ValueError('Smit B0 verification failed: '+repr(problems))
                    metadata = restore_b0_metadata(song, raw, path)
                    details = {'source_roles': roles_used, 'smit_verify_problems': problems,
                               'all_source_note_events_preserved': note_signature(song.midi_path) == note_signature(path),
                               'raw_b0_sha256': sha(raw),
                               'serialization_policy': 'Shared writer restores constant tempo, exact endpoints and supplied phrase markers',
                               **metadata}
                    if not details['all_source_note_events_preserved']:
                        raise ValueError('B0 changed source note events in the strict raw-event check')
                    melody_index = song.melody_track
                elif condition == 'fixed':
                    template = templates.b1_default(target)
                    write_midi(fixed_from_template(song, target, template), path, song.duration_beats, song.phrases)
                    details = {'template_id': template['id'], 'shared_adaptation': 'workstreams.taimoor.arranger.adapt',
                               'matches_previous_fixed_note_events': note_signature(previous) == note_signature(path)}
                    if not details['matches_previous_fixed_note_events']:
                        raise ValueError('Smit fixed template no longer matches the controlled B1')
                    melody_index = 0
                else:
                    shutil.copyfile(previous, path)
                    melody_index = 0
                elapsed = time.perf_counter()-started
                values, _ = output_metrics(song, path, melody_index, team, references)
                audit = audit_case(handoff/record['annotation'], output/'outputs', methods=(condition,))[0]
                audits.append(audit)
                runs.append({**prior, **values, 'technical_pass': audit['technical_pass'],
                             'output_sha256': sha(path), 'output': path.relative_to(output).as_posix(),
                             'baseline_integration': details,
                             'integration_seconds': elapsed,
                             'generation_policy': 'Smit B0 / Smit template with Taimoor adaptation' if condition in ('instrument_only','fixed') else 'Unchanged previous development output',
                             'integration_runtime_includes_generation': condition in ('instrument_only','fixed')})
            except Exception as exc:
                failures.append({'case_id': song.case_id, 'condition': condition,
                                 'error': f'{type(exc).__name__}: {exc}'})
    summary = []
    for condition in COMPARISON_METHODS:
        rows = [r for r in runs if r['condition'] == condition]
        summary.append({'condition': condition, 'planned': len(records), 'completed': len(rows),
                        'raw_audit_passes': sum(r['technical_pass'] for r in rows),
                        'mean_target_reference_distance': sum(r['target_reference_distance'] for r in rows)/len(rows) if rows else None})
    report = {'scope': 'Training-pool development integration only; no final-test outputs or listener ratings',
              'smit_revision': SMIT_REVISION, 'vinay_revision': team.revision,
              'baseline_file_sha256': {name: sha(smit_root/name) for name in SMIT_BLOBS},
              'previous_comparison_sha256': sha(original_path),
              'runner_sha256': sha(Path(__file__)), 'runs': runs, 'raw_midi_audit': audits,
              'planned_conditions': len(records)*len(COMPARISON_METHODS), 'summary': summary,
              'failures': failures, 'six_pattern_bank_equivalence': True,
              'original_validation_test_outputs_generated': False,
              'final_evaluation_ready': False, 'listener_responses_collected': 0,
              'runtime_note': 'Original transform_seconds describe the earlier run. integration_seconds are separate; reused outputs are not fresh transformation benchmarks.',
              'interpretation': 'Technical preservation and structural proxies do not establish perceived style or preference.'}
    dump(output/'comparison_results.json', report)
    dump(output/'development_roles.json', roles)
    with (output/'render_handoff.csv').open('w', newline='', encoding='utf-8') as handle:
        fields = ['case_id','condition','midi_path','midi_sha256','melody_track_index',
                  'source_midi_path','sample_rate','target_lufs','tail_seconds','audio_status']
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        for record in records:
            source = handoff/record['midi']
            relative_source = os.path.relpath(source, output)
            group = [('source', source, record['melody_track'])] + [
                (r['condition'], output/r['output'], record['melody_track'] if r['condition']=='instrument_only' else 0)
                for r in runs if r['case_id'] == record['case_id']]
            for condition, path, melody_index in group:
                writer.writerow(dict(case_id=record['case_id'], condition=condition,
                                     midi_path=os.path.relpath(path, output), midi_sha256=sha(path),
                                     melody_track_index=melody_index, source_midi_path=relative_source,
                                     sample_rate=44100, target_lufs=-23, tail_seconds=.5, audio_status='not_rendered'))
    print(f'Team baseline integration: {len(runs)}/{report["planned_conditions"]}; raw passes {sum(r["technical_pass"] for r in audits)}; failures {len(failures)}')
    if failures or len(runs) != report['planned_conditions'] or not all(r['technical_pass'] for r in audits):
        raise SystemExit('Integration failures recorded; do not use this batch for listening')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('handoff','advanced','smit-root','vinay-root','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    compare(args.handoff.resolve(), args.advanced.resolve(), args.smit_root.resolve(),
            args.vinay_root.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
