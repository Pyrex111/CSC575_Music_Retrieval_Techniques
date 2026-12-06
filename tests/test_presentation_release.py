"""Reject altered or learned settings in the locked presentation path."""
import hashlib
import json
from pathlib import Path
import shutil

import pytest

from workstreams.abdullah.presentation import presentation_weights


def test_presentation_uses_the_frozen_core_configuration():
    weights=presentation_weights()
    assert weights.style==1 and weights.continuity==.1 and weights.max_states==100000


@pytest.mark.parametrize('change',['continuity','learned','state_limit','freeze_drift'])
def test_presentation_refuses_configuration_drift(tmp_path,change):
    original=Path(__file__).resolve().parents[1]/'results/taimoor_final_20261203'
    destination=tmp_path/'results/taimoor_final_20261203';destination.mkdir(parents=True)
    for name in ['demo_arranger_configuration.json','frozen_configuration.json']:
        shutil.copyfile(original/name,destination/name)
    config=json.loads((destination/'demo_arranger_configuration.json').read_text())
    if change=='continuity':config['continuity']=.8
    elif change=='learned':config['candidate_scorer']='learned'
    elif change=='state_limit':config['max_states']=50
    else:(destination/'frozen_configuration.json').write_text('{}')
    (destination/'demo_arranger_configuration.json').write_text(json.dumps(config))
    with pytest.raises(ValueError):presentation_weights(tmp_path)
