"""
Load and check the B1 template json

  python b1_templates.py 
  python b1_templates.py --manifest data/excerpt_manifest.csv   # also warn about excerpts whose tempo is outside a template's range

"""
import argparse
import json
from fractions import Fraction
from pathlib import Path

STYLES = ("rock", "jazz")
HERE = Path(__file__).with_name("b1_templates.json")


def beat_value(x):
    """A beat position written as a number (0.5) or a fraction string ("2/3")."""
    return float(Fraction(str(x)))


def load_templates(path=HERE):
    """Returns {template_id: template} with all beat positions converted to floats."""
    doc = json.loads(Path(path).read_text())
    templates = {}
    for t in doc["templates"]:
        t = dict(t)
        t["bass"] = tuple((beat_value(b), int(d)) for b, d in t["bass"])
        t["chords"] = tuple(beat_value(b) for b in t["chords"])
        t["drums"] = tuple((beat_value(b), int(n)) for b, n in t["drums"])
        templates[t["id"]] = t
    return templates


def b1_default(style, path=HERE):
    """The one template B1 uses for every bar of this target style."""
    found = [t for t in load_templates(path).values() if t["style"] == style and t["b1_default"]]
    if len(found) != 1:
        raise ValueError(f"expected exactly one B1 default for {style}, found {len(found)}")
    return found[0]


def check(path=HERE):
    """Returns a list of problems with the template file (empty list = all good)."""
    problems = []
    doc = json.loads(Path(path).read_text())
    if doc.get("format_version") != 1:
        problems.append("format_version must be 1")
    for style in STYLES:
        palette = doc.get("palettes", {}).get(style, {})
        for key in ("bass_program", "chords_program", "drum_kit_program"):
            if not isinstance(palette.get(key), int) or not 0 <= palette[key] <= 127:
                problems.append(f"palette {style}.{key} must be an integer 0-127")

    seen = set()
    for t in doc.get("templates", []):
        tid = t.get("id", "?")
        if tid in seen:
            problems.append(f"{tid}: duplicate id")
        seen.add(tid)
        if t.get("style") not in STYLES:
            problems.append(f"{tid}: style must be rock or jazz")
        if t.get("meter") != "4/4" or t.get("length_bars") != 1:
            problems.append(f"{tid}: meter must be 4/4 and length_bars 1")
        for field in ("description", "provenance"):
            if not str(t.get(field, "")).strip():
                problems.append(f"{tid}: {field} is empty")
        low_high = t.get("tempo_range_bpm", [])
        if len(low_high) != 2 or not 0 < low_high[0] < low_high[1]:
            problems.append(f"{tid}: tempo_range_bpm must be [low, high]")

        try:
            bass = [(beat_value(b), d) for b, d in t["bass"]]
            chords = [beat_value(b) for b in t["chords"]]
            drums = [(beat_value(b), n) for b, n in t["drums"]]
        except Exception as e:
            problems.append(f"{tid}: could not read bass/chords/drums ({e})")
            continue
        if not bass or not chords or not drums:
            problems.append(f"{tid}: bass, chords and drums must each have at least one event")
        for name, beats in (("bass", [b for b, _ in bass]), ("chords", chords), ("drums", [b for b, _ in drums])):
            if any(not 0 <= b < 4 for b in beats):
                problems.append(f"{tid}: a {name} beat is outside 0 to 4")
        if any(not isinstance(d, int) or d < 0 for _, d in bass):
            problems.append(f"{tid}: bass degrees must be whole numbers 0 or more")
        if any(not isinstance(n, int) or not 0 <= n <= 127 for _, n in drums):
            problems.append(f"{tid}: drum notes must be whole numbers 0-127")
        if len({b for b, _ in bass}) != len(bass):
            problems.append(f"{tid}: two bass notes on the same beat")
        if len(set(chords)) != len(chords):
            problems.append(f"{tid}: two chord hits on the same beat")
        if len(set(drums)) != len(drums):
            problems.append(f"{tid}: the same drum is hit twice on the same beat")

    for style in STYLES:
        defaults = [t for t in doc.get("templates", []) if t.get("style") == style and t.get("b1_default")]
        if len(defaults) != 1:
            problems.append(f"{style}: need exactly one template with b1_default true (found {len(defaults)})")
    return problems


def check_tempos(manifest_path, path=HERE):
    """Lists excerpts whose tempo is outside the B1 default template's range for their target style."""
    import pandas as pd
    out_of_range = []
    for _, row in pd.read_csv(manifest_path).iterrows():
        target = "jazz" if row["source_style"] == "rock" else "rock"
        low, high = b1_default(target, path)["tempo_range_bpm"]
        if not low <= float(row["tempo_bpm"]) <= high:
            out_of_range.append((row["case_id"], float(row["tempo_bpm"]), target, low, high))
    return out_of_range


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--templates", default=str(HERE))
    ap.add_argument("--manifest", help="excerpt manifest CSV, to check tempos against the template ranges")
    args = ap.parse_args()

    problems = check(args.templates)
    for p in problems:
        print("PROBLEM:", p)
    templates = load_templates(args.templates) if not problems else {}
    for t in templates.values():
        print(f"{t['id']:14} bass {len(t['bass'])} notes, chords {len(t['chords'])} hits, drums {len(t['drums'])} hits, "
              f"tempo {t['tempo_range_bpm'][0]}-{t['tempo_range_bpm'][1]} BPM{'  <- B1 default' if t['b1_default'] else ''}")
    print("templates OK" if not problems else f"{len(problems)} problem(s) found")

    if args.manifest and not problems:
        bad = check_tempos(args.manifest, args.templates)
        for case, bpm, target, low, high in bad:
            print(f"TEMPO: {case} is {bpm} BPM, outside the {target} template range {low}-{high}")
        print("all excerpt tempos are inside the template ranges" if not bad else f"{len(bad)} excerpt(s) outside the range")
    raise SystemExit(1 if problems else 0)
