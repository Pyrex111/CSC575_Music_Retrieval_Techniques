import argparse
import hashlib
import json
from pathlib import Path

import mido
import numpy as np
import pandas as pd
import pretty_midi

from preservation_evaluation import (
    evaluate_preservation,
    compare_phrase_boundaries,
)


CONDITIONS = (
    "instrument_only",
    "fixed",
    "adaptive",
    "no_continuity",
    "learned",
    "development_selected",
)


def load_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_phrase_markers(midi_path):
    midi = mido.MidiFile(str(midi_path))
    markers = []

    for track in midi.tracks:
        ticks = 0

        for message in track:
            ticks += message.time

            if message.type == "marker":
                markers.append({
                    "label": message.text,
                    "beat": ticks / midi.ticks_per_beat,
                })

    return sorted(
        markers,
        key=lambda marker: marker["beat"],
    )


def evaluate_phrases(midi_path, annotation):
    numerator, denominator = annotation["time_signature"]
    beats_per_bar = numerator * 4 / denominator

    phrases = sorted(
        annotation["phrases"],
        key=lambda phrase: phrase["start_bar"],
    )

    expected_labels = [
        phrase["label"] for phrase in phrases
    ]

    expected_beats = [
        phrase["start_bar"] * beats_per_bar
        for phrase in phrases
    ]

    markers = get_phrase_markers(midi_path)

    actual_labels = [
        marker["label"] for marker in markers
    ]

    actual_beats = [
        marker["beat"] for marker in markers
    ]

    seconds_per_beat = 60 / annotation["tempo_bpm"]

    boundaries = compare_phrase_boundaries(
        [
            beat * seconds_per_beat
            for beat in expected_beats
        ],
        [
            beat * seconds_per_beat
            for beat in actual_beats
        ],
    )

    same_labels = expected_labels == actual_labels

    same_boundaries = boundaries[
        "phrase_boundaries_preserved"
    ]

    return {
        "expected_phrase_count": len(phrases),
        "actual_phrase_count": len(markers),
        "phrase_labels_preserved": same_labels,
        "phrase_boundaries_preserved": same_boundaries,
        "phrase_markers_preserved": bool(
            same_labels and same_boundaries
        ),
    }


def evaluate_harmony(midi, melody_index, annotation):
    numerator, denominator = annotation["time_signature"]

    bar_duration = (
        60 / annotation["tempo_bpm"]
        * numerator
        * 4 / denominator
    )

    chords = annotation["chords"]
    bars = annotation["bars"]

    if len(chords) != bars:
        raise ValueError("Chord count does not match bar count.")

    chord_pitch_classes = []

    for chord in chords:
        root = int(chord["root_pc"])
        intervals = chord["intervals"]

        if not 0 <= root <= 11 or not intervals:
            raise ValueError("Invalid chord annotation.")

        pitch_classes = {
            (root + int(interval)) % 12
            for interval in intervals
        }

        chord_pitch_classes.append(pitch_classes)

    total_notes = 0
    chord_tones = 0
    non_chord_tones = 0
    outside_excerpt = 0

    bar_totals = np.zeros(bars, dtype=int)
    bar_matches = np.zeros(bars, dtype=int)

    for index, instrument in enumerate(midi.instruments):
        if index == melody_index or instrument.is_drum:
            continue

        for note in instrument.notes:
            position = note.start / bar_duration

            nearest = round(position)

            if abs(position - nearest) <= 1e-5:
                position = nearest

            bar_index = int(np.floor(position))

            if not 0 <= bar_index < bars:
                outside_excerpt += 1
                continue

            total_notes += 1
            bar_totals[bar_index] += 1

            pitch_class = note.pitch % 12

            if pitch_class in chord_pitch_classes[bar_index]:
                chord_tones += 1
                bar_matches[bar_index] += 1
            else:
                non_chord_tones += 1

    compatibility = (
        chord_tones / total_notes
        if total_notes else np.nan
    )

    active_bars = bar_totals > 0

    mean_bar_compatibility = (
        float(np.mean(
            bar_matches[active_bars]
            / bar_totals[active_bars]
        ))
        if active_bars.any() else np.nan
    )

    return {
        "evaluated_notes": total_notes,
        "chord_tones": chord_tones,
        "non_chord_tones": non_chord_tones,
        "outside_excerpt_notes": outside_excerpt,
        "chord_tone_ratio": compatibility,
        "mean_bar_compatibility": mean_bar_compatibility,
        "bars_with_accompaniment": int(active_bars.sum()),
    }


