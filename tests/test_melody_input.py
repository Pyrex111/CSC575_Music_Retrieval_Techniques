from io import BytesIO
import json

import pretty_midi
import pytest

from scripts.prepare_melody_candidate import prepare, upper_voice
from workstreams.abdullah.melody_input import melody_diagnostics
from workstreams.taimoor.arranger import arrange
from workstreams.taimoor.model import Chord, Phrase, Song, load_song, write_midi


def note(pitch, start, end):
    return pretty_midi.Note(80, pitch, start, end)


def instrument(notes, name="", program=0, drum=False):
    track = pretty_midi.Instrument(program, is_drum=drum, name=name)
    track.notes = notes
    return track


def midi_bytes(tracks):
    midi = pretty_midi.PrettyMIDI(initial_tempo=120)
    midi.instruments = tracks
    stream = BytesIO()
    midi.write(stream)
    return stream.getvalue()


def test_mixed_single_track_is_flagged_even_without_other_instruments():
    data = midi_bytes([instrument([note(36, 0, 2), note(72, 0, 1), note(74, 1, 2)])])
    stats = melody_diagnostics(data, 0)
    assert stats["maximum_simultaneous_notes"] == 2
    assert stats["overlap_fraction_of_sounding_time"] == 1
    assert "preserves this entire track" in stats["warning"]
    assert stats["melody_identity_verified"] is False


def test_touching_melody_notes_are_not_counted_as_polyphonic():
    stats = melody_diagnostics(midi_bytes([instrument([note(72, 0, 1), note(74, 1, 2)])]), 0)
    assert stats["maximum_simultaneous_notes"] == 1
    assert stats["warning"] is None


def test_diagnostics_uses_selected_instrument_index_and_retains_gaps():
    data = midi_bytes([instrument([note(36, 0, 2)]), instrument([note(72, 0, .5), note(74, 1, 1.5)])])
    stats = melody_diagnostics(data, 1)
    assert stats["pitch_range"] == [72, 74]
    assert stats["sounding_seconds"] == 1


def test_adaptive_replaces_other_tracks_but_preserves_backing_inside_selected_track():
    melody = instrument([note(36, 0, 2), note(72, 0, 1)], "mixed", 4)
    midi = pretty_midi.PrettyMIDI(initial_tempo=120)
    midi.instruments = [instrument([note(31, 0, 2)], "old_bass", 32), melody,
                        instrument([note(57, 0, 2)], "old_chords"),
                        instrument([note(39, 0, 2)], "old_drums", drum=True)]
    song = Song("case", "jazz", "external", 120, 1, 1, (Chord(0, (0, 4, 7)),),
                (Phrase("A", 0, 1),), midi, None, None)
    output, trace = arrange(song, "rock")
    assert [t.name for t in output.instruments] == ["mixed", "bass", "chords", "drums"]
    assert [(n.pitch, n.start, n.end) for n in output.instruments[0].notes] == [(36, 0, 2), (72, 0, 1)]
    assert trace["melody_track"] == 0
    assert all(n.pitch != 31 for t in output.instruments for n in t.notes)
    assert all(n.pitch != 39 for n in output.instruments[-1].notes)
    assert [t.program for t in output.instruments[1:]] == [33, 27, 0]
    assert [n.pitch for n in melody.notes] == [36, 72]


def test_candidate_is_monophonic_excludes_bass_and_keeps_rearticulations():
    result = upper_voice([note(36, 0, 4), note(72, 0, 2), note(76, .5, 1),
                          note(74, 2, 2.5), note(74, 2.5, 3), note(100, 3, 4)], 60, 84)
    assert [(n.pitch, n.start, n.end) for n in result] == [
        (72, 0, .5), (76, .5, 1), (72, 1, 2), (74, 2, 2.5), (74, 2.5, 3)]
    assert all(a.end <= b.start for a, b in zip(result, result[1:]))


@pytest.mark.parametrize("low,high", [(70, 60), (-1, 60), (60, 128)])
def test_candidate_rejects_invalid_ranges(low, high):
    with pytest.raises(ValueError):
        upper_voice([note(72, 0, 1)], low, high)


def test_prepared_pair_loads_and_does_not_claim_original_melody_preservation(tmp_path):
    source = tmp_path / "source.mid"
    midi = pretty_midi.PrettyMIDI(initial_tempo=120)
    midi.instruments = [instrument([note(36, 0, 2), note(72, 0, 1), note(74, 1, 2)])]
    write_midi(midi, source, 4)
    source_bytes = source.read_bytes()
    metadata = {"schema_version": 1, "case_id": "mixed", "source_style": "rock", "split": "external",
                "midi_path": source.name, "melody_track": 0, "tempo_bpm": 120,
                "time_signature": [4, 4], "bars": 1, "chords": [{"root_pc": 0, "intervals": [0, 4, 7]}],
                "phrases": [{"label": "A", "start_bar": 0, "bars": 1}]}
    annotation = tmp_path / "annotation.json"
    annotation.write_text(json.dumps(metadata))
    output = tmp_path / "prepared"
    candidate, supplied = prepare(source, annotation, output)
    song = load_song(supplied)
    assert [n.pitch for n in song.melody.notes] == [72, 74]
    data = json.loads(supplied.read_text())
    assert data["chords"] == metadata["chords"] and data["phrases"] == metadata["phrases"]
    assert data["melody_status"] == "heuristic_candidate_requires_audition"
    assert "not to all notes of the original" in data["provenance"]
    assert melody_diagnostics(candidate.read_bytes(), 0)["maximum_simultaneous_notes"] == 1
    assert source.read_bytes() == source_bytes
    with pytest.raises(ValueError, match="new or empty"):
        prepare(source, annotation, output)
