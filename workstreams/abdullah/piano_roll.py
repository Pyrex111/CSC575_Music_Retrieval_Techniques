"""Phrase-aligned source/output view for Objective 2 PI5.

Uses the same beat coordinates and melody-index convention as Taimoor's plot
in workstreams/taimoor/run.py, with data suitable for real supplied excerpts.
"""
from __future__ import annotations

from io import BytesIO
import math

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
import pretty_midi


def comparison_plot(song, transformed: bytes, target_style: str, melody_index: int = 0):
    output = pretty_midi.PrettyMIDI(BytesIO(transformed))
    panels = []
    for midi, selected, title in (
        (song.midi, song.melody_track, "Source"),
        (output, melody_index, f"Transformed · {target_style.title()}"),
    ):
        notes = [
            {"pitch": n.pitch, "start_beat": n.start / song.seconds_per_beat,
             "end_beat": n.end / song.seconds_per_beat,
             "role": "melody" if index == selected else "accompaniment"}
            for index, instrument in enumerate(midi.instruments) if not instrument.is_drum
            for n in instrument.notes
        ]
        panels.append({"title": title, "melody_index": selected, "notes": notes})
    phrases = [
        {"label": p.label, "start_beat": p.start_bar * 4, "end_beat": (p.start_bar + p.bars) * 4}
        for p in song.phrases
    ]
    pitches = [n["pitch"] for panel in panels for n in panel["notes"]]
    limits = [max(-0.5, min(pitches) - 3), min(127.5, max(pitches) + 3)]
    data = {"schema_version": 1, "case_id": song.case_id, "time_unit": "beats",
            "duration_beats": song.duration_beats, "phrase_boundaries": phrases,
            "pitch_limits": limits, "drums_shown": False, "panels": panels}
    fig = Figure(figsize=(12, 6), facecolor="white", layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(2, 1, sharex=True, sharey=True)
    colors = {"melody": "#1565C0", "accompaniment": "#B86A22"}
    for ax, panel in zip(axes, panels):
        for i, phrase in enumerate(phrases):
            ax.axvspan(phrase["start_beat"], phrase["end_beat"],
                       color="#EDF3F8" if i % 2 == 0 else "#FFFFFF", zorder=0)
            ax.axvline(phrase["start_beat"], color="#81909C", linewidth=0.7, zorder=1)
            ax.text((phrase["start_beat"] + phrase["end_beat"]) / 2, 1.015, phrase["label"],
                    transform=ax.get_xaxis_transform(), ha="center", fontsize=9, color="#425461")
        # Draw the melody last so overlapping accompaniment cannot hide it.
        for role in ("accompaniment", "melody"):
            segments = [[(n["start_beat"], n["pitch"]), (n["end_beat"], n["pitch"])]
                        for n in panel["notes"] if n["role"] == role]
            ax.add_collection(LineCollection(segments, colors=colors[role],
                                             linewidths=2.3 if role == "melody" else 1.4,
                                             alpha=1 if role == "melody" else 0.6))
        ax.set_title(panel["title"], loc="left", pad=22, fontsize=11)
        ax.set_ylabel("MIDI pitch")
        ax.set_ylim(*limits)
        ax.set_xlim(0, song.duration_beats)
        ax.grid(axis="y", alpha=0.15)
    step = max(1, math.ceil(song.bars / 16))
    ticks = list(range(0, song.duration_beats + 1, step * 4))
    axes[-1].set_xticks(ticks, [str(t // 4 + 1) for t in ticks])
    axes[-1].set_xlabel("Bar · both panels share the same beat coordinates")
    fig.suptitle(f"{song.case_id} · {song.source_style.title()} → {target_style.title()}", fontsize=13)
    fig.legend([Line2D([], [], color=color, linewidth=3) for color in colors.values()],
               ["Preserved melody", "Pitched accompaniment"], loc="outside lower center", ncols=2,
               frameon=False)
    stream = BytesIO()
    fig.savefig(stream, format="png", dpi=140)
    return stream.getvalue(), data
