"""Controls for current teammate integration and development-only audio inputs."""
import csv
import json

import mido
import pytest

from scripts.integrate_team_baselines import fixed_from_template, note_signature, restore_b0_metadata
from scripts.render_advanced_listening import preflight
from workstreams.taimoor.advanced_study import CURRENT_TRAINING_REVISION, COMPARISON_METHODS, validate_development_handoff
from workstreams.taimoor.arranger import arrange, patterns
from workstreams.taimoor.fixtures import make_fixtures
from workstreams.taimoor.model import load_song, write_midi
from workstreams.taimoor.team_handoff import sha


def test_current_revision_requires_explicit_training_scope():
    audit = dict(source_revision=CURRENT_TRAINING_REVISION, records=[{'split':'train'}], failures=[])
    with pytest.raises(ValueError, match='Invalid source handoff'):
        validate_development_handoff(audit)
    audit['development_inputs_only'] = True
    validate_development_handoff(audit)
    audit['records'].append({'split':'test'})
    with pytest.raises(ValueError, match='Invalid source handoff'):
        validate_development_handoff(audit)


@pytest.mark.parametrize('style',['rock','jazz'])
def test_interchange_template_reuses_identical_fixed_adaptation(tmp_path,style):
    song = load_song(make_fixtures(tmp_path/'fixtures')[0])
    p = next(p for p in patterns(style) if p.name=='regular')
    t = {'name':'regular','bass':p.bass,'chords':p.comp,'drums':p.drums}
    actual, expected = tmp_path/'actual.mid', tmp_path/'expected.mid'
    write_midi(fixed_from_template(song,style,t), actual, song.duration_beats, song.phrases)
    output,_ = arrange(song,style,'fixed')
    write_midi(output, expected, song.duration_beats, song.phrases)
    assert actual.read_bytes()==expected.read_bytes()


def raw_b0(tmp_path,tempo_delta=0,corrupt_velocity=False):
    song = load_song(make_fixtures(tmp_path/'fixtures')[0])
    raw = mido.MidiFile(song.midi_path)
    for track in raw.tracks:
        for event in track:
            if event.type=='set_tempo':
                event.tempo += tempo_delta
    if corrupt_velocity:
        next(e for track in raw.tracks for e in track if e.type=='note_on' and e.velocity).velocity -= 1
    path = tmp_path/'raw.mid'; raw.save(path)
    return song,path


def test_b0_one_microsecond_repair_preserves_all_raw_notes(tmp_path):
    song,raw = raw_b0(tmp_path,tempo_delta=-1)
    output = tmp_path/'normalized.mid'
    result = restore_b0_metadata(song,raw,output)
    assert result['tempo_truncation_repaired']
    assert note_signature(song.midi_path)==note_signature(output)
    assert mido.MidiFile(song.midi_path).length==mido.MidiFile(output).length


def test_b0_repair_does_not_accept_changed_notes(tmp_path):
    song,raw = raw_b0(tmp_path,corrupt_velocity=True)
    with pytest.raises(ValueError,match='changed source note events'):
        restore_b0_metadata(song,raw,tmp_path/'out.mid')


def test_b0_repair_does_not_hide_larger_tempo_errors(tmp_path):
    song,raw = raw_b0(tmp_path,tempo_delta=-2)
    with pytest.raises(ValueError,match='one-microsecond repair policy'):
        restore_b0_metadata(song,raw,tmp_path/'out.mid')


def render_inputs(tmp_path):
    rows,runs,audits = [],[],[]
    for condition in ('source',*COMPARISON_METHODS):
        path=tmp_path/(condition+'.mid');path.write_bytes(('input-'+condition).encode())
        digest=sha(path)
        rows.append(dict(case_id='case',condition=condition,midi_path=path.name,midi_sha256=digest,
                         melody_track_index=0,source_midi_path='source.mid',sample_rate=44100,
                         target_lufs=-23,tail_seconds=.5,audio_status='not_rendered'))
        if condition!='source':
            runs.append(dict(case_id='case',condition=condition,technical_pass=True,output_sha256=digest))
            audits.append(dict(case_id='case',method=condition,technical_pass=True,output_sha256=digest))
    report=dict(failures=[],final_evaluation_ready=False,runs=runs,raw_midi_audit=audits)
    (tmp_path/'comparison_results.json').write_text(json.dumps(report))
    (tmp_path/'development_roles.json').write_text(json.dumps(dict(fitting=[],checks=[
        dict(case_id='case',split='train',prepared_sha256=sha(tmp_path/'source.mid'))])))
    write_rows(tmp_path,rows)
    return rows,report


def write_rows(root,rows):
    with (root/'render_handoff.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def test_render_preflight_accepts_only_complete_hash_bound_inputs(tmp_path):
    render_inputs(tmp_path)
    _,groups=preflight(tmp_path)
    assert set(groups['case'])=={'source',*COMPARISON_METHODS}
    (tmp_path/'adaptive.mid').write_bytes(b'changed after audit')
    with pytest.raises(ValueError,match='checksum mismatch'):
        preflight(tmp_path)


@pytest.mark.parametrize('corruption',['missing_method','mixed_settings','failing_audit','test_input'])
def test_render_preflight_blocks_invalid_studies_before_synthesis(tmp_path,corruption):
    rows,report=render_inputs(tmp_path)
    if corruption=='missing_method':
        write_rows(tmp_path,rows[:-1])
    elif corruption=='mixed_settings':
        rows[0]['target_lufs']=-20;write_rows(tmp_path,rows)
    elif corruption=='failing_audit':
        report['raw_midi_audit'][0]['technical_pass']=False
        (tmp_path/'comparison_results.json').write_text(json.dumps(report))
    else:
        (tmp_path/'development_roles.json').write_text(json.dumps(dict(fitting=[],checks=[dict(case_id='case',split='test')])))
    with pytest.raises(ValueError):
        preflight(tmp_path)