def load_evaluation_inputs(
    taimoor_root,
    handoff_dir=None,
    comparison_dir=None,
):
    taimoor_root = Path(taimoor_root).resolve()
    local = taimoor_root / "results" / "local"

    if (handoff_dir is None) != (comparison_dir is None):
        raise ValueError(
            "Provide both handoff and comparison directories."
        )

    legacy = handoff_dir is None

    if legacy:
        handoff_dir = local / "team_handoff"
        comparison_dir = local / "advanced_retry" / "comparison"

        render_path = (
            taimoor_root
            / "results"
            / "taimoor_advanced"
            / "render_handoff.csv"
        )
    else:
        handoff_dir = Path(handoff_dir).resolve()
        comparison_dir = Path(comparison_dir).resolve()

        render_path = comparison_dir / "render_handoff.csv"

    metadata = load_json(
        comparison_dir / "comparison_results.json"
    )

    if metadata.get("failures"):
        raise ValueError(
            "Comparison metadata contains failed arrangements."
        )

    runs = metadata["runs"]

    if len(runs) != metadata["planned_conditions"]:
        raise ValueError("Incomplete comparison results.")

    pairs = {
        (run["case_id"], run["condition"])
        for run in runs
    }

    if len(pairs) != len(runs):
        raise ValueError("Duplicate comparison entries.")

    handoff = pd.read_csv(render_path)

    required = {
        "case_id",
        "condition",
        "midi_path",
        "midi_sha256",
        "melody_track_index",
        "source_midi_path",
    }

    missing = required - set(handoff.columns)

    if missing:
        raise ValueError(
            f"Missing render handoff columns: {sorted(missing)}"
        )

    if handoff[list(required)].isna().any().any():
        raise ValueError("Missing render handoff values.")

    if handoff.duplicated(["case_id", "condition"]).any():
        raise ValueError("Duplicate render handoff entries.")

    sources = handoff[
        handoff["condition"] == "source"
    ].set_index("case_id")

    outputs = handoff[
        handoff["condition"] != "source"
    ].set_index(["case_id", "condition"])

    case_ids = {run["case_id"] for run in runs}

    expected_pairs = {
        (case_id, condition)
        for case_id in case_ids
        for condition in CONDITIONS
    }

    if pairs != expected_pairs:
        raise ValueError("Incomplete matched comparison groups.")

    if set(sources.index) != case_ids:
        raise ValueError("Source cases do not match comparison cases.")

    if set(outputs.index) != pairs:
        raise ValueError("Render handoff does not match comparison results.")

    roles = {}

    if not legacy:
        role_data = load_json(
            comparison_dir / "development_roles.json"
        )

        records = role_data["checks"]

        roles = {
            record["case_id"]: record
            for record in records
        }

        if len(roles) != len(records):
            raise ValueError("Duplicate development roles.")

        if set(roles) != case_ids:
            raise ValueError("Development roles do not match comparisons.")

        for run in runs:
            if run["original_split"] != "train":
                raise ValueError(
                    "Development evaluation must use training-pool cases."
                )

    return {
        "legacy": legacy,
        "handoff_dir": handoff_dir,
        "comparison_dir": comparison_dir,
        "runs": runs,
        "sources": sources,
        "outputs": outputs,
        "roles": roles,
    }


def get_case_paths(inputs, run):
    case_id = run["case_id"]
    condition = run["condition"]

    source = inputs["sources"].loc[case_id]

    output = inputs["outputs"].loc[
        (case_id, condition)
    ]

    comparison_dir = inputs["comparison_dir"]
    handoff_dir = inputs["handoff_dir"]

    if inputs["legacy"]:
        prepared = handoff_dir / "prepared"

        original_path = prepared / f"{case_id}.mid"
        annotation_path = prepared / f"{case_id}.json"

        transformed_path = (
            comparison_dir
            / "outputs"
            / case_id
            / f"{condition}.mid"
        )

        transformed_index = int(
            run["trace"]["melody_track"]
        )
    else:
        record = inputs["roles"][case_id]

        original_path = (
            comparison_dir / source["midi_path"]
        ).resolve()

        annotation_path = (
            handoff_dir / record["annotation"]
        ).resolve()

        transformed_path = (
            comparison_dir / output["midi_path"]
        ).resolve()

        recorded_source = (
            handoff_dir / record["midi"]
        ).resolve()

        output_source = (
            comparison_dir / output["source_midi_path"]
        ).resolve()

        recorded_output = (
            comparison_dir / run["output"]
        ).resolve()

        if original_path != recorded_source:
            raise ValueError(
                f"Source path mismatch: {case_id}"
            )

        if original_path != output_source:
            raise ValueError(
                f"Output source mismatch: {case_id}, {condition}"
            )

        if transformed_path != recorded_output:
            raise ValueError(
                f"Output path mismatch: {case_id}, {condition}"
            )

        transformed_index = int(
            output["melody_track_index"]
        )

    if file_hash(original_path) != source["midi_sha256"]:
        raise ValueError(
            f"Source checksum mismatch: {case_id}"
        )

    transformed_hash = file_hash(transformed_path)

    if transformed_hash != run["output_sha256"]:
        raise ValueError(
            f"Output checksum mismatch: {case_id}, {condition}"
        )

    if not inputs["legacy"]:
        if transformed_hash != output["midi_sha256"]:
            raise ValueError(
                f"Render checksum mismatch: {case_id}, {condition}"
            )

    original_index = int(source["melody_track_index"])

    return (
        original_path,
        annotation_path,
        transformed_path,
        original_index,
        transformed_index,
    )


