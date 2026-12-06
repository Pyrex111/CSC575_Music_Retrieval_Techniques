"""Create an explicitly provisional upper-voice input from a mixed MIDI track.

This is an offline troubleshooting utility, not automatic melody recognition.
It retains the highest active pitch within a caller-selected range at every
note boundary. It can select backing notes and miss the tune. Audition the
result and correct it before treating it as a genuine melody transcription.
Existing chord/phrase annotations are carried over, not re-estimated or verified.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import pretty_midi

from workstreams.taimoor.model import load_song, write_midi


def upper_voice(notes, low: int, high: int):
    """Deterministic, monophonic skyline. Preserve gaps; never invent pitches."""
    if not 0 <= low <= high <= 127:
        raise ValueError("Pitch range must satisfy 0 <= low <= high <= 127")
    selected = [n for n in notes if low <= n.pitch <= high]
    if not selected:
        raise ValueError("No source notes fall inside the requested pitch range")
    boundaries = sorted({float(t) for n in selected for t in (n.start, n.end)})
    result = []
    previous_source = None
    for start, end in zip(boundaries, boundaries[1:]):
        active = [n for n in selected if n.start <= start < n.end]
        if not active:
            previous_source = None
            continue
        note = max(active, key=lambda n: (n.pitch, n.velocity, n.start, n.end))
        if result and previous_source is note and abs(result[-1].end - start) < 1e-9:
            result[-1].end = end
        else:
            result.append(pretty_midi.Note(int(note.velocity), int(note.pitch), start, end))
        previous_source = note
    return result


def prepare(source: Path, annotation: Path, output: Path, *, low=60, high=84):
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use a new or empty output directory; source files are never overwritten")
    output.mkdir(parents=True, exist_ok=True)
    data = json.loads(annotation.read_text())
    # Rebind the source to the exact supplied bytes before validating the contract.
    original = output / "original.mid"
    original.write_bytes(source.read_bytes())
    staged = output / "original_annotation.json"
    staged.write_text(json.dumps({**data, "midi_path": original.name}, indent=2) + "\n")
    song = load_song(staged)
    candidate = pretty_midi.PrettyMIDI(initial_tempo=song.tempo, resolution=song.midi.resolution)
    candidate.time_signature_changes = [pretty_midi.TimeSignature(4, 4, 0)]
    candidate.key_signature_changes = copy.deepcopy(song.midi.key_signature_changes)
    instrument = pretty_midi.Instrument(int(song.melody.program), name="PROVISIONAL_upper_voice_candidate")
    instrument.notes = upper_voice(song.melody.notes, low, high)
    candidate.instruments = [instrument]
    midi_path = output / "melody_candidate.mid"
    write_midi(candidate, midi_path, song.duration_beats, song.phrases)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    limitations = (
        f"Provisional upper-voice candidate, highest active pitch in MIDI range {low}..{high}; "
        "not a verified tune transcription. Notes outside this range are discarded; overlaps are trimmed. "
        "Melody identity requires audition/correction. Supplied automatic chords, assumed tempo/metre/bar "
        "origin and provisional phrase blocks are unchanged and remain unverified. "
        "Preservation checks apply to this prepared candidate, not to all notes of the original mixed track."
    )
    prepared = {**data, "case_id": "external_melody_candidate", "midi_path": midi_path.name,
                "melody_track": 0, "provenance": limitations,
                "melody_status": "heuristic_candidate_requires_audition",
                "original_input_sha256": digest(source),
                "prepared_midi_sha256": digest(midi_path),
                "melody_preparation": {"method": "highest_active_pitch_in_range", "min_pitch": low,
                                       "max_pitch": high, "original_notes": len(song.melody.notes),
                                       "candidate_notes": len(instrument.notes), "aurally_verified": False}}
    # Old normalization assertions describe the original file, not the candidate.
    prepared.pop("midi_normalization", None)
    prepared.pop("source_sha256", None)
    annotation_path = output / "melody_candidate.json"
    annotation_path.write_text(json.dumps(prepared, indent=2) + "\n")
    load_song(annotation_path)
    return midi_path, annotation_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--midi", type=Path, required=True)
    parser.add_argument("--annotation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-pitch", type=int, default=60)
    parser.add_argument("--max-pitch", type=int, default=84)
    args = parser.parse_args()
    paths = prepare(args.midi, args.annotation, args.output, low=args.min_pitch, high=args.max_pitch)
    print("Provisional candidate only; audition before use:")
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
