"""Streamlit interface for supplied-annotation arrangement and prepared playback."""
from pathlib import Path
import os
import shutil

import streamlit as st

from workstreams.abdullah.demo_backend import (
    MidiInputError, RendererSettings, load_midi, render_playback, validate_pair,
)
from workstreams.abdullah.render import RenderError
from workstreams.abdullah.presentation import presentation_weights
from workstreams.abdullah.melody_input import melody_diagnostics
from workstreams.abdullah.workflow import (
    EXAMPLE_CASES, EXAMPLES, WorkflowError, bundle_bytes, json_bytes,
    load_annotation, load_example, run_workflow,
)


def clear_outputs():
    for name in ("playback", "workflow_run", "failed_run"):
        st.session_state.pop(name, None)


def set_context(context):
    if st.session_state.get("result_context") != context:
        clear_outputs()
        st.session_state["result_context"] = context


def media_controls(source, transformed, assets, target_style):
    source_column, transformed_column = st.columns(2)
    with source_column:
        st.subheader("Source")
        if assets is not None:
            st.audio(assets.source_wav, format="audio/wav", alt="Source MIDI rendered as audio")
        st.download_button("Download source MIDI", source.data, file_name=source.filename,
                           mime="audio/midi", on_click="ignore", width="stretch")
        st.download_button("Download source WAV", assets.source_wav if assets else b"",
                           file_name=f"{Path(source.filename).stem}_source.wav", mime="audio/wav",
                           disabled=assets is None, on_click="ignore", width="stretch")
    with transformed_column:
        st.subheader("Transformed")
        if assets is not None and assets.transformed_wav is not None:
            st.audio(assets.transformed_wav, format="audio/wav", alt="Transformed MIDI rendered as audio")
        st.download_button("Download transformed MIDI", transformed.data if transformed else b"",
                           file_name=transformed.filename if transformed else "transformed.mid", mime="audio/midi",
                           disabled=transformed is None, on_click="ignore", width="stretch")
        st.download_button("Download transformed WAV", assets.transformed_wav if assets and assets.transformed_wav else b"",
                           file_name=f"{Path(source.filename).stem}_{target_style}.wav", mime="audio/wav",
                           disabled=assets is None or assets.transformed_wav is None,
                           on_click="ignore", width="stretch")
    if assets is not None and assets.peak_limited_outputs:
        st.warning("A preview is below the target loudness because it reached the peak limit.")


def prepared_playback(source, melody_track, target_style, settings, identity, ready, input_mode, example):
    transformed, valid_pair = None, True
    try:
        if input_mode == "Bundled examples":
            expected = "jazz" if example == "rock_001" else "rock"
            if target_style != expected:
                raise MidiInputError(f"The bundled prepared output targets {expected.title()}. Choose that target or generate a new arrangement.")
            transformed = load_midi((EXAMPLES / example / "adaptive.mid").read_bytes(), f"{example}_adaptive.mid")
        else:
            upload = st.file_uploader("Prepared transformed MIDI", type=["mid", "midi"],
                                      key=f"transformed_{source.sha256}_{melody_track}_{target_style}",
                                      help="Load the backend export for this source, melody selection, and target style.")
            if upload is not None:
                transformed = load_midi(upload.getvalue(), upload.name)
        if transformed is not None:
            validate_pair(source, transformed)
    except (MidiInputError, OSError) as exc:
        clear_outputs()
        st.error(str(exc))
        transformed, valid_pair = None, False
    context = ("prepared", input_mode, source.filename, source.sha256, melody_track,
               target_style, transformed.sha256 if transformed else None, identity)
    set_context(context)
    if not ready:
        st.warning("Set an existing SoundFont file and available renderer paths in Audio rendering to prepare playback.")
    if st.button("Prepare playback", type="primary", disabled=not ready or not valid_pair):
        clear_outputs()
        try:
            with st.spinner("Preparing WAV audio…"):
                assets = render_playback(source, transformed, melody_track=melody_track,
                                         target_style=target_style, settings=settings)
            st.session_state["playback"] = {"key": context, "assets": assets}
        except (RenderError, OSError, MidiInputError) as exc:
            st.error(f"Playback could not be prepared. {exc}")
    saved = st.session_state.get("playback")
    if transformed is None and valid_pair:
        st.caption("Load a prepared transformed MIDI to enable its playback and downloads.")
    media_controls(source, transformed, saved["assets"] if saved else None, target_style)