def evaluate_development(
    taimoor_root,
    handoff_dir=None,
    comparison_dir=None,
):
    inputs = load_evaluation_inputs(
        taimoor_root,
        handoff_dir,
        comparison_dir,
    )

    runs = inputs["runs"]

    print("Comparison directory:", inputs["comparison_dir"])
    print("Training handoff:", inputs["handoff_dir"])
    print("Arrangements to evaluate:", len(runs))
    print()

    results = []

    for run in runs:
        case_id = run["case_id"]
        condition = run["condition"]

        (
            original_path,
            annotation_path,
            transformed_path,
            original_index,
            transformed_index,
        ) = get_case_paths(inputs, run)

        annotation = load_json(annotation_path)

        if annotation["case_id"] != case_id:
            raise ValueError(
                f"Annotation case mismatch: {case_id}"
            )

        if annotation["melody_track"] != original_index:
            raise ValueError(
                f"Source melody index mismatch: {case_id}"
            )

        original = pretty_midi.PrettyMIDI(
            str(original_path)
        )

        transformed = pretty_midi.PrettyMIDI(
            str(transformed_path)
        )

        if not 0 <= original_index < len(original.instruments):
            raise ValueError(
                f"Invalid source melody index: {case_id}"
            )

        if not 0 <= transformed_index < len(transformed.instruments):
            raise ValueError(
                f"Invalid output melody index: {case_id}, {condition}"
            )

        if not original.instruments[original_index].notes:
            raise ValueError(f"Empty source melody: {case_id}")

        evaluation = evaluate_preservation(
            original,
            transformed,
            original_melody_index=original_index,
            transformed_melody_index=transformed_index,
        )

        melody = evaluation["melody"]
        tempo = evaluation["tempo"]
        bars = evaluation["bars"]

        phrases = evaluate_phrases(
            transformed_path,
            annotation,
        )

        source_harmony = evaluate_harmony(
            original,
            original_index,
            annotation,
        )

        output_harmony = evaluate_harmony(
            transformed,
            transformed_index,
            annotation,
        )

        source_ratio = source_harmony["chord_tone_ratio"]
        output_ratio = output_harmony["chord_tone_ratio"]

        overall_preserved = bool(
            evaluation["overall_preserved"]
            and phrases["phrase_markers_preserved"]
        )

        row = {
            "case_id": case_id,
            "condition": condition,
            "source_style": run["source_style"],
            "target_style": run["target_style"],
            "original_melody_index": original_index,
            "transformed_melody_index": transformed_index,
            "original_note_count": melody["original_note_count"],
            "transformed_note_count": melody["transformed_note_count"],
            "same_note_count": melody["same_note_count"],
            "same_pitches": melody["same_pitches"],
            "same_onsets": melody["same_onsets"],
            "same_durations": melody["same_durations"],
            "melody_preserved": melody["melody_preserved"],
            "tempo_preserved": tempo["tempo_preserved"],
            "original_bars": bars["original_bars"],
            "transformed_bars": bars["transformed_bars"],
            "bar_count_preserved": bars["bar_count_preserved"],
            "original_duration": original.get_end_time(),
            "transformed_duration": transformed.get_end_time(),
            "phrase_boundaries_checked": True,
            **phrases,
            "source_chord_tone_ratio": source_ratio,
            "transformed_chord_tone_ratio": output_ratio,
            "chord_tone_ratio_change": output_ratio - source_ratio,
            "source_mean_bar_compatibility": (
                source_harmony["mean_bar_compatibility"]
            ),
            "transformed_mean_bar_compatibility": (
                output_harmony["mean_bar_compatibility"]
            ),
            "source_accompaniment_notes": (
                source_harmony["evaluated_notes"]
            ),
            "transformed_accompaniment_notes": (
                output_harmony["evaluated_notes"]
            ),
            "source_non_chord_tones": (
                source_harmony["non_chord_tones"]
            ),
            "transformed_non_chord_tones": (
                output_harmony["non_chord_tones"]
            ),
            "source_outside_excerpt_notes": (
                source_harmony["outside_excerpt_notes"]
            ),
            "transformed_outside_excerpt_notes": (
                output_harmony["outside_excerpt_notes"]
            ),
            "source_bars_with_accompaniment": (
                source_harmony["bars_with_accompaniment"]
            ),
            "transformed_bars_with_accompaniment": (
                output_harmony["bars_with_accompaniment"]
            ),
            "overall_preserved": overall_preserved,
        }

        results.append(row)

        status = "PASS" if overall_preserved else "FAIL"

        print(
            f"{case_id:12} {condition:25} "
            f"{status} | "
            f"Harmony: {source_ratio:.4f} "
            f"-> {output_ratio:.4f}"
        )

    return pd.DataFrame(results)


