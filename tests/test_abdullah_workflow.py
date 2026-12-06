"""Exercise real shared-backend integration, error boundaries, exports, and replay."""
from copy import deepcopy
from dataclasses import replace
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave
import zipfile

from test_abdullah_demo import FLUIDSYNTH, SOUNDFONT, midi_bytes

HAS_WORKFLOW = all(find_spec(x) for x in ("pretty_midi", "matplotlib"))
if HAS_WORKFLOW:
    import pretty_midi
    from workstreams.abdullah.demo_backend import MidiInputError, RendererSettings, load_midi
    from workstreams.abdullah.piano_roll import comparison_plot
    from workstreams.abdullah import workflow
    from workstreams.taimoor.arranger import arrange
    from workstreams.taimoor.model import Phrase

HAS_AUDIO = HAS_WORKFLOW and SOUNDFONT.is_file() and shutil.which(FLUIDSYNTH) and shutil.which("ffmpeg")


def fixture():
    source = load_midi(midi_bytes(), "source.mid")
    value = {"schema_version": 1, "case_id": "test_case", "source_style": "rock", "split": "development",
             "midi_path": "source.mid", "melody_track": 0, "tempo_bpm": 120, "time_signature": [4, 4],
             "bars": 1, "chords": [{"root_pc": 0, "intervals": [0, 4, 7]}],
             "phrases": [{"label": "A", "start_bar": 0, "bars": 1}]}
    return source, value


