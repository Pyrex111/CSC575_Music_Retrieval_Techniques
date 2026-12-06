"""Bind the presentation interface to the already frozen core-M settings."""
import hashlib
import json
from pathlib import Path

from workstreams.taimoor.arranger import Weights


ROOT = Path(__file__).resolve().parents[2]


def presentation_weights(root=ROOT):
    folder=Path(root)/'results/taimoor_final_20261203'
    config=json.loads((folder/'demo_arranger_configuration.json').read_text())
    frozen_path=folder/'frozen_configuration.json'
    if hashlib.sha256(frozen_path.read_bytes()).hexdigest()!=config['frozen_configuration_sha256']:
        raise ValueError('Presentation settings do not match the frozen study')
    frozen=json.loads(frozen_path.read_text())
    core=frozen['selected_configurations']['core']
    if config['method']!='adaptive' or config['candidate_scorer'] is not None or core['reranker_weight']!=0:
        raise ValueError('The locked presentation must use core adaptive M')
    if config['continuity']!=core['continuity'] or config['style_weight']!=1 or config['max_states']!=100000:
        raise ValueError('Presentation weights differ from the frozen core configuration')
    return Weights(config['style_weight'],config['continuity'],config['max_states'])
