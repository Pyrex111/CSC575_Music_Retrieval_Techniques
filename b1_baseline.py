"""
B1 baseline w fixed pattern arrangement 

For each excerpt:
  1. keep the melody track exactly as it is 
  2. remove the original accompaniment
  3. play ONE fixed target-style pattern (from b1_templates.json) in every bar,
     with the bass and chord notes fitted to that bar's chord (chord-aware pitch mapping)

"""
import argparse
import datetime
import json
import math
import time
from pathlib import Path

import pandas as pd
import pretty_midi

from b0_baseline import same_notes, TOLERANCE 
from b1_templates import b1_default, HERE as TEMPLATE_FILE

OPPOSITE = {"rock": "jazz", "jazz": "rock"}

# Same values as the arranger (M).
BASS_RANGE, BASS_CENTRE = (36, 60), 43
CHORD_RANGE, CHORD_CENTRE, CHORD_STEP = (48, 84), 58, 4     # chord tone number k prefers 58 + 4*k
# Note lengths in beats and loudness (MIDI velocity), also the same as the arranger.
BASS_LEN, BASS_VEL = 0.8, 82
CHORD_LEN, CHORD_VEL = 0.45, 64
DRUM_LEN, DRUM_VEL = 0.12, 65


def nearest_pitch(pitch_class, low, high, preferred):
    """The note inside [low, high] with this pitch class that is closest to the preferred note."""
    choices = [p for p in range(low, high + 1) if p % 12 == pitch_class % 12]
    return min(choices, key=lambda p: (abs(p - preferred), p))


def bar_events(template, chord, bar):
    root, tones = chord["root_pc"], chord["intervals"]
    events = []
    for beat, degree in template["bass"]:
        pitch = nearest_pitch(root + tones[degree % len(tones)], *BASS_RANGE, BASS_CENTRE)
        events.append(("bass", pitch, bar * 4 + beat, min(BASS_LEN, 4 - beat), BASS_VEL))
    for beat in template["chords"]:
        for k, interval in enumerate(tones):
            pitch = nearest_pitch(root + interval, *CHORD_RANGE, CHORD_CENTRE + CHORD_STEP * k)
            events.append(("chords", pitch, bar * 4 + beat, min(CHORD_LEN, 4 - beat), CHORD_VEL))
    for beat, drum_note in template["drums"]:
        events.append(("drums", drum_note, bar * 4 + beat, min(DRUM_LEN, 4 - beat), DRUM_VEL))
    return events


def make_b1(excerpt_path, annotation, target, out_path, palettes):
    """Write the B1 file: the untouched melody plus a fixed-pattern bass, chord and drum track."""
    pm = pretty_midi.PrettyMIDI(str(excerpt_path))
    seconds_per_beat = 60.0 / pm.get_tempo_changes()[1][0]
    melody = pm.instruments[annotation["melody_track"]]
    template, palette = b1_default(target), palettes[target]

    tracks = {"bass": pretty_midi.Instrument(palette["bass_program"], name="bass"),
              "chords": pretty_midi.Instrument(palette["chords_program"], name="chords"),
              "drums": pretty_midi.Instrument(palette["drum_kit_program"], is_drum=True, name="drums")}
    for bar, chord in enumerate(annotation["chords"]):
        for part, pitch, start, length, velocity in bar_events(template, chord, bar):
            tracks[part].notes.append(pretty_midi.Note(
                velocity, pitch, start * seconds_per_beat, (start + length) * seconds_per_beat))

    pm.instruments = [melody] + list(tracks.values())     # tempo and time signature are left as they were
    pm.write(str(out_path))
    return template["id"]