def automatic_arrangement(source, annotation, annotation_error, melody_track, target_style,
                          settings, identity, ready, input_mode):
    try:
        weights = presentation_weights()
    except (OSError, ValueError, KeyError) as exc:
        clear_outputs()
        st.error(f"The locked presentation settings could not be loaded. {exc}")
        return
    if annotation is None and not annotation_error:
        st.info("Supply the excerpt's version-1 chord and phrase annotations, or choose a bundled example.")
    selection_matches = annotation is not None and annotation.metadata["melody_track"] == melody_track
    if annotation is not None and not selection_matches:
        st.error("The selected melody track does not match the supplied annotations. Supply annotations for that track.")
    context = ("automatic", input_mode, source.filename, source.sha256,
               (annotation.filename, annotation.sha256) if annotation else None,
               melody_track, target_style, identity,
               weights.style, weights.continuity, weights.max_states)
    set_context(context)
    if not ready:
        st.warning("Set an existing SoundFont file and available renderer paths in Audio rendering to transform and render.")
    if annotation is not None:
        with st.expander("Supplied chords and phrases"):
            st.write({"Case": annotation.metadata["case_id"], "Source style": annotation.metadata["source_style"],
                      "Bars": annotation.metadata["bars"], "Split": annotation.metadata["split"]})
            st.caption(annotation.metadata.get("provenance", "No annotation provenance supplied."))
            st.json({"chords": annotation.metadata["chords"], "phrases": annotation.metadata["phrases"]})
    if st.button("Transform and render", type="primary",
                 disabled=not ready or not selection_matches or annotation_error):
        clear_outputs()
        try:
            with st.spinner("Arranging, checking preservation, and preparing audio…"):
                result = run_workflow(source, annotation, melody_track=melody_track,
                                      target_style=target_style, settings=settings, weights=weights)
                bundle = bundle_bytes(result)
            st.session_state["workflow_run"] = {"result": result, "bundle": bundle}
        except WorkflowError as exc:
            st.session_state["failed_run"] = exc.report
    saved = st.session_state.get("workflow_run")
    failure = st.session_state.get("failed_run")
    if failure is not None:
        st.error(f"The workflow stopped during {failure['stage']}: {failure['error']['message']}")
        st.download_button("Download failed run log", json_bytes(failure), file_name="failed_run.json",
                           mime="application/json", on_click="ignore")
    if saved is not None:
        result = saved["result"]
        st.success("Arrangement, preservation checks, and audio rendering completed.")
        st.subheader("Melody and accompaniment comparison")
        st.image(result.comparison_png, width="stretch")
        st.caption("Blue: preserved melody · Orange: pitched accompaniment · Phrase labels and bar positions align in both panels. Drums are omitted from this pitch view.")
        media_controls(source, result.transformed, result.playback, target_style)
        st.download_button("Download run bundle", saved["bundle"],
                           file_name=f"{annotation.metadata['case_id']}_{target_style}_run.zip",
                           mime="application/zip", on_click="ignore", width="stretch")
        st.download_button("Download run log", json_bytes(result.report), file_name="run.json",
                           mime="application/json", on_click="ignore")
        st.download_button("Download piano roll", result.comparison_png, file_name="comparison.png",
                           mime="image/png", on_click="ignore")
        with st.expander("Run details and reproduction"):
            st.caption("The bundle contains the exact inputs, transformed MIDI, both WAVs, piano roll, configuration, checks, and replay instructions.")
            st.json(result.report)
    else:
        media_controls(source, None, None, target_style)


