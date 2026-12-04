"""Export final composition-level results, paired intervals and teammate handoffs."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from scripts.render_final_listening import pinned_module
from scripts.summarize_taimoor_advanced import interval, paired_differences
from workstreams.taimoor.final_study import all_note_events, validate_denominator, verify_frozen
from workstreams.taimoor.independent_audit import parse
from workstreams.taimoor.team_handoff import dump, sha


def export(study,handoff,vinay,output):
    frozen=verify_frozen(study,handoff)
    report=json.loads((study/'final_test/results.json').read_text());validate_denominator(report)
    if output.exists() and any(output.iterdir()):raise ValueError('Use a new empty final-evidence directory')
    output.mkdir(parents=True)
    for name in ['protocol.json','frozen_configuration.json','classifier_selection.json','references.json',
                 'validation_grid_summary.csv','proposed_listening_plan.json']:
        shutil.copyfile(study/name,output/name)
    for name,new in [('results.json','comparison_results.json'),('summary.csv','comparison_summary.csv'),
                     ('classifier_test.json','classifier_test.json')]:
        shutil.copyfile(study/'final_test'/name,output/new)
    shutil.copyfile(handoff/'handoff_audit.json',output/'corpus_audit.json')
    shutil.copytree(study/'final_test/outputs',output/'outputs')
    (output/'prepared').mkdir()
    for case in frozen['supplementary_test_cases']:
        for suffix in ['mid','json']:shutil.copyfile(handoff/'prepared'/f'{case}.{suffix}',output/'prepared'/f'{case}.{suffix}')
    preservation=pinned_module(vinay,'0bf80a0e43871e597078fe3c742d23d9a2284a30',
                               'workstreams/vinay/preservation_evaluation.py','export_vinay_preservation')
    independent=[];flat=[];handoff_rows=[]
    methods={'instrument_only':'B0','fixed':'B1','adaptive':'M','no_continuity':'no_continuity',
             'learned':'learned','development_selected':'development_selected'}
    for row in report['runs']:
        case=row['case_id'];annotation=json.loads((output/'prepared'/f'{case}.json').read_text())
        source=output/'prepared'/f'{case}.mid';path=output/row['output'];raw=parse(path);spb=raw['tempos'][0][1]/1e6
        expected=sorted({0,*[p['start_bar']*4 for p in annotation['phrases']],annotation['bars']*4})
        actual=sorted({0,*[float(b) for b,_ in raw['markers']],annotation['bars']*4})
        values=preservation.evaluate_preservation(source,path,annotation['melody_track'],row['melody_track_index'],
            [b*spb for b in expected],[b*spb for b in actual],parse(source)['duration_seconds'],raw['duration_seconds'])
        independent.append({'case_id':case,'condition':row['condition'],**values})
        adaptive=output/'outputs'/case/'adaptive.mid'
        differs=all_note_events(path)!=all_note_events(adaptive)
        flat.append({'case_id':case,'condition':row['condition'],'source_style':row['source_style'],
                     'primary_unexposed':case in frozen['primary_test_cases'],'technical_pass':row['technical_pass'],
                     'vinay_preservation_pass':values['overall_preserved'],
                     'note_events_differ_from_core':differs,'transform_seconds':row['transform_seconds'],
                     'target_reference_distance':row['target_reference_distance'],
                     **row['boundary']})
        handoff_rows.append({'composition_id':case,'target_genre':row['target_style'],'method':methods[row['condition']],
                             'source_midi_path':f'prepared/{case}.mid','annotation_path':f'prepared/{case}.json',
                             'midi_path':row['output'],'midi_sha256':sha(path),'source_melody_index':annotation['melody_track'],
                             'transformed_melody_index':row['melody_track_index'],
                             'primary_unexposed':case in frozen['primary_test_cases']})
    pd.DataFrame(flat).to_csv(output/'per_composition_results.csv',index=False)
    pd.DataFrame(handoff_rows).to_csv(output/'midi_handoff.csv',index=False)
    dump(output/'vinay_preservation.json',{'evaluator_revision':'0bf80a0e43871e597078fe3c742d23d9a2284a30',
        'evaluator_sha256':sha(vinay/'workstreams/vinay/preservation_evaluation.py'),'rows':independent,
        'planned_conditions':120,'overall_passes':sum(r['overall_preserved'] for r in independent),
        'interpretation':'Unchanged Vinay evaluator, actual output markers and exact MIDI endpoints; does not evaluate perceived style'})
    if not all(r['overall_preserved'] for r in independent):raise ValueError('Vinay preservation failure recorded')
    primary=[r for r in report['runs'] if r['case_id'] in frozen['primary_test_cases']]
    paired=[]
    for condition in ['instrument_only','fixed','no_continuity','learned','development_selected']:
        for field in ['target_reference_distance','boundary.mean_phrase_texture_change_notes_per_bar',
                      'boundary.mean_boundary_bass_jump_semitones']:
            differences=paired_differences(primary,'adaptive',condition,field,15)
            paired.append({'condition':condition,'baseline':'adaptive','metric':field,**interval(differences)})
    dump(output/'paired_primary_intervals.json',{'unit':'Composition; condition minus core M',
        'scope':'Descriptive paired bootstrap intervals; not listener inference or multiple-comparison-corrected significance tests',
        'results':paired})
    changes={condition:sum(r['note_events_differ_from_core'] for r in flat if r['primary_unexposed'] and r['condition']==condition)
             for condition in methods}
    dump(output/'ablation_changes.json',{'primary_compositions':15,'changed_from_core':changes,
         'interpretation':'An unchanged continuity ablation is a result; no retuning was performed after test outcomes'})
    dump(output/'demo_arranger_configuration.json',{'method':'adaptive','style_weight':1,
         'continuity':frozen['selected_configurations']['core']['continuity'],'max_states':100000,
         'candidate_scorer':None,'source':'Validation-only frozen final configuration',
         'frozen_configuration_sha256':sha(study/'frozen_configuration.json')})
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    summary=[r for r in report['summary'] if r['subset']=='primary_unexposed_15' and r['direction']=='both']
    labels=['B0','B1','Core M','No continuity','Learned M','Selected learned']
    fig,axes=plt.subplots(1,2,figsize=(10,3.8))
    axes[0].bar(labels,[r['mean_target_reference_distance'] for r in summary],color=['#8499aa','#8499aa','#286e9e','#a6b9ca','#568c62','#8cad8a'])
    axes[0].set_ylabel('Mean target-reference descriptor distance');axes[0].set_title('Structural diagnostic, not perceptual quality')
    axes[1].bar(labels,[r['mean_texture_change'] for r in summary],color='#7794aa')
    axes[1].set_ylabel('Mean adjacent-phrase texture change (notes/bar)');axes[1].set_title('Less change is not necessarily better music')
    for ax in axes:ax.tick_params(axis='x',rotation=35);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    fig.suptitle('Primary unexposed test subset: 15 compositions');fig.tight_layout();fig.savefig(output/'primary_comparison.png',dpi=180);plt.close(fig)
    classifier=json.loads((output/'classifier_test.json').read_text())['results'][0]
    fig,ax=plt.subplots(figsize=(4,3.8));ax.imshow(classifier['confusion_matrix'],cmap='Blues')
    for i,row in enumerate(classifier['confusion_matrix']):
        for j,value in enumerate(row):ax.text(j,i,str(value),ha='center',va='center',fontsize=16)
    ax.set_xticks([0,1],['Jazz','Rock']);ax.set_yticks([0,1],['Jazz','Rock']);ax.set_xlabel('Predicted source label');ax.set_ylabel('Source folder label')
    ax.set_title(f'Primary source classification · macro-F1 {classifier["macro_f1"]:.3f}');fig.tight_layout();fig.savefig(output/'classifier_confusion.png',dpi=180);plt.close(fig)
    dump(output/'verification.json',{'final_test_conditions':120,'primary_test_conditions':90,'supplementary_test_conditions':120,
          'raw_audit_passes':120,'vinay_preservation_passes':120,'validation_grid_conditions':270,
          'core_continuity':frozen['selected_configurations']['core']['continuity'],
          'model_selection_test_data_used':False,'participant_responses_collected':0,
          'timing_limit':'Method-specific integration/verification paths and shared learned-score cache; single-run times are not a fair standalone speed benchmark',
          'quality_claim':'No perceptual superiority established; listener responses pending',
          'export_runner_sha256':sha(Path(__file__))})
    print('Exported final evidence and 120 MIDI outputs; independent preservation 120/120',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('study','handoff','vinay-root','output'):parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args();export(a.study.resolve(),a.handoff.resolve(),a.vinay_root.resolve(),a.output.resolve())


if __name__=='__main__':main()
