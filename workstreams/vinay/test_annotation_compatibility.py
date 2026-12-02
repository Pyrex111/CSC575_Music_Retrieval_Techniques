
from pathlib import Path

import numpy as np
import pretty_midi

from annotation_adapter import prepare_annotation
from style_features import extract_style_features
from preservation_evaluation import evaluate_preservation


project_dir = Path(__file__).resolve().parents[2]
data_dir = project_dir / "Data" / "excerpts"

for case_id in ["jazz_001", "rock_001"]:
    midi_path = data_dir / f"{case_id}.mid"
    annotation_path = data_dir / f"{case_id}.json"

    annotation = prepare_annotation(midi_path, annotation_path)
    midi = pretty_midi.PrettyMIDI(str(midi_path))

    melody_index = annotation["melody_index"]
    boundaries = annotation["phrase_boundaries"]
    duration = annotation["duration"]

    features = extract_style_features(midi, melody_index)

    assert len(features) == 21
    assert np.all(np.isfinite(list(features.values())))

    print(f"\nCase: {case_id}")
    print(f"Genre: {annotation['source_style']}")
    print(f"Melody index: {melody_index}")
    print(f"Number of features: {len(features)}")

    for name, value in features.items():
        print(f"{name}: {value:.6f}")

    print("Feature compatibility: PASSED")

    results = evaluate_preservation(
        original_midi=str(midi_path),
        transformed_midi=str(midi_path),
        original_melody_index=melody_index,
        transformed_melody_index=melody_index,
        original_phrase_boundaries=boundaries,
        transformed_phrase_boundaries=boundaries,
        original_end_time=duration,
        transformed_end_time=duration
    )

    print("\nPreservation results:")

    for name, value in results.items():
        print(f"{name}: {value}")

    assert results["overall_preserved"]

    print("Preservation compatibility: PASSED")

print("\nAll compatibility tests passed.")
