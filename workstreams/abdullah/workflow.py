"""Complete supplied-annotation MIDI → arrangement → audio workflow and replay CLI."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import zipfile

import numpy as np

from workstreams.taimoor.arranger import Weights, arrange
from workstreams.taimoor.evaluate import measure
from workstreams.taimoor.independent_audit import audit_case, parse, selected_track
from workstreams.taimoor.model import load_song, write_midi
from .demo_backend import MidiDocument, MidiInputError, PlaybackAssets, RendererSettings, load_midi, validate_pair, validate_selection
from .piano_roll import comparison_plot
from .melody_input import melody_diagnostics
from .render import (FADE_SECONDS, SAMPLE_RATE, SYNTH_GAIN, TAIL_SECONDS, TARGET_LUFS,
                     TRUE_PEAK_CEILING_DBTP, RenderError, render_midi, run_command)


ROOT = Path(__file__).resolve().parents[2]
PROVENANCE = Path(__file__).with_name("backend_provenance.json")
EXAMPLES = ROOT / "results/taimoor_team_integration_20261201/examples"
EXAMPLE_CASES = {"rock_001": "Rock → Jazz · rock_001", "jazz_008": "Jazz → Rock · jazz_008"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value) -> bytes:
    def scalar(item):
        if isinstance(item, np.generic):
            return item.item()
        raise TypeError(f"Cannot serialize {type(item).__name__}")
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False, default=scalar) + "\n").encode()


@dataclass(frozen=True)
class AnnotationDocument:
    filename: str
    data: bytes
    sha256: str
    metadata: dict


def load_annotation(data: bytes, filename: str) -> AnnotationDocument:
    def invalid_number(token):
        raise ValueError(f"Non-finite JSON number: {token}")
    try:
        value = json.loads(data, parse_constant=invalid_number)
    except (ValueError, UnicodeError) as exc:
        raise MidiInputError("The annotation file must contain valid UTF-8 JSON.") from exc
    if not isinstance(value, dict):
        raise MidiInputError("The annotation JSON must be an object.")
    required = {"schema_version", "case_id", "source_style", "split", "midi_path", "melody_track",
                "tempo_bpm", "time_signature", "bars", "chords", "phrases"}
    missing = sorted(required - value.keys())
    if missing:
        raise MidiInputError("Missing annotation fields: " + ", ".join(missing))
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise MidiInputError("Use the shared version-1 annotation format.")
    if value["source_style"] not in ("jazz", "rock") or type(value["melody_track"]) is not int:
        raise MidiInputError("Annotations require a Jazz/Rock source_style and integer melody_track.")
    name = Path(filename.replace("\\", "/")).name
    return AnnotationDocument(name, data, digest(data), value)


def load_example(case: str):
    if case not in EXAMPLE_CASES:
        raise MidiInputError("Choose one of the bundled demonstration examples.")
    folder = EXAMPLES / case
    source = load_midi((folder / f"{case}.mid").read_bytes(), f"{case}.mid")
    annotation = load_annotation((folder / f"{case}.json").read_bytes(), f"{case}.json")
    return source, annotation


class WorkflowError(RuntimeError):
    def __init__(self, message: str, report: dict):
        super().__init__(message)
        self.report = report


@dataclass(frozen=True)
class WorkflowResult:
    source: MidiDocument
    annotation: AnnotationDocument
    transformed: MidiDocument
    playback: PlaybackAssets
    comparison_png: bytes
    comparison_data: dict
    report: dict


def _backend():
    record = json.loads(PROVENANCE.read_text())
    for path, expected in record["files_sha256"].items():
        if digest((ROOT / path).read_bytes()) != expected:
            raise ValueError(f"The recorded arranger dependency changed: {path}. Revalidate the backend before use.")
    return record


def _stage_song(root, source, annotation, melody_track, target_style):
    validate_selection(source, melody_track, target_style)
    if annotation.metadata["melody_track"] != melody_track:
        raise MidiInputError("The selected melody track does not match the supplied annotations. Supply annotations for that track.")
    folder = root / "input"
    folder.mkdir()
    (folder / "source.mid").write_bytes(source.data)
    # The uploaded source is authoritative. Never follow a supplied filesystem path.
    supplied = {**annotation.metadata, "midi_path": "source.mid"}
    path = folder / "annotation.json"
    path.write_bytes(json_bytes(supplied))
    song = load_song(path)
    raw = parse(song.midi_path)
    if len(raw["tempos"]) != 1 or raw["tempos"][0][0] != 0:
        raise MidiInputError("For automatic arrangement, declared tempo metadata must start at beat zero and remain constant.")
    if raw["signatures"] != [(0, 4, 4)]:
        raise MidiInputError("For automatic arrangement, declared metre metadata must contain one 4/4 signature at beat zero.")
    try:
        selected_track(raw, melody_track)
    except ValueError as exc:
        raise MidiInputError("Automatic arrangement requires one channel/program per note-bearing MIDI track. " + str(exc)) from exc
    return song, path


def run_workflow(source: MidiDocument, annotation: AnnotationDocument, *, melody_track: int,
                 target_style: str, settings: RendererSettings, weights: Weights = Weights(),
                 replay: dict | None = None) -> WorkflowResult:
    started = perf_counter()
    report = {
        "schema_version": 1, "status": "running", "stage": "input_analysis",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "inputs": {"source_filename": source.filename, "source_sha256": source.sha256,
                   "annotation_filename": annotation.filename, "annotation_sha256": annotation.sha256},
        "configuration": {"melody_track": melody_track, "target_style": target_style,
                          "method": "adaptive", "weights": asdict(weights), "random_seed": None,
                          "sample_rate_hz": SAMPLE_RATE, "synth_gain": SYNTH_GAIN,
                          "tail_seconds": TAIL_SECONDS, "fade_seconds": FADE_SECONDS,
                          "target_lufs": TARGET_LUFS, "true_peak_ceiling_dbtp": TRUE_PEAK_CEILING_DBTP,
                          "chorus": False, "reverb": False},
        "timings_seconds": {},
        "limitations": ["Chord and phrase annotations are caller-supplied; the interface does not establish their musical review status.",
                        "Preservation and rendering checks do not measure genre quality or listener preference."],
    }
    try:
        report["backend"] = _backend()
        if replay is not None:
            for key in ("source_sha256", "annotation_sha256"):
                if report["inputs"][key] != replay["inputs"][key]:
                    raise ValueError(f"Replay input hash mismatch: {key}")
            if replay["backend"] != report["backend"]:
                raise ValueError("Replay arranger revision or source hashes differ.")
            for key, value in report["configuration"].items():
                if replay["configuration"].get(key) != value:
                    raise ValueError(f"Replay configuration differs: {key}")
        with TemporaryDirectory(prefix="csc475-workflow-") as folder:
            root = Path(folder)
            song, staged_annotation = _stage_song(root, source, annotation, melody_track, target_style)
            report["analysis"] = {"case_id": song.case_id, "source_style": song.source_style,
                                  "split": song.split, "bars": song.bars, "tempo_bpm": song.tempo,
                                  "duration_seconds": source.duration_seconds,
                                  "tracks": [asdict(track) for track in source.tracks],
                                  "annotation_provenance": annotation.metadata.get("provenance", ""),
                                  "annotation_review_verified_by_interface": False,
                                  "source_binding": "Uploaded source bytes; annotation midi_path rebound inside an isolated directory.",
                                  "melody_input": melody_diagnostics(source.data, melody_track)}
            report["timings_seconds"]["input_analysis"] = perf_counter() - started
            report["stage"] = "arrangement"
            tick = perf_counter()
            midi, trace = arrange(song, target_style, "adaptive", weights)
            report["timings_seconds"]["arrangement"] = perf_counter() - tick
            report["selection_trace"] = trace
            report["stage"] = "midi_validation"
            tick = perf_counter()
            output = root / song.case_id / "adaptive.mid"
            write_midi(midi, output, song.duration_beats, song.phrases)
            metrics, _ = measure(song, output, trace["melody_track"])
            audit = audit_case(staged_annotation, root, methods=("adaptive",))[0]
            report["validation"] = {"symbolic_metrics": metrics, "raw_midi_audit": audit}
            if not audit["technical_pass"] or not all(metrics[key] for key in (
                "melody_preserved", "duration_preserved", "phrase_markers_preserved",
                "tempo_preserved", "time_signature_preserved",
            )) or any(metrics[key] for key in (
                "harmony_pitch_class_violations", "register_violations", "event_bounds_violations",
            )):
                raise ValueError("The generated MIDI failed preservation or accompaniment constraints. See the run log.")
            transformed = load_midi(output.read_bytes(), f"{song.case_id}_{target_style}_adaptive.mid")
            validate_pair(source, transformed)
            report["timings_seconds"]["midi_write_and_validation"] = perf_counter() - tick
            report["stage"] = "visualization"
            tick = perf_counter()
            png, geometry = comparison_plot(song, transformed.data, target_style, trace["melody_track"])
            report["timings_seconds"]["visualization"] = perf_counter() - tick
            report["stage"] = "rendering"
            soundfont = settings.soundfont.expanduser().resolve()
            soundfont_hash = digest(soundfont.read_bytes())
            report["configuration"]["soundfont"] = {"filename": soundfont.name, "sha256": soundfont_hash}
            if replay is not None and replay["configuration"]["soundfont"]["sha256"] != soundfont_hash:
                raise ValueError("Replay SoundFont hash differs.")
            report["environment"] = {"python": sys.version, "platform": platform.platform(), "packages": {}}
            for package in ("mido", "numpy", "pretty_midi", "matplotlib", "streamlit"):
                try:
                    report["environment"]["packages"][package] = version(package)
                except PackageNotFoundError:
                    report["environment"]["packages"][package] = None
            for name, executable, flag in (("fluidsynth", settings.fluidsynth, "-V"), ("ffmpeg", settings.ffmpeg, "-version")):
                result = run_command([executable, flag])
                report["environment"][name] = {"executable": executable, "version_output": result.stdout + result.stderr}
            rendered, waves, limited = {}, {}, []
            for role, path in (("source", song.midi_path), ("transformed", output)):
                if digest(soundfont.read_bytes()) != soundfont_hash:
                    raise RenderError("SoundFont contents changed during the run.")
                wav = root / f"{role}.wav"
                result = render_midi(path, wav, soundfont, sample_rate=SAMPLE_RATE,
                                     fluidsynth=settings.fluidsynth, ffmpeg=settings.ffmpeg)
                waves[role] = wav.read_bytes()
                rendered[role] = {**asdict(result), "output_path": f"{role}.wav", "sha256": digest(waves[role])}
                if result.peak_limited:
                    limited.append(role)
            if digest(soundfont.read_bytes()) != soundfont_hash:
                raise RenderError("SoundFont contents changed during the run.")
            if rendered["source"]["audio"]["frames"] != rendered["transformed"]["audio"]["frames"]:
                raise RenderError("Source and transformed WAV lengths differ.")
            report["rendering"] = rendered
            report["timings_seconds"]["rendering"] = sum(x["elapsed_seconds"] for x in rendered.values())
            report["artifacts_sha256"] = {"transformed.mid": transformed.sha256, "comparison.png": digest(png),
                                            "comparison.json": digest(json_bytes(geometry)),
                                            **{f"{role}.wav": digest(data) for role, data in waves.items()}}
        report.update(status="pass", stage="complete")
        report["timings_seconds"]["total"] = perf_counter() - started
        # Upstream metrics can contain NumPy scalars. Keep UI state and exports JSON-native.
        report, geometry = json.loads(json_bytes(report)), json.loads(json_bytes(geometry))
        return WorkflowResult(source, annotation, transformed, PlaybackAssets(waves["source"], waves["transformed"], tuple(limited)), png, geometry, report)
    except (ValueError, KeyError, TypeError, IndexError, OSError, RuntimeError) as exc:
        report.update(status="failed", error={"type": type(exc).__name__, "message": str(exc)})
        report["timings_seconds"]["total"] = perf_counter() - started
        raise WorkflowError(str(exc), report) from exc


def export_files(result: WorkflowResult) -> dict[str, bytes]:
    return {
        "source.mid": result.source.data, "annotation.json": result.annotation.data,
        "transformed.mid": result.transformed.data,
        "source.wav": result.playback.source_wav, "transformed.wav": result.playback.transformed_wav,
        "comparison.png": result.comparison_png, "comparison.json": json_bytes(result.comparison_data),
        "run.json": json_bytes(result.report),
        "REPRODUCE.md": (
            "# Reproduce this run\n\nUse the project checkout and its demo dependencies. From this extracted run folder, run:\n\n"
            "```bash\npython -m workstreams.abdullah.workflow --source source.mid --annotation annotation.json "
            "--config run.json --soundfont /path/to/the/same.sf2 --output /path/to/a/new/output-folder\n```\n\n"
            "Run the command with the project on PYTHONPATH, or use absolute input paths from the project root. "
            "The replay checks input, backend and SoundFont hashes. Tool versions are in run.json; "
            "different synthesis versions can change WAV bytes. The annotation midi_path is rebound to the explicitly supplied source.\n"
        ).encode(),
    }


def bundle_bytes(result: WorkflowResult) -> bytes:
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in export_files(result).items():
            archive.writestr(name, data)
    return stream.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--annotation", type=Path, required=True)
    parser.add_argument("--config", type=Path, help="Replay a downloaded run.json with input/backend/SoundFont hash checks")
    parser.add_argument("--target-style", choices=("jazz", "rock"))
    parser.add_argument("--melody-track", type=int)
    parser.add_argument("--soundfont", type=Path, required=True)
    parser.add_argument("--fluidsynth", default="fluidsynth")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    # Never overwrite an existing run, including a failed one.
    args.output.mkdir(parents=True, exist_ok=False)
    command_stage, last_report = "input_loading", None
    try:
        source = load_midi(args.source.read_bytes(), args.source.name)
        annotation = load_annotation(args.annotation.read_bytes(), args.annotation.name)
        replay = json.loads(args.config.read_bytes()) if args.config else None
        config = replay["configuration"] if replay else {}
        melody = args.melody_track if args.melody_track is not None else config.get("melody_track", annotation.metadata["melody_track"])
        target = args.target_style or config.get("target_style") or ("jazz" if annotation.metadata["source_style"] == "rock" else "rock")
        weights = Weights(**config["weights"]) if "weights" in config else Weights()
        result = run_workflow(source, annotation, melody_track=melody, target_style=target,
                              settings=RendererSettings(args.soundfont, args.fluidsynth, args.ffmpeg),
                              weights=weights, replay=replay)
        command_stage, last_report = "export", result.report
        for name, data in export_files(result).items():
            (args.output / name).write_bytes(data)
        print(f"Complete: {result.report['analysis']['case_id']} → {target}; raw MIDI audit passed; output: {args.output}")
        return 0
    except (WorkflowError, ValueError, KeyError, TypeError, OSError) as exc:
        report = exc.report if isinstance(exc, WorkflowError) else {**(last_report or {}), "status": "failed", "stage": command_stage, "error": str(exc)}
        (args.output / "run.json").write_bytes(json_bytes(report))
        print(f"Workflow failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
