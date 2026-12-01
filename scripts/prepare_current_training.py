"""Refresh only the original training pool from Smit's pinned current branch.

The amended upstream manifest is not frozen consistently. This produces an
explicit development-only handoff, retaining that issue in its audit record.
It never authorizes a final test run or labels automatic annotations reviewed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from scripts.integrate_team_baselines import SMIT_REVISION, load_smit
from workstreams.taimoor.model import load_song
from workstreams.taimoor.team_handoff import (SMIT_REVISION as OLD_REVISION, composition_key,
    dump, inside, normalize_endpoints, sha, write_style_manifest)


def prepare(source, previous, output):
    load_smit(source)  # Verify the branch and unchanged baseline/template files.
    if output.exists() and any(output.iterdir()):
        raise ValueError('Use a new empty training handoff directory')
    old = json.loads((previous/'handoff_audit.json').read_text())
    if old['source_revision'] != OLD_REVISION or old['failures']:
        raise ValueError('Previous corpus audit is not the pinned valid source audit')
    old_records = {r['case_id']: r for r in old['records']}
    manifest = source/'data/excerpt_manifest.csv'
    rows = list(csv.DictReader(manifest.open(encoding='utf-8')))
    if len({r['case_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate manifest case IDs')
    selected = [r for r in rows if r['split'] == 'train']
    if len(selected) != 30 or Counter(r['source_style'] for r in selected) != {'jazz':15, 'rock':15}:
        raise ValueError('Expected the original balanced 30-composition training pool')
    output.mkdir(parents=True)
    records, failures = [], []
    for row in selected:
        try:
            case = row['case_id']
            prior = old_records[case]
            if prior['split'] != 'train' or prior['composition_key'] != composition_key(row['source_id']):
                raise ValueError('Training role or composition identity changed')
            source_midi = inside(source, row['excerpt_path'])
            original = inside(source, 'data/'+row['source_style']+'/'+row['midi_file'])
            if row['status'] != 'OK' or sha(original) != row['sha256'] or sha(original) != prior['source_sha256']:
                raise ValueError('Training source status/hash changed')
            if sha(source_midi) != prior['original_excerpt_sha256']:
                raise ValueError('Training MIDI crop changed; requires a fresh complete source audit')
            annotation = source_midi.with_suffix('.json')
            info = json.loads(annotation.read_text())
            if any(info[k] != value for k, value in {'case_id':case, 'split':'train',
                    'source_style':row['source_style'], 'bars':int(row['crop_bars']),
                    'melody_track':int(row['excerpt_melody_track']), 'midi_path':source_midi.name}.items()):
                raise ValueError('Current annotation and manifest disagree')
            old_annotation = inside(previous, prior['annotation'])
            if sha(old_annotation) != prior['annotation_sha256']:
                raise ValueError('Previous handoff annotation changed')
            old_info = json.loads(old_annotation.read_text())
            midi = output/'prepared'/source_midi.name
            changes = normalize_endpoints(source_midi, midi, info['bars'])
            paired = midi.with_suffix('.json')
            paired.write_bytes(annotation.read_bytes())
            song = load_song(paired)
            records.append({**prior, 'annotation':paired.relative_to(output).as_posix(),
                            'midi':midi.relative_to(output).as_posix(),
                            'annotation_sha256':sha(paired), 'prepared_sha256':sha(midi),
                            'original_annotation_sha256':sha(annotation),
                            'endpoint_metadata_changes':changes,
                            'title':row['title'], 'artist':row['artist'],
                            'upstream_annotation_changed_fields':sorted(k for k in set(old_info)|set(info) if old_info.get(k)!=info.get(k)),
                            'annotation_review':'No completed hash-bound review supplied',
                            'duration_seconds':song.duration_beats*song.seconds_per_beat})
        except Exception as exc:
            failures.append({'case_id':row['case_id'], 'error':f'{type(exc).__name__}: {exc}'})
    frozen = json.loads((source/'data/manifest_frozen.json').read_text())
    actual_hash = sha(source/'data/dataset_manifest.csv')
    replacement = next(r for r in rows if r['case_id']=='jazz_020')
    old_replacement = old_records['jazz_020']
    report = {'scope':'Current original-training inputs only; upstream freeze/review problems remain unresolved',
              'source_revision':SMIT_REVISION, 'development_inputs_only':True,
              'previous_handoff_sha256':sha(previous/'handoff_audit.json'),
              'manifest_sha256':sha(manifest), 'upstream_freeze_hash_matches':actual_hash==frozen['manifest_sha256'],
              'upstream_recorded_manifest_sha256':frozen['manifest_sha256'],
              'upstream_actual_manifest_sha256':actual_hash,
              'upstream_manifest_rows':len(rows),
              'upstream_titles_and_artists_filled':sum(bool(r['title'].strip() and r['artist'].strip()) for r in rows),
              'upstream_distinct_source_name_groups':len({composition_key(r['source_id']) for r in rows}),
              'upstream_prior_pilot_exposure_in_test':old['previously_exposed_test_cases'],
              'jazz_020_replacement':{'title':replacement['title'], 'source_id':replacement['source_id'],
                                    'excerpt_unchanged_from_previous':sha(inside(source,replacement['excerpt_path']))==old_replacement['original_excerpt_sha256']},
              'planned_compositions':len(selected), 'compatible_compositions':len(records),
              'split_counts':dict(Counter(r['split'] for r in records)),
              'records':records, 'failures':failures,
              'original_validation_test_outputs_generated':False, 'final_evaluation_ready':False}
    write_style_manifest(output, records)
    report['style_manifest_sha256'] = sha(output/'style_dataset.csv')
    dump(output/'handoff_audit.json', report)
    print(f'Current training handoff: {len(records)}/{len(selected)}; upstream freeze hash matches: {report["upstream_freeze_hash_matches"]}; final ready: False')
    if failures:
        raise SystemExit('Current training handoff has recorded failures')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source-root','previous-handoff','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    prepare(args.source_root.resolve(), args.previous_handoff.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
