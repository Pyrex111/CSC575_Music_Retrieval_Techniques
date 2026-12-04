"""Render final B0/B1/core-M audio and prepare a proposed blinded listening kit.

The proposed excerpt subset is fixed by case ID before final outcomes. Participant
slots are a schedule, never a claim of recruitment or completed ratings.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

from workstreams.taimoor.final_study import verify_frozen, validate_denominator
from workstreams.taimoor.team_handoff import dump, sha


def pinned_module(checkout,revision,path,name):
    head=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD'],text=True).strip()
    expected=subprocess.check_output(['git','-C',str(checkout),'show',revision+':'+path])
    file=checkout/path
    if head!=revision or file.read_bytes()!=expected:raise ValueError('Pinned teammate module changed: '+path)
    spec=importlib.util.spec_from_file_location(name,file);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def participant_page(trials,questionnaire):
    participant=str(trials.iloc[0]['participant_id'])
    page=['<!doctype html><html lang="en"><meta charset="utf-8"><title>CSC575 listening</title>',
          '<style>body{font:17px system-ui;max-width:850px;margin:35px auto;padding:0 20px;color:#172b42}section{padding:20px 0;border-top:1px solid #cdd7e0}audio{width:min(100%,580px)}label{display:block;margin:12px 0}select{font:inherit;margin:0 8px}p{line-height:1.5}button{font:inherit;padding:12px;margin:16px 0}</style>',
          f'<h1>Listening evaluation · {participant}</h1>',
          '<p>Listen to each source first, then each version. Rate target-style fit, source recognizability and musical coherence from 1 (very poor) to 5 (excellent). Keep playback volume fixed. Leave unheard clips blank. Download your response CSV when finished.</p>',
          '<p>This proposed schedule uses automatically estimated chord/phrase annotations. Your ratings should reflect what you hear. Participation slots do not represent responses already collected.</p>']
    records=[]
    for group,rows in trials.groupby('group_id',sort=False):
        page.append(f'<section><h2>Excerpt · target {html.escape(str(rows.iloc[0]["target_genre"]).title())}</h2>')
        source=html.escape(str(rows.iloc[0]['source_audio_path']))
        page.append(f'<p>Source</p><audio controls preload="none" src="{source}"></audio>')
        for _,row in rows.iterrows():
            trial=str(row['trial_id']);records.append({'participant_id':participant,'trial_id':trial})
            page.append(f'<h3>Version {int(row["presentation_position"])}</h3><audio controls preload="none" src="{html.escape(str(row["audio_path"]))}"></audio>')
            for question in questionnaire['questions']:
                name=question['id'];options=''.join(f'<option value="{i}">{i}</option>' for i in range(1,6))
                page.append(f'<label>{html.escape(question["question"])} <select data-trial="{trial}" data-question="{name}"><option value=""></option>{options}</select></label>')
        page.append('</section>')
    page.append('<button id="download">Download my response CSV</button>')
    page.append('<script>const participant='+json.dumps(participant)+';const records='+json.dumps(records)+';'+'''
const keys=['style_fit','source_recognizability','musical_coherence'];
for(const s of document.querySelectorAll('select')){const k=participant+':'+s.dataset.trial+':'+s.dataset.question;s.value=localStorage.getItem(k)||'';s.onchange=()=>localStorage.setItem(k,s.value);}
document.getElementById('download').onclick=()=>{const lines=[['participant_id','trial_id',...keys].join(',')];for(const r of records){lines.push([r.participant_id,r.trial_id,...keys.map(k=>document.querySelector('select[data-trial="'+r.trial_id+'"][data-question="'+k+'"]').value)].join(','));}const u=URL.createObjectURL(new Blob([lines.join('\\n')+'\\n'],{type:'text/csv'}));const a=document.createElement('a');a.href=u;a.download=participant+'_responses.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);};
</script></html>''')
    return '\n'.join(page)


def render(study,handoff,abdullah,vinay,soundfont,output,fluidsynth):
    frozen=verify_frozen(study,handoff)
    report=json.loads((study/'final_test/results.json').read_text());validate_denominator(report)
    plan=json.loads((study/'proposed_listening_plan.json').read_text())
    if not set(plan['case_ids']).issubset(frozen['primary_test_cases']):raise ValueError('Listening subset escapes primary test')
    renderer=pinned_module(abdullah,'a80b8689bbff5bb991642e39487d5513758983d0','workstreams/abdullah/render.py','final_abdullah_renderer')
    listening=pinned_module(vinay,'0bf80a0e43871e597078fe3c742d23d9a2284a30','workstreams/vinay/listening_evaluation.py','final_vinay_listening')
    if output.exists() and any(output.iterdir()):raise ValueError('Use a new empty final audio directory')
    output.mkdir(parents=True)
    tasks=[];names={}
    for case in frozen['supplementary_test_cases']:
        for condition in ('source','instrument_only','fixed','adaptive'):
            identifier=hashlib.sha256(('575audio:'+case+':'+condition).encode()).hexdigest()[:16]
            names[case,condition]=identifier
            if condition=='source':path=handoff/'prepared'/(case+'.mid')
            else:
                row=next(r for r in report['runs'] if r['case_id']==case and r['condition']==condition)
                path=study/'final_test'/row['output']
                if sha(path)!=row['output_sha256']:raise ValueError('Final output changed before rendering')
            tasks.append((case,condition,identifier,path))
    def one(task):
        case,condition,identifier,path=task
        wav=output/'wav'/(identifier+'.wav');mp3=output/'all_audio'/(identifier+'.mp3');mp3.parent.mkdir(exist_ok=True)
        result=renderer.render_midi(path,wav,soundfont,fluidsynth=fluidsynth)
        subprocess.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-i',str(wav),'-codec:a','libmp3lame','-b:a','128k','-map_metadata','-1',str(mp3)],check=True)
        lufs,peak=renderer.measure_loudness(mp3,'ffmpeg')
        if peak>-2:raise ValueError('MP3 listening copy exceeds peak ceiling')
        return {'case_id':case,'condition':condition,'identifier':identifier,'midi_sha256':sha(path),
                'wav_sha256':sha(wav),'mp3_sha256':sha(mp3),'mp3_lufs':lufs,'mp3_peak_dbtp':peak,
                **json.loads(json.dumps(asdict(result),default=str))}
    clips=[];failures=[]
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures={executor.submit(one,task):task for task in tasks}
        for future in as_completed(futures):
            try:clips.append(future.result());print(f'Final audio {len(clips)}/{len(tasks)}',flush=True)
            except Exception as exc:failures.append({'case_id':futures[future][0],'condition':futures[future][1],'error':str(exc)})
    matched=all(len({r['audio']['frames'] for r in clips if r['case_id']==case})==1 for case in frozen['supplementary_test_cases'])
    validation={'planned_clips':80,'completed_clips':len(clips),'matched_frames':matched,'failures':failures,
                'frozen_configuration_sha256':sha(study/'frozen_configuration.json'),
                'soundfont_sha256':sha(soundfont),'renderer_revision':'a80b8689bbff5bb991642e39487d5513758983d0',
                'runner_sha256':sha(Path(__file__)),'participant_responses_collected':0,
                'clips':sorted(clips,key=lambda r:(r['case_id'],r['condition']))}
    dump(output/'audio_validation.json',validation)
    if failures or len(clips)!=80 or not matched:raise ValueError('Final audio failures recorded')
    public=output/'public_kit';(public/'audio').mkdir(parents=True)
    manifest=[]
    for case in plan['case_ids']:
        target=next(r['target_style'] for r in report['runs'] if r['case_id']==case)
        for condition,method in [('instrument_only','B0'),('fixed','B1'),('adaptive','M')]:
            manifest.append({'composition_id':case,'target_genre':target,'method':method,
                             'audio_path':'audio/'+names[case,condition]+'.mp3',
                             'source_audio_path':'audio/'+names[case,'source']+'.mp3'})
        for condition in ('source','instrument_only','fixed','adaptive'):
            name=names[case,condition]+'.mp3';shutil.copyfile(output/'all_audio'/name,public/'audio'/name)
    frame=pd.DataFrame(manifest);frame.to_csv(output/'private_listening_manifest.csv',index=False)
    trials,key,responses=listening.create_listening_trials(frame,participant_count=12,seed=42)
    balance=listening.validate_trial_balance(trials,key);questionnaire=listening.create_questionnaire()
    listening.save_listening_study(trials,key,responses,questionnaire,balance,output/'private_schedule',42,12)
    trials.to_csv(public/'public_trials.csv',index=False);responses.to_csv(public/'responses_blank.csv',index=False)
    dump(public/'questionnaire.json',questionnaire)
    for participant,group in trials.groupby('participant_id'):
        (public/(participant+'.html')).write_text(participant_page(group,questionnaire),encoding='utf-8')
    links=''.join(f'<li><a href="P{i:03d}.html">Participant P{i:03d}</a></li>' for i in range(1,13))
    (public/'index.html').write_text('<!doctype html><meta charset="utf-8"><h1>CSC575 proposed listening schedule</h1><p>Open your assigned participant page. These are 12 planned slots; no responses are supplied. Share only this public_kit folder.</p><ul>'+links+'</ul>',encoding='utf-8')
    (public/'README.txt').write_text('Proposed B0/B1/core-M listening schedule: six excerpts, three per direction, selected by case ID before outcomes.\n12 planned participant slots; actual recruitment and excerpt approval remain to be coordinated.\nOpen index.html, use the assigned participant page, listen and download the response CSV.\nRatings start blank. Target genre is shown. Keep playback volume fixed and do not rate unheard clips.\nOnly share this public_kit folder; method keys and technical results remain private.\n',encoding='utf-8')
    dump(output/'listening_preparation.json',{'status':plan['status'],'participant_slots':12,'actual_responses':0,
                                           'compositions':6,'trials_per_participant':18,'planned_trial_rows':len(trials),
                                           'balance_validated':True,'public_audio_files':24,'case_ids':plan['case_ids']})
    print('Final audio complete: 80 clips; proposed blinded kit ready; 0 responses',flush=True)
    return validation


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('study','handoff','abdullah-root','vinay-root','soundfont','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--fluidsynth',default='fluidsynth');a=parser.parse_args()
    render(a.study.resolve(),a.handoff.resolve(),a.abdullah_root.resolve(),a.vinay_root.resolve(),a.soundfont.resolve(),a.output.resolve(),a.fluidsynth)


if __name__=='__main__':main()