def verify(excerpt_path, out_path, annotation, target, palettes):
    """Compare the B1 file to its source excerpt. Returns a list of problems (empty = everything preserved)."""
    src = pretty_midi.PrettyMIDI(str(excerpt_path))
    out = pretty_midi.PrettyMIDI(str(out_path))
    palette, bars = palettes[target], annotation["bars"]
    bar_seconds = 240.0 / src.get_tempo_changes()[1][0]
    problems = []

    if len(out.instruments) != 4:
        return [f"expected 4 tracks (melody, bass, chords, drums), found {len(out.instruments)}"]
    melody_in, melody_out = src.instruments[annotation["melody_track"]], out.instruments[0]
    bass, chords, drums = out.instruments[1:]

    # melody and timing preserved
    if not same_notes(melody_in, melody_out):
        problems.append("melody notes changed")
    if melody_in.program != melody_out.program:
        problems.append("melody instrument changed")
    if abs(src.get_tempo_changes()[1][0] - out.get_tempo_changes()[1][0]) > 1e-3:
        problems.append("tempo changed")
    if [(s.numerator, s.denominator) for s in src.time_signature_changes] != \
       [(s.numerator, s.denominator) for s in out.time_signature_changes]:
        problems.append("time signature changed")

    # excerpt length preserved, same number of bars, and nothing runs past the end
    all_notes = [n for inst in out.instruments for n in inst.notes]
    end = max(n.end for n in all_notes)
    if end > bars * bar_seconds + TOLERANCE:
        problems.append("a note runs past the end of the excerpt")
    if math.ceil(end / bar_seconds - 1e-6) != bars:
        problems.append(f"output spans {math.ceil(end / bar_seconds - 1e-6)} bars, expected {bars}")

    # the new accompaniment must cover every bar of the excerpt
    for inst, name in ((bass, "bass"), (chords, "chords"), (drums, "drums")):
        covered = {min(int(n.start / bar_seconds + 1e-4), bars - 1) for n in inst.notes}
        missing = [b + 1 for b in range(bars) if b not in covered]
        if missing:
            problems.append(f"{name} has no notes in bar(s) {missing[:5]}")

    # generated notes are valid, use the palette, and fit the chord of their bar
    for inst, name in ((bass, "bass"), (chords, "chords"), (drums, "drums")):
        if inst.program != palette[{"bass": "bass_program", "chords": "chords_program", "drums": "drum_kit_program"}[name]]:
            problems.append(f"{name} track has the wrong instrument")
        if any(n.end - n.start <= 0 or n.start < 0 or not 0 <= n.pitch <= 127 for n in inst.notes):
            problems.append(f"{name} track has an invalid note")
    for inst, name, low_high in ((bass, "bass", BASS_RANGE), (chords, "chords", CHORD_RANGE)):
        for n in inst.notes:
            bar = min(int(n.start / bar_seconds + 1e-4), bars - 1)
            chord = annotation["chords"][bar]
            tones = {(chord["root_pc"] + i) % 12 for i in chord["intervals"]}
            if n.pitch % 12 not in tones:
                problems.append(f"{name} note {n.pitch} in bar {bar + 1} is not a chord tone")
                break
            if not low_high[0] <= n.pitch <= low_high[1]:
                problems.append(f"{name} note {n.pitch} is outside its range")
                break
    return problems


def main(args):
    manifest = pd.read_csv(args.manifest)
    splits = [s.strip() for s in args.splits.split(",")]
    if args.cases:
        manifest = manifest[manifest.case_id.isin(args.cases)]
    else:
        manifest = manifest[manifest.split.isin(splits)]
    if manifest.empty:
        raise SystemExit("No excerpts selected. Check --manifest, --splits and --cases.")
    if (manifest.split == "test").any() and not args.include_test:
        raise SystemExit("The test split is frozen for the final run. Add --include_test only for that run.")

    palettes = json.loads(Path(TEMPLATE_FILE).read_text())["palettes"]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log = []
    for _, row in manifest.iterrows():
        target = OPPOSITE[row["source_style"]]
        out_path = out_dir / f"{row['case_id']}_B1_to_{target}.mid"
        start = time.perf_counter()
        template_id, bars = "", ""
        try:
            annotation = json.loads(Path(row["excerpt_path"]).with_suffix(".json").read_text())
            bars = annotation["bars"]
            if len(annotation["chords"]) != bars:
                raise ValueError(f"{len(annotation['chords'])} chords for {bars} bars")
            template_id = make_b1(row["excerpt_path"], annotation, target, out_path, palettes)
            problems = verify(row["excerpt_path"], out_path, annotation, target, palettes)
            status, details = ("OK", "") if not problems else ("FAILED", "; ".join(problems))
        except Exception as e:
            status, details = "FAILED", f"{type(e).__name__}: {e}"
        seconds = round(time.perf_counter() - start, 3)
        print(f"{row['case_id']:>9} -> {target:4} {status} {details}")
        log.append(dict(case_id=row["case_id"], split=row["split"], source_style=row["source_style"],
                        target_style=target, template=template_id, bars=bars, status=status, problems=details,
                        seconds=seconds, output_file=str(out_path)))

    pd.DataFrame(log).to_csv(out_dir / "b1_log.csv", index=False)
    config = dict(date=datetime.datetime.now().isoformat(timespec="seconds"), manifest=args.manifest,
                  template_file=str(TEMPLATE_FILE), palettes=palettes, bass_range=BASS_RANGE, chord_range=CHORD_RANGE,
                  note_lengths_beats=dict(bass=BASS_LEN, chords=CHORD_LEN, drums=DRUM_LEN),
                  velocities=dict(bass=BASS_VEL, chords=CHORD_VEL, drums=DRUM_VEL), tolerance_seconds=TOLERANCE)
    (out_dir / "b1_config.json").write_text(json.dumps(config, indent=2))

    passed = sum(1 for r in log if r["status"] == "OK")
    print(f"\n{passed} of {len(log)} files passed all checks. Log: {out_dir / 'b1_log.csv'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/excerpt_manifest.csv")
    parser.add_argument("--out_dir", default="b1")
    parser.add_argument("--splits", default="train,val", help="comma separated list")
    parser.add_argument("--include_test", action="store_true")
    parser.add_argument("--cases", nargs="*", help="only these case IDs, e.g. jazz_001 rock_001")
    main(parser.parse_args())