@unittest.skipUnless(HAS_WORKFLOW, "Requires demonstration dependencies")
class WorkflowValidationTests(unittest.TestCase):
    def setUp(self):
        self.source, self.value = fixture()
        self.settings = RendererSettings(SOUNDFONT, FLUIDSYNTH)

    def annotation(self):
        return workflow.load_annotation(workflow.json_bytes(self.value), "annotations.json")

    def test_invalid_json_and_missing_or_incompatible_contract_fields(self):
        for value in (b"bad JSON", b"[]", b"{}", b'{"schema_version":2}', b'{"tempo_bpm":NaN}'):
            with self.subTest(value=value), self.assertRaises(MidiInputError):
                workflow.load_annotation(value, "bad.json")
        for key, value in (("schema_version", True), ("melody_track", True), ("source_style", "pop")):
            bad = {**self.value, key: value}
            with self.subTest(key=key), self.assertRaises(MidiInputError):
                workflow.load_annotation(workflow.json_bytes(bad), "bad.json")

    def test_chord_phrase_tempo_and_length_errors_have_failed_input_logs(self):
        for key, value in (("chords", []), ("phrases", []), ("tempo_bpm", 110), ("bars", 2)):
            self.value[key] = value
            with self.subTest(key=key), self.assertRaises(workflow.WorkflowError) as error:
                workflow.run_workflow(self.source, self.annotation(), melody_track=0, target_style="jazz", settings=self.settings)
            self.assertEqual(error.exception.report["status"], "failed")
            self.assertEqual(error.exception.report["stage"], "input_analysis")
            self.assertEqual(error.exception.report["inputs"]["source_sha256"], self.source.sha256)
            _, self.value = fixture()

    def test_melody_selection_must_match_supplied_annotations(self):
        source, annotation = workflow.load_example("rock_001")
        other = next(index for index in source.melody_indices if index != annotation.metadata["melody_track"])
        with self.assertRaisesRegex(workflow.WorkflowError, "does not match"):
            workflow.run_workflow(source, annotation, melody_track=other, target_style="jazz", settings=self.settings)

    def test_shared_backend_drift_is_not_silently_accepted(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "provenance.json"
            record = json.loads(workflow.PROVENANCE.read_text())
            record["files_sha256"]["workstreams/taimoor/model.py"] = "0" * 64
            path.write_text(json.dumps(record))
            with patch.object(workflow, "PROVENANCE", path), self.assertRaisesRegex(workflow.WorkflowError, "dependency changed"):
                workflow.run_workflow(self.source, self.annotation(), melody_track=0, target_style="jazz", settings=self.settings)

    def test_changed_melody_from_backend_stops_before_rendering(self):
        def damaged(*args, **kwargs):
            result, trace = arrange(*args, **kwargs)
            result.instruments[0].notes[0].pitch += 1
            return result, trace
        with patch.object(workflow, "arrange", side_effect=damaged), patch.object(workflow, "render_midi") as renderer:
            with self.assertRaisesRegex(workflow.WorkflowError, "failed preservation") as error:
                workflow.run_workflow(self.source, self.annotation(), melody_track=0, target_style="jazz", settings=self.settings)
            renderer.assert_not_called()
        self.assertEqual(error.exception.report["stage"], "midi_validation")
        self.assertGreater(error.exception.report["validation"]["raw_midi_audit"]["melody_event_differences"], 0)

    def test_numpy_metrics_produce_portable_json_numbers(self):
        import numpy as np
        decoded = json.loads(workflow.json_bytes({"program": np.int64(75), "score": np.float64(0.25)}))
        self.assertEqual(decoded, {"program": 75, "score": 0.25})
        with self.assertRaises(ValueError):
            workflow.json_bytes({"score": float("nan")})

    def test_piano_roll_highlights_nonfirst_source_melody_without_clipping_high_notes(self):
        source, transformed = pretty_midi.PrettyMIDI(initial_tempo=120), pretty_midi.PrettyMIDI(initial_tempo=120)
        for pitch, midi in ((48, source), (112, source), (112, transformed), (60, transformed)):
            instrument = pretty_midi.Instrument(0)
            instrument.notes = [pretty_midi.Note(80, pitch, 0, 2)]
            midi.instruments.append(instrument)
        song = SimpleNamespace(midi=source, melody_track=1, seconds_per_beat=0.5, duration_beats=16,
                               phrases=(Phrase("A", 0, 2), Phrase("B", 2, 2)), bars=4,
                               case_id="high_melody", source_style="rock")
        buffer = BytesIO(); transformed.write(buffer)
        png, data = comparison_plot(song, buffer.getvalue(), "jazz")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        for panel in data["panels"]:
            self.assertEqual([n["pitch"] for n in panel["notes"] if n["role"] == "melody"], [112])
        self.assertGreater(data["pitch_limits"][1], 112)
        self.assertEqual(data["phrase_boundaries"][1], {"label": "B", "start_beat": 8, "end_beat": 16})


@unittest.skipUnless(HAS_AUDIO, "Requires actual FluidSynth, FFmpeg and SoundFont")
class CompleteWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = RendererSettings(SOUNDFONT, FLUIDSYNTH)
        cls.results = {}
        for case, target in (("rock_001", "jazz"), ("jazz_008", "rock")):
            source, annotation = workflow.load_example(case)
            cls.results[case] = workflow.run_workflow(source, annotation,
                melody_track=annotation.metadata["melody_track"], target_style=target, settings=cls.settings)

    def test_implicit_default_tempo_and_meter_remain_supported(self):
        import mido
        original, value = fixture()
        annotation = workflow.load_annotation(workflow.json_bytes(value), "annotation.json")
        for message_type in ("set_tempo", "time_signature"):
            raw = mido.MidiFile(file=BytesIO(original.data))
            raw.tracks[0][:] = [m for m in raw.tracks[0] if m.type != message_type]
            buffer = BytesIO(); raw.save(file=buffer)
            source = load_midi(buffer.getvalue(), "implicit.mid")
            with self.subTest(message_type=message_type):
                result = workflow.run_workflow(source, annotation, melody_track=0, target_style="jazz", settings=self.settings)
                self.assertTrue(result.report["validation"]["raw_midi_audit"]["technical_pass"])

    def test_both_directions_preserve_melody_and_pass_raw_audits_and_matched_rendering(self):
        for case, result in self.results.items():
            with self.subTest(case=case):
                self.assertEqual(result.report["status"], "pass")
                audit = result.report["validation"]["raw_midi_audit"]
                self.assertTrue(audit["technical_pass"])
                self.assertEqual(audit["melody_event_differences"], 0)
                self.assertFalse(result.report["analysis"]["annotation_review_verified_by_interface"])
                frames = []
                for data in (result.playback.source_wav, result.playback.transformed_wav):
                    with wave.open(BytesIO(data), "rb") as audio:
                        self.assertEqual((audio.getnchannels(), audio.getsampwidth(), audio.getframerate()), (2, 2, 44100))
                        frames.append(audio.getnframes())
                self.assertEqual(frames[0], frames[1])
                for rendered in result.report["rendering"].values():
                    self.assertTrue(rendered["audio"]["finite_samples"])
                    self.assertEqual(rendered["audio"]["clipped_samples"], 0)
                    self.assertTrue(rendered["loudness_matched"] or rendered["peak_limited"])

    def test_bundle_preserves_exact_inputs_and_recorded_output_payloads(self):
        for result in self.results.values():
            with zipfile.ZipFile(BytesIO(workflow.bundle_bytes(result))) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(archive.read("source.mid"), result.source.data)
                self.assertEqual(archive.read("annotation.json"), result.annotation.data)
                self.assertEqual(archive.read("transformed.mid"), result.transformed.data)
                for name, expected in result.report["artifacts_sha256"].items():
                    self.assertEqual(workflow.digest(archive.read(name)), expected, name)
                self.assertEqual(json.loads(archive.read("run.json"))["status"], "pass")
                self.assertIn(b"--config run.json", archive.read("REPRODUCE.md"))

    def test_replay_checks_input_identity_before_generation(self):
        result = self.results["rock_001"]
        replay = deepcopy(result.report)
        replay["inputs"]["source_sha256"] = "0" * 64
        with patch.object(workflow, "arrange") as arranger, self.assertRaisesRegex(workflow.WorkflowError, "input hash mismatch"):
            workflow.run_workflow(result.source, result.annotation,
                melody_track=result.report["configuration"]["melody_track"], target_style="jazz", settings=self.settings, replay=replay)
        arranger.assert_not_called()

    def test_downloaded_run_replays_via_real_cli_with_identical_midi(self):
        result = self.results["jazz_008"]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, data in workflow.export_files(result).items():
                (root / name).write_bytes(data)
            code = workflow.main(["--source", str(root / "source.mid"), "--annotation", str(root / "annotation.json"),
                                  "--config", str(root / "run.json"), "--soundfont", str(SOUNDFONT),
                                  "--fluidsynth", FLUIDSYNTH, "--output", str(root / "replay")])
            self.assertEqual(code, 0)
            self.assertEqual((root / "replay/transformed.mid").read_bytes(), result.transformed.data)

    def test_renderer_failure_retains_a_failed_log_with_no_successful_run(self):
        source, value = fixture()
        annotation = workflow.load_annotation(workflow.json_bytes(value), "annotations.json")
        with self.assertRaises(workflow.WorkflowError) as error:
            workflow.run_workflow(source, annotation, melody_track=0, target_style="jazz",
                                  settings=RendererSettings(SOUNDFONT, "missing_csc475_fluidsynth"))
        report = error.exception.report
        self.assertEqual((report["status"], report["stage"]), ("failed", "rendering"))
        self.assertIn("selection_trace", report)
        self.assertIn("Executable not found", report["error"]["message"])
