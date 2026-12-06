"""Final-study leakage boundaries, frozen-artifact and baseline negative controls."""
import hashlib
import json
from pathlib import Path

import mido
import numpy as np
import pretty_midi
import pytest

from workstreams.taimoor import learned_ranking
from workstreams.taimoor.final_study import (PROTOCOL, choose_configurations, implementation_hashes,
    normalize_baseline, split_records, validate_denominator, verify_frozen)
from workstreams.taimoor.fixtures import make_fixtures
from workstreams.taimoor.model import load_song
from workstreams.taimoor.team_handoff import dump, sha


def corpus():
    p=json.loads(PROTOCOL.read_text());exposed=set(p['previously_exposed_test_cases']);rows=[]
    for genre in ('jazz','rock'):
        for i in range(1,31):
            case=f'{genre}_{i:03d}';split='train' if i<=15 else 'val' if i<=20 else 'test'
            rows.append(dict(case_id=case,composition_key=case,source_style=genre,split=split,
                             prior_pilot_matches=[{'match':'prior'}] if case in exposed else []))
    return p,rows


def test_primary_subset_contains_exactly_the_unexposed_original_test_cases():
    p,rows=corpus();groups=split_records(rows,p)
    assert [len(groups[s]) for s in ('train','val','test','primary_test')]==[30,10,20,15]
    assert not any(r['prior_pilot_matches'] for r in groups['primary_test'])
    assert {r['case_id'] for r in groups['primary_test']} < {r['case_id'] for r in groups['test']}


@pytest.mark.parametrize('change',['duplicate','extra_exposure','role_change'])
def test_split_change_blocks_final_protocol(change):
    p,rows=corpus()
    if change=='duplicate':rows[1]['composition_key']=rows[0]['composition_key']
    elif change=='extra_exposure':rows[-1]['prior_pilot_matches']=[{}]
    else:rows[0]['split']='test'
    with pytest.raises(ValueError):split_records(rows,p)


def test_core_choice_stays_heuristic_when_learned_grid_has_lower_proxy():
    configs=[dict(eligible=True,continuity=4,reranker_weight=0,mean_selection_proxy=2),
             dict(eligible=True,continuity=1,reranker_weight=0,mean_selection_proxy=1.5),
             dict(eligible=True,continuity=.5,reranker_weight=1,mean_selection_proxy=1)]
    choices=choose_configurations(configs)
    assert choices['core']['continuity']==1 and choices['core']['reranker_weight']==0
    assert choices['learned']['continuity']==.5
    configs[0]['eligible']=False
    with pytest.raises(ValueError,match='Every validation'):choose_configurations(configs)


def test_corrected_revision_is_explicit_and_modified_features_are_rejected(tmp_path,monkeypatch):
    folder=tmp_path/'workstreams/vinay';folder.mkdir(parents=True)
    files={'style_features':'VALUE=1\n',
           'style_classifier':'from style_features import VALUE\nFEATURE_NAMES=["x"]\n',
           'style_ranking':'from style_classifier import FEATURE_NAMES\n'}
    blobs={}
    for name,content in files.items():
        path=folder/(name+'.py');path.write_text(content);data=path.read_bytes()
        blobs[name]=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    monkeypatch.setattr(learned_ranking,'CORRECTED_VINAY_FILES',blobs)
    monkeypatch.setattr(learned_ranking.subprocess,'check_output',lambda *a,**k:learned_ranking.CORRECTED_VINAY_REVISION+'\n')
    with pytest.raises(ValueError,match='pinned revision'):learned_ranking.load_vinay(tmp_path)
    team=learned_ranking.load_vinay(tmp_path,expected_revision=learned_ranking.CORRECTED_VINAY_REVISION)
    assert team.revision==learned_ranking.CORRECTED_VINAY_REVISION
    (folder/'style_features.py').write_text('VALUE=2\n')
    with pytest.raises(ValueError,match='Pinned teammate file changed'):
        learned_ranking.load_vinay(tmp_path,expected_revision=learned_ranking.CORRECTED_VINAY_REVISION)


def test_model_tampering_blocks_frozen_run(tmp_path):
    handoff=tmp_path/'handoff';handoff.mkdir();(handoff/'handoff_audit.json').write_text('{}')
    root=tmp_path/'run';root.mkdir();(root/'final_model.joblib').write_bytes(b'locally trained model')
    dump(root/'frozen_configuration.json',dict(code_sha256=implementation_hashes(),
         handoff_audit_sha256=sha(handoff/'handoff_audit.json'),test_outcomes_used_for_selection=False,
         frozen_file_sha256={'final_model.joblib':sha(root/'final_model.joblib')}))
    verify_frozen(root,handoff)
    (root/'final_model.joblib').write_bytes(b'changed')
    with pytest.raises(ValueError,match='Frozen artifact changed'):verify_frozen(root,handoff)


def test_failed_or_missing_conditions_cannot_shrink_report_denominator():
    report=dict(planned_conditions=2,runs=[{'technical_pass':True}],raw_midi_audit=[{'technical_pass':True}],failures=[])
    with pytest.raises(ValueError,match='Incomplete'):validate_denominator(report)
    report['runs'].append({'technical_pass':True});report['raw_midi_audit'].append({'technical_pass':False})
    with pytest.raises(ValueError,match='technically failing'):validate_denominator(report)


def test_baseline_metadata_repair_cannot_hide_accompaniment_changes(tmp_path):
    song=load_song(make_fixtures(tmp_path/'fixtures')[0]);raw=mido.MidiFile(song.midi_path)
    tracks=[track for track in raw.tracks if any(e.type=='note_on' and e.velocity for e in track)]
    next(e for e in tracks[1] if e.type=='note_on' and e.velocity).velocity-=1
    path=tmp_path/'changed.mid';raw.save(path)
    with pytest.raises(ValueError,match='B0 changed source note events'):
        normalize_baseline(song,path,tmp_path/'out.mid','instrument_only')
