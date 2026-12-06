from copy import deepcopy
from pathlib import Path

from annotation_adapter import prepare_annotation
from chord_evaluation import compare_chords


NOTE_NAMES = [
    "C", "C#", "D", "D#", "E", "F",
    "F#", "G", "G#", "A", "A#", "B"
]

CHORD_TYPES = {
    (0, 4, 7): "",
    (0, 3, 7): "m",
    (0, 4, 7, 10): "7",
    (0, 4, 7, 11): "maj7",
    (0, 3, 7, 10): "m7",
    (0, 3, 6): "dim",
    (0, 4, 8): "aug",
    (0, 2, 7): "sus2",
    (0, 5, 7): "sus4"
}


def convert_chords(chords):
    converted = []

    for chord in chords:
        intervals = tuple(sorted(set(chord["intervals"])))

        if intervals not in CHORD_TYPES:
            raise ValueError(
                f"Unsupported chord intervals: {intervals}"
            )

        root = NOTE_NAMES[chord["root_pc"]]
        label = root + CHORD_TYPES[intervals]

        converted.append({
            "start": chord["start"],
            "end": chord["end"],
            "label": label
        })

    return converted


project_dir = Path(__file__).resolve().parents[2]
data_dir = project_dir / "Data" / "excerpts"

for case_id in ["jazz_001", "rock_001"]:
    annotation = prepare_annotation(
        data_dir / f"{case_id}.mid",
        data_dir / f"{case_id}.json"
    )

    chords = convert_chords(annotation["chords"])

    results = compare_chords(chords, chords)

    print(f"\nCase: {case_id}")
    print(f"Number of chords: {len(chords)}")
    print("Chord progression:")

    for i, chord in enumerate(chords, start=1):
        print(f"Bar {i}: {chord['label']}")

    print("\nPositive control:")

    for name, value in results.items():
        print(f"{name}: {value}")

    assert results["chords_preserved"]

    modified_chords = deepcopy(chords)

    original_label = modified_chords[0]["label"]
    modified_chords[0]["label"] = (
        "D" if original_label == "C" else "C"
    )

    negative_results = compare_chords(
        chords, modified_chords
    )

    assert not negative_results["chords_preserved"]

    print("\nChanged chord detected: PASSED")
    print("Chord compatibility: PASSED")

print("\nAll chord compatibility tests passed.")