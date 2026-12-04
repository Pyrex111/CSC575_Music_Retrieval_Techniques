"""Freeze on train/validation, then evaluate the adopted 15/20 test protocol.

The final command cannot tune: it verifies every frozen artifact and source hash
before loading its own locally trained model or generating a test arrangement.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import platform
import shutil
import sys
import time

import joblib
import mido
import numpy as np
import pandas as pd
import pretty_midi
from sklearn.base import clone
from sklearn.metrics import confusion_matrix, f1_score

from .advanced_study import (COMPARISON_METHODS, make_references, output_metrics,
                             strata, summarize_grid)
from .arranger import PALETTES, Pattern, Weights, arrange, patterns
from .checkpoint import valid
from .independent_audit import audit_case, melody, parse
from .learned_ranking import CORRECTED_VINAY_REVISION, LearnedPenalty, anchored_features, load_vinay
from .model import load_song, write_midi
from .team_handoff import (FINAL_SMIT_REVISION, assert_revision, checked_records,
                           dump, inside, sha)


HERE = Path(__file__).parent
PROTOCOL = HERE/'final_protocol.json'
BASELINE_BLOBS = {
    'b0_baseline.py':'4ff5df25ae8e3ba73401248a8a6dd9327b41a1dd',
    'b1_baseline.py':'75e73388b78a0749afcfcc15d4363ae086213062',
    'b1_templates.py':'8ff427d915a34d6c5d36345da7f256b40bac1840',
    'b1_templates.json':'a2a9163c05776ab864ff2aaba32c7dff8bf94a8a',
}


def implementation_hashes():
    return {p.name:sha(p) for p in sorted(HERE.glob('*.py'))} | {PROTOCOL.name:sha(PROTOCOL)}


def split_records(records, protocol):
    groups = {split:[r for r in records if r['split']==split] for split in ('train','val','test')}
    if [len(groups[s]) for s in groups] != [30,10,20]:
        raise ValueError('Require the adopted 30/10/20 composition split')
    if len({r['case_id'] for r in records})!=60 or len({r['composition_key'] for r in records})!=60:
        raise ValueError('Require 60 distinct case IDs and composition groups')
    expected_exposure = set(protocol['previously_exposed_test_cases'])
    actual_exposure = {r['case_id'] for r in groups['test'] if r['prior_pilot_matches']}
    if actual_exposure != expected_exposure:
        raise ValueError('Prior exposure differs from the adopted protocol')
    groups['primary_test'] = [r for r in groups['test'] if r['case_id'] not in expected_exposure]
    if len(groups['primary_test'])!=15 or any(r['prior_pilot_matches'] for r in groups['primary_test']):
        raise ValueError('Primary test must contain 15 unexposed compositions')
    return groups


def load_baselines(source):
    assert_revision(source, FINAL_SMIT_REVISION)
    for name, expected in BASELINE_BLOBS.items():
        data=(source/name).read_bytes()
        if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=expected:
            raise ValueError('Released Smit baseline changed: '+name)
    saved={name:sys.modules.get(name) for name in ('b0_baseline','b1_templates','b1_baseline')}
    loaded={}
    try:
        for name in saved:
            spec=importlib.util.spec_from_file_location(name,source/(name+'.py'))
            module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
            loaded[name]=module
    finally:
        for name,value in saved.items():
            if value is None:sys.modules.pop(name,None)
            else:sys.modules[name]=value
    b0,b1,templates=(loaded[n] for n in ('b0_baseline','b1_baseline','b1_templates'))
    if templates.check():raise ValueError('Invalid fixed templates')
    palettes=json.loads((source/'b1_templates.json').read_text())['palettes']
    for style,(bass,chords) in PALETTES.items():
        if b0.PALETTES[style]!={'bass':bass,'chords':chords,'drums':0} or palettes[style]!={
                'bass_program':bass,'chords_program':chords,'drum_kit_program':0}:
            raise ValueError('B0/B1/M palette mismatch')
        bank={t['name']:Pattern(t['name'],t['bass'],t['chords'],t['drums'])
              for t in templates.load_templates().values() if t['style']==style}
        if bank!={p.name:p for p in patterns(style)} or templates.b1_default(style)['name']!='regular':
            raise ValueError('B1/M library or fixed-pattern selection mismatch')
    return b0,b1,palettes


def all_note_events(path):
    raw=parse(path);order={t:i for i,t in enumerate(raw['instrument_tracks'])}
    return Counter((order[t],pitch,start,end,velocity) for t,_,pitch,start,end,velocity in raw['notes'])


def normalize_baseline(song, raw_path, output, condition):
    original, raw = parse(song.midi_path), parse(raw_path)
    output_index=song.melody_track if condition=='instrument_only' else 0
    if melody(original,song.melody_track)!=melody(raw,output_index):
        raise ValueError('Baseline changed exact melody note events')
    if condition=='instrument_only' and all_note_events(song.midi_path)!=all_note_events(raw_path):
        raise ValueError('B0 changed source note events')
    if len(original['tempos'])!=1 or len(raw['tempos'])!=1 or original['tempos'][0][0]!=raw['tempos'][0][0] or abs(
            original['tempos'][0][1]-raw['tempos'][0][1])>1:
        raise ValueError('Baseline tempo drift exceeds one-microsecond metadata policy')
    midi=mido.MidiFile(raw_path)
    for track in midi.tracks:
        for message in track:
            if message.type=='set_tempo':message.tempo=original['tempos'][0][1]
    buffer=BytesIO();midi.save(file=buffer);buffer.seek(0)
    write_midi(pretty_midi.PrettyMIDI(buffer),output,song.duration_beats,song.phrases)
    if all_note_events(raw_path)!=all_note_events(output):
        raise ValueError('Metadata normalization changed baseline note events')
    return {'raw_sha256':sha(raw_path), 'source_tempo_microseconds':original['tempos'][0][1],
            'raw_tempo_microseconds':raw['tempos'][0][1],
            'tempo_truncation_repaired':original['tempos']!=raw['tempos'],
            'exact_raw_note_events_preserved':True,
            'metadata_policy':'Restore at most 1 microsecond/beat, exact bar endpoint and supplied phrase markers'}


def frame_for(handoff, records, team, required_split):
    if required_split not in ('train','val','test') or any(r['split']!=required_split for r in records):
        raise ValueError('Feature extraction received an unexpected split')
    rows=[]
    for record in records:
        song=load_song(handoff/record['annotation'])
        features=anchored_features(team,song.midi,song.melody_track,song.duration_beats*song.seconds_per_beat)
        rows.append({'case_id':song.case_id,'composition_id':record['composition_key'],
                     'genre':song.source_style,**features})
    return pd.DataFrame(rows)


def choose_configurations(configurations):
    if not configurations or any(not c['eligible'] for c in configurations):
        raise ValueError('Every validation configuration must complete without technical failures')
    core=[c for c in configurations if c['reranker_weight']==0]
    learned=[c for c in configurations if c['reranker_weight']>0]
    if not core or not learned:raise ValueError('Require both core and learned validation settings')
    return {'core':min(core,key=lambda c:(c['mean_selection_proxy'],c['continuity'])),
            'learned':min(learned,key=lambda c:(c['mean_selection_proxy'],c['reranker_weight'],c['continuity']))}


def context(handoff, source, vinay):
    protocol=json.loads(PROTOCOL.read_text())
    records=checked_records(handoff)
    audit=json.loads((handoff/'handoff_audit.json').read_text())
    if audit['source_revision']!=FINAL_SMIT_REVISION:raise ValueError('Use the refrozen latest corpus')
    groups=split_records(records,protocol)
    team=load_vinay(vinay,expected_revision=CORRECTED_VINAY_REVISION)
    baselines=load_baselines(source)
    # Bind the original pinned freeze, not just a copied generated handoff.
    freeze=json.loads((source/'data/manifest_frozen.json').read_text())
    if sha(source/'data/excerpt_manifest.csv')!=freeze['manifest_sha256'] or audit['manifest_sha256']!=freeze['manifest_sha256']:
        raise ValueError('Source freeze no longer matches the corpus handoff')
    return protocol,groups,team,baselines


def condition_settings(condition, selection):
    core=selection['core'];learned=selection['learned']
    continuity=core['continuity'];beta=0
    if condition=='no_continuity':continuity=0
    elif condition=='learned':beta=learned['reranker_weight']
    elif condition=='development_selected':continuity=learned['continuity'];beta=learned['reranker_weight']
    return continuity,beta


def generate(handoff, records, root, source, baselines, team, model, references, protocol, selection):
    b0,b1,palettes=baselines
    rows,audits,failures,cache=[],[],[],{}
    for record in records:
        song=load_song(handoff/record['annotation']);target='jazz' if song.source_style=='rock' else 'rock'
        for condition in COMPARISON_METHODS:
            try:
                continuity,beta=condition_settings(condition,selection)
                output=root/'outputs'/song.case_id/(condition+'.mid');output.parent.mkdir(parents=True,exist_ok=True)
                metadata={};trace={};start=time.perf_counter()
                if condition in ('instrument_only','fixed'):
                    raw=root/'raw_baselines'/song.case_id/(condition+'.mid');raw.parent.mkdir(parents=True,exist_ok=True)
                    if condition=='instrument_only':
                        trace['roles']=b0.make_b0(song.midi_path,raw,b0.PALETTES[target],song.melody_track)
                        problems=b0.verify(song.midi_path,raw,b0.PALETTES[target],song.melody_track)
                    else:
                        annotation=json.loads(song.annotation_path.read_text())
                        trace['template_id']=b1.make_b1(song.midi_path,annotation,target,raw,palettes)
                        problems=b1.verify(song.midi_path,raw,annotation,target,palettes)
                    if problems:raise ValueError('Upstream baseline verification: '+repr(problems))
                    metadata=normalize_baseline(song,raw,output,condition)
                    melody_index=song.melody_track if condition=='instrument_only' else 0
                    released=source/('b0' if condition=='instrument_only' else 'b1')/f'{song.case_id}_{"B0" if condition=="instrument_only" else "B1"}_to_{target}.mid'
                    metadata['released_export_available']=released.exists()
                    if released.exists():
                        metadata['released_export_note_events_match']=all_note_events(released)==all_note_events(raw)
                else:
                    method='no_continuity' if condition=='no_continuity' else 'adaptive'
                    scorer=LearnedPenalty(team,model,beta,cache) if beta else None
                    midi,trace=arrange(song,target,method,Weights(protocol['style_weight'],continuity),candidate_scorer=scorer)
                    write_midi(midi,output,song.duration_beats,song.phrases);melody_index=0
                elapsed=time.perf_counter()-start
                metrics,_=output_metrics(song,output,melody_index,team,references)
                raw_audit=audit_case(song.annotation_path,root/'outputs',methods=(condition,))[0];audits.append(raw_audit)
                method=condition if condition in ('instrument_only','fixed','no_continuity') else 'adaptive'
                passed=valid(metrics['metrics'],method) and raw_audit['technical_pass']
                rows.append({'case_id':song.case_id,'split':song.split,'source_style':song.source_style,
                             'target_style':target,'condition':condition,'continuity':continuity,'reranker_weight':beta,
                             'melody_track_index':melody_index,'technical_pass':passed,
                             'output':output.relative_to(root).as_posix(),'output_sha256':sha(output),
                             'transform_seconds':elapsed,'trace':trace,'baseline_metadata':metadata,
                             'strata':strata(song,references),**metrics})
            except Exception as exc:
                failures.append({'case_id':song.case_id,'condition':condition,'error':f'{type(exc).__name__}: {exc}'})
        print(f'{song.split}: {song.case_id} complete',flush=True)
    return {'planned_conditions':len(records)*len(COMPARISON_METHODS),'runs':rows,'raw_midi_audit':audits,'failures':failures}


def validate_denominator(report):
    n=report['planned_conditions']
    if report['failures'] or len(report['runs'])!=n or len(report['raw_midi_audit'])!=n or not all(
            r['technical_pass'] for r in report['runs']+report['raw_midi_audit']):
        raise ValueError('Incomplete or technically failing comparison; inspect recorded failures')


def freeze(handoff, source, vinay, root):
    if root.exists() and any(root.iterdir()):raise ValueError('Use a new empty final-study directory')
    protocol,groups,team,baselines=context(handoff,source,vinay)
    root.mkdir(parents=True)
    dump(root/'protocol.json',protocol)
    train=frame_for(handoff,groups['train'],team,'train')
    validation=frame_for(handoff,groups['val'],team,'val')
    train.to_csv(root/'training_features.csv',index=False);validation.to_csv(root/'validation_features.csv',index=False)
    models=team.classifier.create_models();fitted={};scores={}
    for name,model in models.items():
        fitted[name]=clone(model).fit(train[team.classifier.FEATURE_NAMES],train['genre'])
        predictions=fitted[name].predict(validation[team.classifier.FEATURE_NAMES])
        scores[name]={'macro_f1':float(f1_score(validation['genre'],predictions,labels=['jazz','rock'],average='macro',zero_division=0)),
                      'validation_predictions':[{'case_id':r['case_id'],'genre':r['genre'],'prediction':str(p)}
                                                for r,p in zip(validation.to_dict('records'),predictions)]}
    best=min(scores,key=lambda name:(-scores[name]['macro_f1'],name!='logistic_regression',name));model=fitted[best]
    joblib.dump(model,root/'final_model.joblib')
    dump(root/'classifier_selection.json',{'models':scores,'selected_model':best,'fitting_cases':train['case_id'].tolist(),
                                         'selection_cases':validation['case_id'].tolist(),'test_data_used':False})
    references=make_references(handoff,groups['train'],team,protocol);dump(root/'references.json',references)
    configs=[];failures=[];grid_rows=[];cache={}
    for continuity in protocol['continuity_grid']:
        for beta in protocol['reranker_weight_grid']:
            values=[]
            for record in groups['val']:
                try:
                    song=load_song(handoff/record['annotation']);target='rock' if song.source_style=='jazz' else 'jazz'
                    path=root/'sensitivity'/f'c{continuity:g}_b{beta:g}'/'outputs'/song.case_id/'adaptive.mid'
                    scorer=LearnedPenalty(team,model,beta,cache) if beta else None
                    midi,trace=arrange(song,target,weights=Weights(protocol['style_weight'],continuity),candidate_scorer=scorer)
                    write_midi(midi,path,song.duration_beats,song.phrases)
                    metrics,_=output_metrics(song,path,0,team,references)
                    raw=audit_case(song.annotation_path,path.parents[1],methods=('adaptive',))[0]
                    row={'case_id':song.case_id,'split':'val','continuity':continuity,'reranker_weight':beta,
                         'technical_pass':valid(metrics['metrics'],'adaptive'),'raw_audit':raw,**metrics}
                    values.append(row)
                except Exception as exc:failures.append({'case_id':record['case_id'],'continuity':continuity,'beta':beta,'error':str(exc)})
            configs.append({'continuity':continuity,'reranker_weight':beta,**summarize_grid(values,len(groups['val']))})
            grid_rows.extend(values)
    dump(root/'validation_grid.json',{'configurations':configs,'rows':grid_rows,'failures':failures})
    pd.DataFrame(configs).to_csv(root/'validation_grid_summary.csv',index=False)
    if failures:raise ValueError('Validation sensitivity failures recorded')
    selection=choose_configurations(configs)
    report=generate(handoff,groups['val'],root/'validation_comparison',source,baselines,team,model,references,protocol,selection)
    dump(root/'validation_comparison/results.json',report);validate_denominator(report)
    frozen={'frozen_at_utc':datetime.now(timezone.utc).isoformat(),'selected_configurations':selection,
            'primary_method':'adaptive','test_outcomes_used_for_selection':False,
            'source_revision':FINAL_SMIT_REVISION,'vinay_revision':team.revision,'vinay_file_sha256':team.hashes,
            'baseline_file_sha256':{name:sha(source/name) for name in BASELINE_BLOBS},
            'handoff_audit_sha256':sha(handoff/'handoff_audit.json'),'code_sha256':implementation_hashes(),
            'fitting_cases':[r['case_id'] for r in groups['train']],
            'validation_cases':[r['case_id'] for r in groups['val']],
            'primary_test_cases':[r['case_id'] for r in groups['primary_test']],
            'supplementary_test_cases':[r['case_id'] for r in groups['test']],
            'frozen_file_sha256':{name:sha(root/name) for name in ['protocol.json','final_model.joblib','classifier_selection.json',
                'references.json','training_features.csv','validation_features.csv','validation_grid.json',
                'validation_comparison/results.json']}}
    dump(root/'frozen_configuration.json',frozen)
    print('Frozen before final generation:',json.dumps(selection),flush=True)
    return frozen


def verify_frozen(root, handoff):
    frozen=json.loads((root/'frozen_configuration.json').read_text())
    if frozen['code_sha256']!=implementation_hashes() or frozen['handoff_audit_sha256']!=sha(handoff/'handoff_audit.json'):
        raise ValueError('Code or corpus changed after freezing')
    for name,digest in frozen['frozen_file_sha256'].items():
        if sha(inside(root,name))!=digest:raise ValueError('Frozen artifact changed: '+name)
    if frozen['test_outcomes_used_for_selection'] is not False:raise ValueError('Selection protocol is invalid')
    return frozen


def summaries(report, groups):
    results=[]
    for label,cases in [('primary_unexposed_15',groups['primary_test']),('supplementary_original_20',groups['test'])]:
        ids={r['case_id'] for r in cases}
        for condition in COMPARISON_METHODS:
            for direction in ('both','jazz_to_rock','rock_to_jazz'):
                planned=[r for r in cases if direction=='both' or r['source_style']+'_to_'+('rock' if r['source_style']=='jazz' else 'jazz')==direction]
                rows=[r for r in report['runs'] if r['case_id'] in ids and r['condition']==condition and (direction=='both' or r['source_style']+'_to_'+r['target_style']==direction)]
                results.append({'subset':label,'condition':condition,'direction':direction,'planned_compositions':len(planned),
                    'completed':len(rows),'technical_passes':sum(r['technical_pass'] for r in rows),
                    'mean_transform_seconds':float(np.mean([r['transform_seconds'] for r in rows])) if rows else None,
                    'mean_target_reference_distance':float(np.mean([r['target_reference_distance'] for r in rows])) if rows else None,
                    'mean_texture_change':float(np.mean([r['boundary']['mean_phrase_texture_change_notes_per_bar'] for r in rows])) if rows else None,
                    'mean_boundary_bass_jump':float(np.mean([r['boundary']['mean_boundary_bass_jump_semitones'] for r in rows])) if rows else None})
    return results


def evaluate(handoff,source,vinay,root):
    frozen=verify_frozen(root,handoff)
    protocol,groups,team,baselines=context(handoff,source,vinay)
    if team.hashes!=frozen['vinay_file_sha256'] or {name:sha(source/name) for name in BASELINE_BLOBS}!=frozen['baseline_file_sha256']:
        raise ValueError('Teammate implementation changed after freezing')
    destination=root/'final_test'
    if destination.exists():raise ValueError('Final test run already exists; results are immutable')
    destination.mkdir()
    # Verification precedes deserialization of this locally trained artifact.
    model=joblib.load(root/'final_model.joblib');references=json.loads((root/'references.json').read_text())
    dump(destination/'run_started.json',{'started_at_utc':datetime.now(timezone.utc).isoformat(),
                                       'frozen_configuration_sha256':sha(root/'frozen_configuration.json')})
    report=generate(handoff,groups['test'],destination,source,baselines,team,model,references,protocol,frozen['selected_configurations'])
    report.update({'scope':'Frozen final comparison; 15 primary unexposed cases and overlapping 20-case supplementary set',
                   'frozen_configuration_sha256':sha(root/'frozen_configuration.json'),
                   'primary_test_cases':frozen['primary_test_cases'],'supplementary_test_cases':frozen['supplementary_test_cases'],
                   'annotation_policy':protocol['annotation_policy'],'listener_responses_collected':0,
                   'quality_claim':protocol['quality_claim'],'summary':summaries(report,groups),
                   'runtime':{'python':platform.python_version(),'platform':platform.platform()}})
    dump(destination/'results.json',report)
    pd.DataFrame(report['summary']).to_csv(destination/'summary.csv',index=False)
    validate_denominator(report)
    test=frame_for(handoff,groups['test'],team,'test');predictions=model.predict(test[team.classifier.FEATURE_NAMES])
    classifier=[]
    for label,records in [('primary_unexposed_15',groups['primary_test']),('supplementary_original_20',groups['test'])]:
        ids={r['case_id'] for r in records};keep=test['case_id'].isin(ids).to_numpy()
        classifier.append({'subset':label,'compositions':int(keep.sum()),'macro_f1':float(f1_score(test.loc[keep,'genre'],predictions[keep],labels=['jazz','rock'],average='macro',zero_division=0)),
                           'confusion_matrix_labels':['jazz','rock'],'confusion_matrix':confusion_matrix(test.loc[keep,'genre'],predictions[keep],labels=['jazz','rock']).tolist()})
    dump(destination/'classifier_test.json',{'interpretation':'Source folder-label classification; not independent perceptual transfer evidence',
        'results':classifier,'predictions':[{'case_id':r['case_id'],'source_label':r['genre'],'prediction':str(p)} for r,p in zip(test.to_dict('records'),predictions)]})
    print(f'Final comparison: {len(report["runs"])}/{report["planned_conditions"]}; all exact raw audits pass',flush=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['freeze','evaluate'])
    for name in ('handoff','source-root','vinay-root','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();function=freeze if args.stage=='freeze' else evaluate
    function(args.handoff.resolve(),args.source_root.resolve(),args.vinay_root.resolve(),args.output.resolve())


if __name__=='__main__':main()
