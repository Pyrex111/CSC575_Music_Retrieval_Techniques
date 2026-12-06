"""Drive the normal Streamlit app through uploaded and bundled complete runs."""
from importlib.util import find_spec
from io import BytesIO
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import sys

from test_abdullah_demo import FLUIDSYNTH, SOUNDFONT
from test_abdullah_workflow import HAS_AUDIO, HAS_WORKFLOW

HAS_UI = HAS_WORKFLOW and find_spec("streamlit") is not None
if HAS_UI:
    from streamlit.testing.v1 import AppTest
    import streamlit as st
    from workstreams.abdullah.workflow import json_bytes, load_example

APP = Path(__file__).resolve().parents[1] / "workstreams/abdullah/app.py"


def select(app, label, value):
    return next(widget for widget in app.selectbox if widget.label == label).select(value).run(timeout=30)


@unittest.skipUnless(HAS_UI, "Requires the demonstration interface dependencies")
class WorkflowWidgetTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {"CSC575_SOUNDFONT": str(SOUNDFONT),
            "CSC575_FLUIDSYNTH": FLUIDSYNTH, "CSC575_FFMPEG": "ffmpeg"})
        environment.start(); self.addCleanup(environment.stop)

    def bundled(self, case="rock_001"):
        app = AppTest.from_file(str(APP)).run(timeout=30)
        app.radio[1].set_value("Bundled examples").run(timeout=30)
        if case != "rock_001":
            select(app, "Example", case)
        return app

    def uploaded(self, case="jazz_008", annotation=None):
        source, supplied = load_example(case)
        app = AppTest.from_file(str(APP)).run(timeout=30)
        app.file_uploader[0].set_value((source.filename, source.data, "audio/midi")).run(timeout=30)
        app.file_uploader[1].set_value((supplied.filename, supplied.data if annotation is None else annotation, "application/json")).run(timeout=30)
        return app

    def test_examples_default_to_their_supplied_melody_and_opposite_target(self):
        for case, target in (("rock_001", "Jazz"), ("jazz_008", "Rock")):
            app = self.bundled(case)
            self.assertFalse(app.exception)
            _, annotation = load_example(case)
            self.assertEqual(next(w.value for w in app.selectbox if w.label == "Melody track"), annotation.metadata["melody_track"])
            self.assertEqual(next(w.value for w in app.selectbox if w.label == "Target style"), target)
            self.assertTrue(any("provisional" in widget.value for widget in app.info))

    def test_malformed_annotations_show_a_clear_error_and_disable_generation(self):
        app = self.uploaded(annotation=b"not JSON")
        self.assertFalse(app.exception)
        self.assertTrue(any("valid UTF-8 JSON" in widget.value for widget in app.error))
        self.assertTrue(app.button[0].disabled)
        self.assertEqual(len(app.get("audio")), 0)

    def test_mixed_melody_warning_is_visible_before_generation(self):
        stats = {"warning": "The arranger preserves this entire track, including any backing notes inside it."}
        with patch("workstreams.abdullah.melody_input.melody_diagnostics", return_value=stats):
            app = self.bundled()
        self.assertFalse(app.exception)
        self.assertTrue(any("backing notes inside it" in widget.value for widget in app.warning))

    def test_unsupported_annotation_content_produces_a_downloadable_failed_run(self):
        _, annotation = load_example("jazz_008")
        content = {**annotation.metadata, "chords": []}
        app = self.uploaded(annotation=json_bytes(content))
        if not HAS_AUDIO:
            self.skipTest("Requires available renderer settings to start the workflow")
        app.button[0].click().run(timeout=30)
        self.assertFalse(app.exception)
        self.assertIn("input_analysis", app.error[0].value)
        self.assertEqual(len(app.get("audio")), 0)
        self.assertEqual(app.session_state["failed_run"]["status"], "failed")
        self.assertTrue(any(button.label == "Download failed run log" for button in app.get("download_button")))

    @unittest.skipUnless(HAS_AUDIO, "Requires real synthesis tools")
    def test_both_directions_generate_players_piano_roll_and_exact_download_payloads(self):
        for case in ("rock_001", "jazz_008"):
            with self.subTest(case=case), patch("streamlit.download_button", wraps=st.download_button) as downloads:
                app = self.bundled(case)
                app.button[0].click().run(timeout=60)
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
                self.assertEqual(len(app.get("audio")), 2)
                self.assertEqual(len(app.image), 1)
                result = app.session_state["workflow_run"]["result"]
                self.assertEqual(result.report["analysis"]["case_id"], case)
                self.assertEqual(result.report["configuration"]["weights"]["style"], 1)
                self.assertEqual(result.report["configuration"]["weights"]["continuity"], 0.1)
                expected = {"Download source MIDI": result.source.data,
                            "Download transformed MIDI": result.transformed.data,
                            "Download source WAV": result.playback.source_wav,
                            "Download transformed WAV": result.playback.transformed_wav,
                            "Download piano roll": result.comparison_png,
                            "Download run log": json_bytes(result.report),
                            "Download run bundle": app.session_state["workflow_run"]["bundle"]}
                for label, data in expected.items():
                    call = [c for c in downloads.call_args_list if c.args[0] == label][-1]
                    self.assertEqual(call.args[1], data, label)
                self.assertTrue(all(not b.disabled and b.proto.ignore_rerun for b in app.get("download_button")))

    @unittest.skipUnless(HAS_AUDIO, "Requires real synthesis tools")
    def test_uploaded_source_and_annotations_complete_the_same_workflow(self):
        app = self.uploaded()
        app.button[0].click().run(timeout=60)
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        result = app.session_state["workflow_run"]["result"]
        source, annotation = load_example("jazz_008")
        self.assertEqual(result.source.data, source.data)
        self.assertEqual(result.annotation.data, annotation.data)
        self.assertTrue(result.report["validation"]["raw_midi_audit"]["technical_pass"])
        self.assertEqual(len(app.get("audio")), 2)

    @unittest.skipUnless(HAS_AUDIO, "Requires real synthesis tools")
    def test_annotation_and_source_changes_clear_all_old_outputs(self):
        app = self.uploaded()
        app.button[0].click().run(timeout=60)
        self.assertEqual(len(app.get("audio")), 2)
        app.file_uploader[1].set_value(("broken.json", b"{}", "application/json")).run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("audio")), 0)
        self.assertFalse(app.session_state.get("workflow_run"))
        # Source changes also reset the annotation upload.
        source, _ = load_example("rock_001")
        app.file_uploader[0].set_value((source.filename, source.data, "audio/midi")).run(timeout=30)
        self.assertIsNone(app.file_uploader[1].value)
        self.assertTrue(app.button[0].disabled)

    @unittest.skipUnless(HAS_AUDIO, "Requires real synthesis tools")
    def test_melody_target_renderer_and_mode_changes_invalidate_previous_results(self):
        for changed in ("melody", "target", "renderer", "mode"):
            with self.subTest(changed=changed):
                app = self.bundled()
                app.button[0].click().run(timeout=60)
                self.assertEqual(len(app.get("audio")), 2)
                if changed == "melody":
                    select(app, "Melody track", 0)
                    self.assertTrue(app.button[0].disabled)
                elif changed == "target":
                    select(app, "Target style", "Rock")
                elif changed == "renderer":
                    app.sidebar.text_input[0].set_value("/missing/bank.sf2").run(timeout=30)
                    self.assertTrue(app.button[0].disabled)
                else:
                    app.radio[0].set_value("Play prepared MIDI").run(timeout=30)
                self.assertEqual(len(app.get("audio")), 0)
                self.assertFalse(app.session_state.get("workflow_run"))

    @unittest.skipUnless(HAS_AUDIO, "Requires real synthesis tools")
    def test_render_failure_does_not_leave_a_success_result_or_old_audio(self):
        app = self.bundled()
        app.sidebar.text_input[2].set_value(sys.executable).run(timeout=30)
        app.button[0].click().run(timeout=60)
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertEqual(app.session_state["failed_run"]["stage"], "rendering")
        self.assertFalse(app.session_state.get("workflow_run"))
        self.assertEqual(len(app.get("audio")), 0)
