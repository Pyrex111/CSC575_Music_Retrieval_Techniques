"""Criterion-based objective scores for the fixed final MIDI/audio evidence.

The five-point display is an explicit descriptive rubric. It does not estimate
listener preferences, perceived recognizability or perceived musical coherence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

from workstreams.taimoor.independent_audit import audit_case, parse, selected_track


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def descriptor_score(distance):
    if not math.isfinite(distance) or distance < 0:
        raise ValueError('Descriptor distance must be finite and nonnegative')
    for boundary,score in [(.5,5),(1,4),(1.5,3),(2,2)]:
        if distance<=boundary:return score
    return 1


def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)


def evaluate(evidence,output):
    if output.exists() and any(output.iterdir()):raise ValueError('Use a new empty score directory')
    report_path=evidence/'comparison_results.json'
    manifest=json.loads((evidence/'evidence_manifest.json').read_text())
    if sha(report_path)!=manifest['files']['comparison_results.json']:
        raise ValueError('Final results no longer match the published evidence')
    report=json.loads(report_path.read_text());audio=json.loads((evidence/'audio_validation.json').read_text())
    if report['failures'] or audio['failures'] or len(report['runs'])!=120:
        raise ValueError('Require a complete final study')
    primary=set(report['primary_test_cases']);rows=[];audits=[]
    for run in report['runs']:
        case=run['case_id'];condition=run['condition'];path=evidence/run['output']
        if sha(path)!=run['output_sha256']:raise ValueError('Output changed: '+str(path))
        audit=audit_case(evidence/'prepared'/f'{case}.json',evidence/'outputs',methods=(condition,))[0]
        audits.append(audit)
        if not audit['technical_pass']:raise ValueError('Fresh raw-MIDI audit failed')
        raw=parse(path);index=run['melody_track_index'];melody_id=selected_track(raw,index)
        pitched=sum(t!=melody_id and channel!=9 for t,channel,*_ in raw['notes'])
        violations=audit['chord_membership_violations']
        if not 0<=violations<=pitched:raise ValueError('Invalid harmony denominator')
        harmony_fraction=(pitched-violations)/pitched if pitched else None
        structure=[audit['duration_preserved'],audit['tempo_preserved'],audit['metre_preserved'],
                   audit['markers_preserved'],audit['unmatched_note_events']==0 and audit['bounds_violations']==0]
        matching=[r for r in audio['clips'] if r['case_id']==case and r['condition']==condition]
        audio_score=None
        if matching:
            if len(matching)!=1 or matching[0]['midi_sha256']!=sha(path):raise ValueError('Audio/MIDI identity mismatch')
            clip=matching[0]
            checks=[clip['audio']['finite_samples'],clip['audio']['clipped_samples']==0,
                    clip['audio']['sample_rate_hz']==44100 and clip['audio']['channels']==2,
                    clip['output_true_peak_dbtp']<=-2,clip['loudness_matched']]
            audio_score=sum(bool(x) for x in checks)
        rows.append({'case_id':case,'condition':condition,'target_style':run['target_style'],
                     'primary_unexposed':case in primary,
                     'melody_fidelity_score':5 if audit['melody_event_differences']==0 else 1,
                     'structural_validity_score':sum(bool(x) for x in structure),
                     'target_descriptor_agreement_score':descriptor_score(run['target_reference_distance']),
                     'harmony_map_agreement_score':round(1+4*harmony_fraction,4) if harmony_fraction is not None else None,
                     'rendering_validity_score':audio_score,
                     'target_reference_distance':run['target_reference_distance'],
                     'pitched_accompaniment_notes':pitched,'harmony_map_violations':violations,
                     'mean_boundary_bass_jump_semitones':run['boundary']['mean_boundary_bass_jump_semitones'],
                     'mean_phrase_texture_change_notes_per_bar':run['boundary']['mean_phrase_texture_change_notes_per_bar']})
    fields=['melody_fidelity_score','structural_validity_score','target_descriptor_agreement_score',
            'harmony_map_agreement_score','rendering_validity_score']
    summary=[]
    for subset in ['primary_unexposed_15','supplementary_original_20']:
        for condition in dict.fromkeys(r['condition'] for r in rows):
            group=[r for r in rows if r['condition']==condition and (subset!='primary_unexposed_15' or r['primary_unexposed'])]
            summary.append({'subset':subset,'condition':condition,'compositions':len(group),
                            **{field:round(mean(r[field] for r in group if r[field] is not None),3)
                               if any(r[field] is not None for r in group) else None for field in fields}})
    output.mkdir(parents=True)
    write_csv(output/'per_composition_scores.csv',rows);write_csv(output/'summary_scores.csv',summary)
    protocol={
        'evaluation_type':'Objective symbolic/audio rubric assessment',
        'rubric_scope':'Post hoc descriptive presentation of the frozen results; no model/configuration retuning',
        'melody_fidelity':'5 for exact pitch/onset/end/velocity preservation; 1 otherwise',
        'structural_validity':'One point each for duration, tempo, metre, phrase markers and valid bounded note events',
        'target_descriptor_agreement':'Distance <=0.5:5; <=1:4; <=1.5:3; <=2:2; >2:1. Bins are descriptive, not perceptually calibrated.',
        'harmony_map_agreement':'1 + 4 * fraction of pitched accompaniment notes matching the supplied chord map',
        'rendering_validity':'One point each for finite/nonempty recorded audio, no clipping, format, true-peak ceiling and loudness target',
        'audio_evidence':'Saved per-file rendering measurements from the verified final run; experimental variants without renders remain unscored for audio',
        'interpretation':'Fidelity and map agreement are not perceived recognizability or coherence. B1/M use the chord map by construction; map agreement is not independent musical-quality evidence.',
        'final_result_sha256':sha(report_path),'audio_validation_sha256':sha(evidence/'audio_validation.json'),
        'script_sha256':sha(Path(__file__)),'fresh_raw_audit_passes':len(audits),
        'participant_responses_collected':0,'overall_composite_score':'Not defined; criteria are reported separately'}
    (output/'rubric.json').write_text(json.dumps(protocol,indent=2)+'\n')
    (output/'raw_audit.json').write_text(json.dumps({'runs':audits},indent=2)+'\n')
    labels={'instrument_only':'B0','fixed':'B1','adaptive':'Core M'}
    lines=['# Objective evaluation scores','',
           'The frozen final outputs were tested against an explicit criterion-based rubric. Scores describe measurable properties, using the definitions in `rubric.json`.','',
           '## Primary unexposed test subset: 15 compositions','',
           '| Method | Melody fidelity /5 | Structural validity /5 | Target descriptor agreement /5 | Chord-map agreement /5 | Rendering validity /5 |',
           '| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in summary:
        if r['subset']=='primary_unexposed_15' and r['condition'] in labels:
            lines.append('| '+labels[r['condition']]+' | '+' | '.join(f'{r[k]:.2f}' for k in fields)+' |')
    lines += ['',
      'All 120 final MIDI exports passed a fresh raw-event audit. The primary 15 and supplementary 20 summaries overlap and are not independent samples.',
      '', '## Interpretation','',
      'Target descriptor agreement bins the existing normalized training-reference distance; it is not a rating of perceived genre. The bin thresholds are a post hoc display convention and are not calibrated against listeners.',
      '', 'Chord-map agreement concerns automatically estimated supplied harmony. B1 and M deliberately conform to that map, so their higher agreement is expected and does not establish greater musical coherence.',
      '', 'The rendering criterion uses the saved WAV validation measurements. Exact symbolic melody preservation does not establish how recognizable or prominent that melody sounds in a mix.',
      '', 'A participant listening study was omitted because of the project time limit. These objective scores do not answer the original perceptual-preference question. No participant ratings are reported.',
      '', 'No single overall quality score is calculated. The original classifier scores, descriptor distances, ablation findings and their limitations remain unchanged.']
    (output/'ASSESSMENT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Objective rubric complete:',len(rows),'outputs;',len(audits),'fresh raw-audit passes')
    print('\n'.join(lines[4:12]))
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,default=Path('results/taimoor_final_20261203'))
    parser.add_argument('--output',type=Path,default=Path('results/taimoor_objective_scores'))
    args=parser.parse_args();evaluate(args.evidence.resolve(),args.output.resolve())


if __name__=='__main__':main()
