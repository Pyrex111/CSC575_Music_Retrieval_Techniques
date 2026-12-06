
import json
from pathlib import Path

import numpy as np
import pretty_midi


def load_annotation(annotation_path):
    with open(annotation_path, encoding="utf-8") as file:
        annotation = json.load(file)

    return annotation


def prepare_annotation(midi_path, annotation_path):
    midi = pretty_midi.PrettyMIDI(str(midi_path))
    annotation = load_annotation(annotation_path)

    melody_index = int(annotation["melody_track"])
    tempo = float(annotation["tempo_bpm"])
    bars = int(annotation["bars"])
    numerator, denominator = annotation["time_signature"]

    if not 0 <= melody_index < len(midi.instruments):
        raise ValueError("Invalid melody track index")

    if not midi.instruments[melody_index].notes:
        raise ValueError("Melody track contains no notes")

    if tempo <= 0 or bars <= 0:
        raise ValueError("Invalid tempo or bar count")

    if [numerator, denominator] != [4, 4]:
        raise ValueError("Only 4/4 excerpts are supported")

    _, midi_tempos = midi.get_tempo_changes()

    if not np.allclose(midi_tempos, tempo, atol=0.1, rtol=0):
        raise ValueError("MIDI and annotation tempos do not match")

    bar_duration = (60 / tempo) * numerator * (4 / denominator)
    duration = bars * bar_duration

    boundaries = {0, bars}

    for phrase in annotation["phrases"]:
        start = int(phrase["start_bar"])
        end = start + int(phrase["bars"])

        if not 0 <= start < end <= bars:
            raise ValueError("Invalid phrase boundaries")

        boundaries.update([start, end])

    phrase_boundaries = [
        bar * bar_duration for bar in sorted(boundaries)
    ]

    if len(annotation["chords"]) != bars:
        raise ValueError("Chord count does not match bar count")

    chords = []

    for i, chord in enumerate(annotation["chords"]):
        root = int(chord["root_pc"])
        intervals = sorted(set(chord["intervals"]))

        if not 0 <= root <= 11:
            raise ValueError("Invalid chord root")

        chords.append({
            "start": i * bar_duration,
            "end": (i + 1) * bar_duration,
            "root_pc": root,
            "intervals": intervals
        })

    return {
        "case_id": annotation["case_id"],
        "source_style": annotation["source_style"],
        "split": annotation["split"],
        "melody_index": melody_index,
        "tempo": tempo,
        "bars": bars,
        "duration": duration,
        "phrase_boundaries": phrase_boundaries,
        "chords": chords,
        "provenance": annotation["provenance"]
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("midi_path", type=Path)
    parser.add_argument("annotation_path", type=Path)
    args = parser.parse_args()

    result = prepare_annotation(
        args.midi_path,
        args.annotation_path
    )

    print(json.dumps(result, indent=4))
