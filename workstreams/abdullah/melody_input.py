"""Describe the selected instrument without claiming to identify the tune.

A PrettyMIDI instrument can contain several musical parts. Overlap is a
screening signal, not proof of accompaniment or an error in a legitimate melody.
"""
from io import BytesIO

import pretty_midi


def melody_diagnostics(data: bytes, index: int) -> dict:
    midi = pretty_midi.PrettyMIDI(BytesIO(data))
    instrument = midi.instruments[index]
    edges = sorted([(float(n.start), 1) for n in instrument.notes] +
                   [(float(n.end), -1) for n in instrument.notes])
    active = peak = 0
    sounding = overlapping = previous = 0.0
    for moment, change in edges:
        if active:
            sounding += moment - previous
        if active > 1:
            overlapping += moment - previous
        active += change
        peak = max(peak, active)
        previous = moment
    fraction = overlapping / sounding if sounding else 0.0
    warning = None
    if fraction > 0.05:
        warning = (
            f"The selected track has overlapping notes during {fraction:.1%} of its sounding time "
            f"(up to {peak} simultaneous notes). The arranger preserves this entire track, including "
            "any backing notes inside it. It replaces the other instruments; it does not separate "
            "melody from a mixed transcription. Use a separate melody track for accompaniment replacement. "
            "Overlap alone does not prove the track is unsuitable."
        )
    return {
        "selected_instrument_index": index,
        "note_count": len(instrument.notes),
        "pitch_range": [min(n.pitch for n in instrument.notes), max(n.pitch for n in instrument.notes)]
                       if instrument.notes else None,
        "maximum_simultaneous_notes": peak,
        "sounding_seconds": sounding,
        "overlapping_seconds": overlapping,
        "overlap_fraction_of_sounding_time": fraction,
        "warning": warning,
        "melody_identity_verified": False,
        "preservation_policy": "Copy every note in the selected instrument; replace all other instruments.",
    }
