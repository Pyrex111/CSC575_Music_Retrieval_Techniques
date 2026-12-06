"""Check the presentation environment, frozen inputs, outputs and demo path."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time


ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output,smoke=False):
    report={'python':platform.python_version(),'platform':platform.platform(),
            'checks':{},'packages':{},'smoke_runs':[],
            'presentation_machine_verified':False,
            'scope':'Run this command on the actual presentation machine; this record describes its current execution environment'}
    checks=report['checks']
    checks['python_3_11_or_newer']=sys.version_info>=(3,11)
    for name in ['mido','pretty_midi','numpy','pandas','scikit-learn','matplotlib','streamlit','pytest','tabulate']:
        try:report['packages'][name]=version(name)
        except Exception:report['packages'][name]='missing'
    checks['python_dependencies_present']=all(v!='missing' for v in report['packages'].values())
    soundfont=Path(os.environ.get('CSC575_SOUNDFONT',str(ROOT/'assets/soundfonts/TimGM6mb.sf2'))).expanduser()
    if not soundfont.is_file() and 'CSC575_SOUNDFONT' not in os.environ:
        soundfont=Path('/usr/share/sounds/sf2/TimGM6mb.sf2')
    fluidsynth=os.environ.get('CSC575_FLUIDSYNTH','fluidsynth');ffmpeg=os.environ.get('CSC575_FFMPEG','ffmpeg')
    checks['soundfont_available']=soundfont.is_file()
    checks['fluidsynth_available']=shutil.which(fluidsynth) is not None
    checks['ffmpeg_available']=shutil.which(ffmpeg) is not None
    report['renderer_paths']={'soundfont':str(soundfont),'fluidsynth':fluidsynth,'ffmpeg':ffmpeg}
    if soundfont.is_file():report['soundfont_sha256']=sha(soundfont)
    for key,command in [('fluidsynth_version',[fluidsynth,'-V']),('ffmpeg_version',[ffmpeg,'-version'])]:
        if shutil.which(command[0]):report[key]=subprocess.run(command,capture_output=True,text=True).stdout.splitlines()[:7]
    frozen=json.loads((ROOT/'data/manifest_frozen.json').read_text())
    checks['dataset_manifest_hash']=sha(ROOT/'data'/frozen['manifest_file'])==frozen['manifest_sha256']
    checks['all_120_source_file_hashes']=len(frozen['excerpt_sha256'])==120 and all(
        sha(ROOT/'data/excerpts'/name)==digest for name,digest in frozen['excerpt_sha256'].items())
    evidence=ROOT/'results/taimoor_final_20261203'
    expected_soundfont=json.loads((evidence/'audio_validation.json').read_text())['soundfont_sha256']
    checks['locked_soundfont_hash']=soundfont.is_file() and sha(soundfont)==expected_soundfont
    comparison=json.loads((evidence/'comparison_results.json').read_text())
    checks['all_120_final_MIDI_hashes']=len(comparison['runs'])==120 and all(
        sha(evidence/row['output'])==row['output_sha256'] for row in comparison['runs'])
    backend=json.loads((ROOT/'workstreams/abdullah/backend_provenance.json').read_text())
    checks['frozen_core_backend_hashes']=all(sha(ROOT/name)==digest for name,digest in backend['files_sha256'].items())
    try:
        from workstreams.abdullah.presentation import presentation_weights
        report['arranger_weights']=asdict(presentation_weights())
        checks['frozen_core_M_configuration']=report['arranger_weights']=={'style':1,'continuity':.1,'max_states':100000}
    except Exception as exc:
        checks['frozen_core_M_configuration']=False;report['configuration_error']=str(exc)
    if smoke and all(checks.values()):
        from workstreams.abdullah.demo_backend import RendererSettings
        from workstreams.abdullah.workflow import load_example,run_workflow,export_files
        from workstreams.abdullah.presentation import presentation_weights
        for case,target in [('rock_001','jazz'),('jazz_008','rock')]:
            source,annotation=load_example(case);started=time.perf_counter()
            result=run_workflow(source,annotation,melody_track=annotation.metadata['melody_track'],target_style=target,
                settings=RendererSettings(soundfont,fluidsynth,ffmpeg),weights=presentation_weights())
            folder=output.parent/'smoke'/case;folder.mkdir(parents=True,exist_ok=True)
            for name,data in export_files(result).items():(folder/name).write_bytes(data)
            report['smoke_runs'].append({'case_id':case,'target_style':target,'status':result.report['status'],
                'weights':result.report['configuration']['weights'],'raw_audit_pass':result.report['validation']['raw_midi_audit']['technical_pass'],
                'elapsed_seconds':time.perf_counter()-started,'transformed_sha256':result.transformed.sha256})
        checks['two_direction_smoke_passes']=len(report['smoke_runs'])==2 and all(r['raw_audit_pass'] for r in report['smoke_runs'])
    report['passed']=all(checks.values())
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(report,indent=2)+'\n')
    for key,value in checks.items():print(('PASS ' if value else 'FAIL ')+key)
    print('Saved:',output)
    if not report['passed']:raise SystemExit(1)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke',action='store_true',help='Generate, audit and render both bundled examples')
    parser.add_argument('--output',type=Path,default=Path('results/local/presentation_preflight.json'))
    args=parser.parse_args();run(args.output.resolve(),args.smoke)


if __name__=='__main__':main()