def save_results(results, output_dir):
    output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    checks = [
        "same_note_count",
        "same_pitches",
        "same_onsets",
        "same_durations",
        "melody_preserved",
        "tempo_preserved",
        "bar_count_preserved",
        "phrase_labels_preserved",
        "phrase_boundaries_preserved",
        "phrase_markers_preserved",
        "overall_preserved",
    ]

    grouped = results.groupby("condition")

    summary = grouped[checks].sum()

    summary.insert(
        0,
        "total_cases",
        grouped.size(),
    )

    harmony_summary = grouped.agg(
        total_cases=("case_id", "size"),
        valid_harmony_cases=(
            "transformed_chord_tone_ratio", "count"
        ),
        mean_source_compatibility=(
            "source_chord_tone_ratio", "mean"
        ),
        mean_transformed_compatibility=(
            "transformed_chord_tone_ratio", "mean"
        ),
        mean_compatibility_change=(
            "chord_tone_ratio_change", "mean"
        ),
        mean_source_bar_compatibility=(
            "source_mean_bar_compatibility", "mean"
        ),
        mean_transformed_bar_compatibility=(
            "transformed_mean_bar_compatibility", "mean"
        ),
        transformed_non_chord_tones=(
            "transformed_non_chord_tones", "sum"
        ),
        outside_excerpt_notes=(
            "transformed_outside_excerpt_notes", "sum"
        ),
    )

    direction_summary = results.groupby(
        ["source_style", "target_style", "condition"]
    ).agg(
        total_cases=("case_id", "size"),
        mean_source_compatibility=(
            "source_chord_tone_ratio", "mean"
        ),
        mean_transformed_compatibility=(
            "transformed_chord_tone_ratio", "mean"
        ),
        mean_compatibility_change=(
            "chord_tone_ratio_change", "mean"
        ),
    )

    results.to_csv(
        output_dir / "development_preservation_results.csv",
        index=False,
    )

    summary.to_csv(
        output_dir / "development_preservation_summary.csv"
    )

    harmony_summary.to_csv(
        output_dir / "development_harmony_summary.csv"
    )

    direction_summary.to_csv(
        output_dir / "development_harmony_by_direction.csv"
    )

    print("\nPreservation summary:")
    print(summary.to_string())

    print("\nOverall results:")

    for check in checks:
        passed = int(results[check].sum())
        print(f"{check}: {passed}/{len(results)}")

    print("\nHarmonic compatibility by method:")
    print(harmony_summary.round(4).to_string())

    print("\nHarmonic compatibility by direction:")
    print(direction_summary.round(4).to_string())

    print("\nFailed arrangements:")

    failures = results[~results["overall_preserved"]]

    if failures.empty:
        print("None")
    else:
        print(failures.to_string(index=False))

    print("\nHarmony is measured separately from preservation.")
    print("Phrase checks compare exported marker labels and starts.")
    print("Scope: development evaluation only.")
    print(f"Results saved to: {output_dir}")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--taimoor-root",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--handoff",
        type=Path,
        default=None,
    )

    parser.add_argument(
        "--comparison",
        type=Path,
        default=None,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("workstreams/vinay/results"),
    )

    args = parser.parse_args()

    results = evaluate_development(
        args.taimoor_root,
        handoff_dir=args.handoff,
        comparison_dir=args.comparison,
    )

    save_results(results, args.output)


if __name__ == "__main__":
    main()