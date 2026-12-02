"""Render a complete six-condition development kit with Abdullah's current renderer.

Method labels are concealed in the public kit. The key stays outside that folder.
No listener responses are generated, inferred or counted by this command.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import asdict
import hashlib
import html
import importlib.util
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys

from workstreams.taimoor.advanced_study import COMPARISON_METHODS
from workstreams.taimoor.team_handoff import dump, sha


ABDULLAH_REVISION = 'fb3ce6f0aa8aae2074a89d639271f345079cb519'
RENDER_BLOB = 'd22c66ed3e05246880c7fbe71b42bafd568a16a9'


def load_renderer(checkout):
    actual = subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD'], text=True).strip()
    path = checkout/'workstreams/abdullah/render.py'
    data = path.read_bytes()
    blob = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    if actual != ABDULLAH_REVISION or blob != RENDER_BLOB:
        raise ValueError('Renderer must match the pinned unchanged Abdullah implementation')
    spec = importlib.util.spec_from_file_location('csc575_current_abdullah_renderer', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def preflight(root):
    report = json.loads((root/'comparison_results.json').read_text())
    roles = json.loads((root/'development_roles.json').read_text())
    if report['failures'] or report.get('final_evaluation_ready') is not False:
        raise ValueError('Require a complete explicitly development-only comparison')
    if any(r['split'] != 'train' for r in roles['checks']+roles['fitting']):
        raise ValueError('Listening development kit refuses original validation/test cases')
    expected = {r['case_id'] for r in roles['checks']}
    rows = list(csv.DictReader((root/'render_handoff.csv').open(encoding='utf-8')))
    groups = {}
    for row in rows:
        case, condition = row['case_id'], row['condition']
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', case) or case not in expected:
            raise ValueError('Unexpected or unsafe development case')
        group = groups.setdefault(case, {})
        if condition in group:
            raise ValueError('Duplicate case/condition in render handoff')
        if (int(row['sample_rate']),float(row['target_lufs']),float(row['tail_seconds'])) != (44100,-23,.5):
            raise ValueError('Mixed rendering settings in handoff')
        path = (root/row['midi_path']).resolve()
        if sha(path) != row['midi_sha256']:
            raise ValueError('Render handoff MIDI checksum mismatch')
        if condition != 'source':
            run = [r for r in report['runs'] if r['case_id']==case and r['condition']==condition]
            audit = [r for r in report['raw_midi_audit'] if r['case_id']==case and r['method']==condition]
            if len(run)!=1 or len(audit)!=1 or not run[0]['technical_pass'] or not audit[0]['technical_pass']:
                raise ValueError('Missing or failing technical comparison')
            if run[0]['output_sha256'] != sha(path) or audit[0]['output_sha256'] != sha(path):
                raise ValueError('Render input no longer matches its comparison and raw audit')
        else:
            record = next(r for r in roles['checks'] if r['case_id']==case)
            if sha(path) != record['prepared_sha256']:
                raise ValueError('Source no longer matches its frozen development role')
        group[condition] = (row,path)
    if set(groups)!=expected or any(set(group)!={'source',*COMPARISON_METHODS} for group in groups.values()):
        raise ValueError('Require every source and all six methods for every planned composition')
    return report, groups


def render(root, checkout, soundfont, output, fluidsynth='fluidsynth', ffmpeg='ffmpeg', workers=2):
    report, groups = preflight(root)
    renderer = load_renderer(checkout)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Use a new empty listening directory')
    if not soundfont.is_file() or workers not in (1,2):
        raise ValueError('Provide a SoundFont and one or two rendering workers')
    output.mkdir(parents=True)
    public = output/'public_kit'
    (public/'audio').mkdir(parents=True)
    randomizer = random.Random(5751201)
    tasks, key, ratings, display = [], [], [], []
    for index, (case, group) in enumerate(sorted(groups.items()), 1):
        label = f'Excerpt_{index:02d}'
        source_row, source = group['source']
        tasks.append((label,'source',source_row,source))
        versions = randomizer.sample(list(COMPARISON_METHODS),len(COMPARISON_METHODS))
        for version, condition in zip('ABCDEF',versions):
            row,path = group[condition]
            tasks.append((label,version,row,path))
            target = next(r['target_style'] for r in report['runs'] if r['case_id']==case)
            key.append(dict(excerpt_id=label,version=version,case_id=case,condition=condition,target_style=target))
            ratings.append(dict(listener_id='',excerpt_id=label,version=version,heard_genre='',
                                melody_recognizability_1_to_5='',musical_coherence_1_to_5='',observation=''))
        display.append(label)
    def one(task):
        label, version, row, midi = task
        wav = output/'wav'/f'{label}_{version}.wav'
        mp3 = public/'audio'/f'{label}_{version}.mp3'
        result = renderer.render_midi(midi,wav,soundfont,fluidsynth=fluidsynth,ffmpeg=ffmpeg)
        subprocess.run([ffmpeg,'-hide_banner','-nostdin','-loglevel','error','-i',str(wav),
                        '-codec:a','libmp3lame','-b:a','128k','-map_metadata','-1',str(mp3)], check=True)
        lufs, peak = renderer.measure_loudness(mp3,ffmpeg)
        values = json.loads(json.dumps(asdict(result),default=str))
        values.update(excerpt_id=label,version=version,case_id=row['case_id'],condition=row['condition'],
                      midi_sha256=sha(midi),wav_sha256=sha(wav),mp3_sha256=sha(mp3),
                      mp3=mp3.relative_to(public).as_posix(),mp3_lufs=lufs,mp3_true_peak_dbtp=peak)
        if not all(math.isfinite(x) for x in (lufs,peak)) or peak > renderer.TRUE_PEAK_CEILING_DBTP:
            raise ValueError('Compressed listening copy exceeds finite-loudness/peak controls')
        return values
    clips, failures = [], []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(one,task):task for task in tasks}
        for future in as_completed(futures):
            task = futures[future]
            try:
                clips.append(future.result())
                print(f'Rendered {len(clips)}/{len(tasks)}: {task[0]} {task[1]}',flush=True)
            except Exception as exc:
                failures.append(dict(excerpt_id=task[0],version=task[1],error=f'{type(exc).__name__}: {exc}'))
    durations_equal = all(len({r['audio']['frames'] for r in clips if r['excerpt_id']==label})==1 for label in display)
    complete = len(clips)==len(tasks) and not failures and durations_equal
    validation = dict(scope='Internal training-pool development listening materials; no responses collected',
                      renderer_revision=ABDULLAH_REVISION,renderer_blob=RENDER_BLOB,
                      soundfont_sha256=sha(soundfont),sample_rate_hz=44100,
                      target_lufs=-23,tail_seconds=.5,seed=5751201,
                      fluidsynth_version=subprocess.run([fluidsynth,'-V'],capture_output=True,text=True).stdout,
                      ffmpeg_version=subprocess.run([ffmpeg,'-version'],capture_output=True,text=True).stdout.splitlines()[0],
                      input_comparison_sha256=sha(root/'comparison_results.json'),
                      render_handoff_sha256=sha(root/'render_handoff.csv'),runner_sha256=sha(Path(__file__)),
                      planned_clips=len(tasks),completed_clips=len(clips),
                      matched_wav_frame_counts=durations_equal,complete=complete,
                      listener_responses_collected=0,final_evaluation_ready=False,
                      clips=sorted(clips,key=lambda r:(r['excerpt_id'],r['version'])),failures=failures)
    dump(output/'audio_validation.json',validation)
    if not complete:
        raise SystemExit('Incomplete rendering recorded; public listening kit not published')
    for path, rows in [(output/'private_method_key.csv',key),(public/'ratings_blank.csv',ratings)]:
        with path.open('w',newline='',encoding='utf-8') as handle:
            writer=csv.DictWriter(handle,fieldnames=list(rows[0]),lineterminator='\n')
            writer.writeheader();writer.writerows(rows)
    instructions = '''# Development listening comparison — no responses collected

These ten excerpts belong to the original training pool and have provisional
annotations. This kit supports internal feedback, not a final held-out study.
Use the same headphones, volume and playback settings for all clips. Play each
source first, then the six anonymous versions A–F. In ratings_blank.csv, record:

- Heard genre: Jazz, Rock, Other or Unsure. Unsure is a valid answer.
- Melody recognizability: 1 (unrecognizable) to 5 (clearly recognizable).
- Musical coherence: 1 (very incoherent) to 5 (very coherent).
- A concrete observation, with a timestamp where useful.

Use your own listener ID and record only clips you actually heard. Leave ratings
blank until listening. Do not infer preference from technical scores. Internal
developer feedback must be labelled internal. No human ratings are supplied.

Method assignments vary by excerpt. The method key is outside this public folder.
Do not share it with listeners. The kit uses Abdullah's unchanged renderer, one
SoundFont, 44.1 kHz stereo PCM16 WAV masters, a −23 LUFS target, a −2 dBTP ceiling
and a 0.5-second release tail. Peak-limited files may be quieter. MP3 files are
portable listening copies, not loudness measurement masters.

This six-version internal diagnostic extends the project's three-method listening
design; it is not the final balanced participant schedule or its results.
'''
    (public/'README.md').write_text(instructions,encoding='utf-8')
    page=['<!doctype html><html lang="en"><meta charset="utf-8"><title>CSC575 development listening</title>',
          '<style>body{font:17px system-ui;max-width:850px;margin:40px auto;padding:0 20px;color:#182333}section{border-top:1px solid #ccd5df;padding:20px 0}audio{width:min(100%,550px)}label{display:block;margin:14px 0 4px}p{line-height:1.5}</style>',
          '<h1>Development listening comparison</h1><p>Play the source, then versions A–F. Read <a href="README.md">the instructions</a> and record your own observations in <a href="ratings_blank.csv">the blank rating form</a>. Choose “Unsure” for genre when appropriate.</p>',
          '<p>Internal development examples with provisional annotations. No listener responses or final quality conclusions are claimed.</p>']
    for label in display:
        page.append(f'<section><h2>{html.escape(label.replace("_"," "))}</h2>')
        for version in ('source',*'ABCDEF'):
            page.append(f'<label>{version.title()}</label><audio controls preload="none" src="audio/{label}_{version}.mp3"></audio>')
        page.append('</section>')
    page.append('</html>')
    (public/'index.html').write_text('\n'.join(page),encoding='utf-8')
    print(f'Complete development listening kit: {len(clips)} clips; 0 listener responses claimed',flush=True)
    return validation


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('comparison','abdullah-root','soundfont','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--fluidsynth',default='fluidsynth')
    parser.add_argument('--ffmpeg',default='ffmpeg')
    parser.add_argument('--workers',type=int,choices=(1,2),default=2)
    args=parser.parse_args()
    render(args.comparison.resolve(),args.abdullah_root.resolve(),args.soundfont.resolve(),
           args.output.resolve(),args.fluidsynth,args.ffmpeg,args.workers)


if __name__=='__main__':
    main()