def main() -> None:
    st.set_page_config(page_title="Cross-Genre Song Transformer", page_icon="🎵", layout="wide")
    st.title("Cross-Genre Song Transformer")
    st.caption("Rearrange the accompaniment while preserving the selected melody and supplied phrase layout.")
    with st.sidebar:
        st.header("Audio rendering")
        soundfont = st.text_input("SoundFont file", value=os.environ.get("CSC575_SOUNDFONT", "/usr/share/sounds/sf2/TimGM6mb.sf2"))
        with st.expander("Renderer paths"):
            fluidsynth = st.text_input("FluidSynth", value=os.environ.get("CSC575_FLUIDSYNTH", "fluidsynth"))
            ffmpeg = st.text_input("FFmpeg", value=os.environ.get("CSC575_FFMPEG", "ffmpeg"))
        st.caption("44.1 kHz stereo WAV · Same SoundFont and loudness procedure for both previews")
    settings = RendererSettings(Path(soundfont), fluidsynth, ffmpeg)
    try:
        identity = settings.identity()
    except OSError:
        identity = soundfont, None, fluidsynth, ffmpeg
    ready = bool(soundfont.strip()) and identity[1] is not None and shutil.which(fluidsynth) is not None and shutil.which(ffmpeg) is not None

    mode = st.radio("Workflow", ("Generate arrangement", "Play prepared MIDI"), horizontal=True, key="workflow_mode")
    input_mode = st.radio("MIDI input", ("Upload files", "Bundled examples"), horizontal=True, key="input_mode")
    annotation, annotation_error, example = None, False, None
    try:
        if input_mode == "Bundled examples":
            example = st.selectbox("Example", tuple(EXAMPLE_CASES), format_func=EXAMPLE_CASES.get, key="example_case")
            source, annotation = load_example(example)
            st.info("These are development examples with provisional musical annotations. Technical preservation checks do not establish genre quality.")
        else:
            uploaded = st.file_uploader("Source MIDI", type=["mid", "midi"], key="source_upload")
            if uploaded is None:
                clear_outputs()
                st.info("Load a constant-tempo, 4/4 MIDI excerpt to choose its melody track and target style.")
                return
            source = load_midi(uploaded.getvalue(), uploaded.name)
            if mode == "Generate arrangement":
                upload = st.file_uploader("Chord and phrase annotations", type=["json"], key=f"annotation_{source.sha256}")
                if upload is not None:
                    try:
                        annotation = load_annotation(upload.getvalue(), upload.name)
                    except MidiInputError as exc:
                        annotation_error = True
                        st.error(str(exc))
    except (MidiInputError, OSError) as exc:
        clear_outputs()
        st.error(str(exc))
        return

    st.caption(f"{source.filename} · {source.duration_seconds:.2f} s · {source.tempo_bpm:.2f} BPM · 4/4")
    annotation_key = annotation.sha256 if annotation is not None else "unannotated"
    default_index = annotation.metadata["melody_track"] if annotation is not None else source.melody_indices[0]
    if default_index not in source.melody_indices:
        default_index = source.melody_indices[0]
    melody_column, style_column = st.columns(2)
    with melody_column:
        melody_track = st.selectbox("Melody track", source.melody_indices,
                                   index=source.melody_indices.index(default_index),
                                   format_func=lambda index: source.tracks[index].label,
                                   key=f"melody_{source.sha256}_{annotation_key}",
                                   help="Uses the backend's PrettyMIDI instrument list. Drum and empty tracks are excluded.")
    with style_column:
        default_style = "Rock" if annotation is not None and annotation.metadata["source_style"] == "jazz" else "Jazz"
        target_style = st.selectbox("Target style", ("Jazz", "Rock"), index=("Jazz", "Rock").index(default_style),
                                    key=f"target_{source.sha256}_{annotation_key}").lower()
    with st.expander("MIDI tracks"):
        st.dataframe([{"Index": track.index, "Name": track.name or "Unnamed", "Program": track.program,
                       "Drums": track.is_drum, "Notes": track.note_count} for track in source.tracks],
                     hide_index=True, width="stretch")
    diagnostics = melody_diagnostics(source.data, melody_track)
    if diagnostics["warning"]:
        st.warning(diagnostics["warning"])
    st.caption("The selected track is preserved in full. Chords and phrases follow the supplied annotations; "
               "the app does not verify that they match the original song.")
    if mode == "Play prepared MIDI":
        prepared_playback(source, melody_track, target_style, settings, identity, ready, input_mode, example)
    else:
        automatic_arrangement(source, annotation, annotation_error, melody_track, target_style,
                              settings, identity, ready, input_mode)


if __name__ == "__main__":
    main()
