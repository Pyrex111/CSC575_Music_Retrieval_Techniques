import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pretty_midi

from annotation_adapter import prepare_annotation
from style_features import extract_style_features


project_dir = Path(__file__).resolve().parents[2]
data_dir = project_dir / "Data" / "excerpts"

model_dir = (
    Path.home()
    / "Downloads"
    / "CSC575_Music_Retrieval_Techniques-taimoor-final-evaluation-integration"
    / "CSC575_Music_Retrieval_Techniques-taimoor-final-evaluation-integration"
    / "results"
    / "local"
    / "advanced_retry"
)

ONSET_FEATURES = [
    "onset_position_0",
    "onset_position_1",
    "onset_position_2",
    "onset_position_3"
]


def load_development_model():
    model_path = model_dir / "development_model.joblib"
    manifest_path = model_dir / "model_manifest.json"

    with open(manifest_path, encoding="utf-8") as file:
        manifest = json.load(file)

    model_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    assert model_hash == manifest["model_sha256"]

    model = joblib.load(model_path)
    feature_names = list(model.feature_names_in_)

    assert len(feature_names) == 21
    assert set(model.classes_) == {"jazz", "rock"}

    print("Development model loaded successfully")
    print("Model checksum: PASSED")
    print("Feature order:", feature_names)
    print("Model classes:", model.classes_)

    return model, feature_names, manifest


def feature_frame(features, feature_names):
    assert set(features) == set(feature_names)

    values = pd.DataFrame(
        [[features[name] for name in feature_names]],
        columns=feature_names
    )

    assert np.isfinite(values.to_numpy()).all()

    return values


def get_probabilities(model, feature_names, features):
    values = feature_frame(features, feature_names)
    probabilities = model.predict_proba(values)[0]

    assert np.isfinite(probabilities).all()
    assert np.all((probabilities >= 0) & (probabilities <= 1))
    assert np.isclose(probabilities.sum(), 1.0)

    return dict(zip(model.classes_, probabilities))


def print_probabilities(label, probabilities, reference=None):
    print(f"\n{label}")

    for genre in ["jazz", "rock"]:
        probability = probabilities[genre]
        print(f"P({genre}): {probability:.6f}")

        if reference is not None:
            difference = probability - reference[genre]
            print(f"Change in P({genre}): {difference:+.6f}")

    predicted = max(probabilities, key=probabilities.get)
    print(f"Predicted genre: {predicted}")

    if reference is not None:
        original_prediction = max(reference, key=reference.get)
        print(f"Prediction changed: {predicted != original_prediction}")


def compare_features(original, modified, tolerance=1e-6):
    changed = []

    for name in original:
        if abs(original[name] - modified[name]) > tolerance:
            changed.append(name)

            print(
                f"{name}: "
                f"{original[name]:.6f} -> "
                f"{modified[name]:.6f}"
            )

    print(f"Unchanged features: {len(original) - len(changed)}/21")
    print(f"Changed features: {len(changed)}/21")
    print(f"Changed feature names: {changed}")

    return changed


def modify_tempo(midi, tempo, factor):
    modified = deepcopy(midi)
    original_end = modified.get_end_time()

    modified.adjust_times(
        [0, original_end],
        [0, original_end / factor]
    )

    _, actual_tempos = modified.get_tempo_changes()

    assert np.allclose(
        actual_tempos, tempo * factor, atol=0.1, rtol=0
    )

    return modified


def test_instrument_control(
    midi, melody_index, original_features,
    model, feature_names, original_probabilities
):
    print("\nInstrument identity control")

    for i, instrument in enumerate(midi.instruments):
        print(
            f"Track {i}: Program {instrument.program}, "
            f"Drum: {instrument.is_drum}, "
            f"Notes: {len(instrument.notes)}, "
            f"Melody: {i == melody_index}"
        )

    for program in [0, 27, 33]:
        modified = deepcopy(midi)

        for i, instrument in enumerate(modified.instruments):
            if i != melody_index and not instrument.is_drum:
                instrument.program = program

        features = extract_style_features(modified, melody_index)

        print(
            f"\nProgram {program}: "
            f"{pretty_midi.program_to_instrument_name(program)}"
        )

        compare_features(original_features, features, tolerance=1e-8)

        probabilities = get_probabilities(
            model, feature_names, features
        )

        print_probabilities(
            "Instrument substitution probabilities",
            probabilities,
            original_probabilities
        )


def test_tempo_control(
    midi, melody_index, tempo, original_features,
    model, feature_names, original_probabilities
):
    print("\nTempo dependence control")
    print(f"Original tempo: {tempo:.4f} BPM")

    for factor in [0.75, 1.25, 1.5]:
        modified = modify_tempo(midi, tempo, factor)
        _, actual_tempos = modified.get_tempo_changes()

        features = extract_style_features(modified, melody_index)

        print(f"\nTempo factor: {factor}")
        print(f"Expected tempo: {tempo * factor:.4f} BPM")
        print(f"Actual tempo values: {actual_tempos}")

        compare_features(original_features, features)

        probabilities = get_probabilities(
            model, feature_names, features
        )

        print_probabilities(
            "Tempo modification probabilities",
            probabilities,
            original_probabilities
        )


def extract_phrase(midi, start, end, tempo):
    phrase = pretty_midi.PrettyMIDI(initial_tempo=tempo)

    for instrument in midi.instruments:
        new_instrument = pretty_midi.Instrument(
            program=instrument.program,
            is_drum=instrument.is_drum,
            name=instrument.name
        )

        for note in instrument.notes:
            if note.end > start and note.start < end:
                note_start = max(note.start, start) - start
                note_end = min(note.end, end) - start

                if note_end > note_start:
                    new_instrument.notes.append(
                        pretty_midi.Note(
                            velocity=note.velocity,
                            pitch=note.pitch,
                            start=note_start,
                            end=note_end
                        )
                    )

        phrase.instruments.append(new_instrument)

    return phrase


def anchored_features(midi, melody_index, duration):
    if not np.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid phrase duration")

    anchored = deepcopy(midi)

    if anchored.get_end_time() > duration + 1e-6:
        raise ValueError("MIDI exceeds expected duration")

    anchored.text_events.append(
        pretty_midi.Text("descriptor_duration_anchor", duration)
    )

    assert np.isclose(
        anchored.get_end_time(), duration, atol=1e-6, rtol=0
    )

    features = extract_style_features(anchored, melody_index)

    assert len(features) == 21
    assert np.isfinite(list(features.values())).all()

    return features


def test_phrase_control(
    midi, melody_index, tempo, boundaries, original_features,
    model, feature_names, original_probabilities
):
    print("\nShort phrase and fixed-duration control")
    print(f"Full excerpt duration: {boundaries[-1]:.4f}")

    natural_vectors = []
    fixed_vectors = []

    natural_probabilities = []
    fixed_probabilities = []

    changed_phrases = 0
    changed_descriptors = set()

    for i, (start, end) in enumerate(
        zip(boundaries[:-1], boundaries[1:]), start=1
    ):
        duration = end - start
        phrase = extract_phrase(midi, start, end, tempo)

        natural = extract_style_features(phrase, melody_index)
        fixed = anchored_features(phrase, melody_index, duration)

        assert len(natural) == 21
        assert np.isfinite(list(natural.values())).all()

        print(f"\nPhrase {i}")
        print(f"Expected duration: {duration:.6f}")
        print(f"MIDI end time: {phrase.get_end_time():.6f}")
        print(
            f"Duration difference: "
            f"{duration - phrase.get_end_time():.6f}"
        )
        print(f"Number of features: {len(natural)}")

        print("\nNatural vs fixed-duration features:")
        changed = compare_features(natural, fixed)

        if changed:
            changed_phrases += 1
            changed_descriptors.update(changed)

        natural_vectors.append(
            [natural[name] for name in feature_names]
        )

        fixed_vectors.append(
            [fixed[name] for name in feature_names]
        )

        natural_scores = get_probabilities(
            model, feature_names, natural
        )

        fixed_scores = get_probabilities(
            model, feature_names, fixed
        )

        natural_probabilities.append(natural_scores)
        fixed_probabilities.append(fixed_scores)

        print_probabilities(
            "Natural phrase vs full excerpt",
            natural_scores,
            original_probabilities
        )

        print_probabilities(
            "Fixed-duration phrase vs natural phrase",
            fixed_scores,
            natural_scores
        )

    natural_vectors = np.asarray(natural_vectors)
    fixed_vectors = np.asarray(fixed_vectors)

    print("\nFull excerpt vs natural phrase feature summary")

    for i, name in enumerate(feature_names):
        values = natural_vectors[:, i]

        print(
            f"{name}: "
            f"full={original_features[name]:.6f}, "
            f"mean={values.mean():.6f}, "
            f"std={values.std():.6f}, "
            f"min={values.min():.6f}, "
            f"max={values.max():.6f}"
        )

    print("\nNatural vs fixed-duration feature summary")

    for i, name in enumerate(feature_names):
        natural_mean = natural_vectors[:, i].mean()
        fixed_mean = fixed_vectors[:, i].mean()

        print(
            f"{name}: "
            f"natural={natural_mean:.6f}, "
            f"fixed={fixed_mean:.6f}, "
            f"difference={fixed_mean - natural_mean:+.6f}"
        )

    print(
        f"\nPhrases affected by duration anchoring: "
        f"{changed_phrases}/{len(natural_vectors)}"
    )
    print(f"Changed descriptors: {sorted(changed_descriptors)}")

    print("\nPhrase probability summary")

    for genre in ["jazz", "rock"]:
        natural = np.array([
            scores[genre] for scores in natural_probabilities
        ])

        fixed = np.array([
            scores[genre] for scores in fixed_probabilities
        ])

        print(f"\nGenre: {genre}")
        print(f"Full excerpt: {original_probabilities[genre]:.6f}")
        print(f"Natural phrase mean: {natural.mean():.6f}")
        print(f"Natural phrase std: {natural.std():.6f}")
        print(f"Natural phrase min: {natural.min():.6f}")
        print(f"Natural phrase max: {natural.max():.6f}")
        print(f"Fixed-duration phrase mean: {fixed.mean():.6f}")
        print(f"Fixed-duration phrase std: {fixed.std():.6f}")

        print(
            f"Mean absolute phrase vs full difference: "
            f"{np.abs(natural - original_probabilities[genre]).mean():.6f}"
        )

        print(
            f"Mean absolute anchoring difference: "
            f"{np.abs(fixed - natural).mean():.6f}"
        )

        print(
            f"Maximum absolute anchoring difference: "
            f"{np.abs(fixed - natural).max():.6f}"
        )

        natural_ranking = np.argsort(-natural, kind="stable") + 1
        fixed_ranking = np.argsort(-fixed, kind="stable") + 1

        print(f"Natural phrase ranking: {natural_ranking.tolist()}")
        print(f"Fixed-duration ranking: {fixed_ranking.tolist()}")

        print(
            f"Ranking changed: "
            f"{not np.array_equal(natural_ranking, fixed_ranking)}"
        )

    full_prediction = max(
        original_probabilities, key=original_probabilities.get
    )

    natural_changes = sum(
        max(scores, key=scores.get) != full_prediction
        for scores in natural_probabilities
    )

    anchoring_changes = sum(
        max(natural, key=natural.get) != max(fixed, key=fixed.get)
        for natural, fixed in zip(
            natural_probabilities, fixed_probabilities
        )
    )

    print(
        f"\nPhrase predictions differing from full excerpt: "
        f"{natural_changes}/{len(natural_probabilities)}"
    )

    print(
        f"Predictions changed by duration anchoring: "
        f"{anchoring_changes}/{len(natural_probabilities)}"
    )


def get_log_odds(model, feature_names, features, genre):
    values = feature_frame(features, feature_names)
    score = float(model.decision_function(values)[0])

    if genre == model.classes_[1]:
        return score

    if genre == model.classes_[0]:
        return -score

    raise ValueError("Unknown genre")


def investigate_onset(
    label, original, modified, model, feature_names, source_genre
):
    restored = modified.copy()
    onset_only = original.copy()

    for name in ONSET_FEATURES:
        restored[name] = original[name]
        onset_only[name] = modified[name]

    conditions = {
        "Original": original,
        "Modified": modified,
        "Onset restored": restored,
        "Onset only modified": onset_only
    }

    probabilities = {}
    predictions = {}
    log_odds = {}

    print(f"\n{label}")

    for name in ONSET_FEATURES:
        print(
            f"{name}: "
            f"{original[name]:.6f} -> {modified[name]:.6f}"
        )

    print("\nProbability comparison")

    for condition, features in conditions.items():
        scores = get_probabilities(
            model, feature_names, features
        )

        probabilities[condition] = scores[source_genre]
        predictions[condition] = max(scores, key=scores.get)

        log_odds[condition] = get_log_odds(
            model, feature_names, features, source_genre
        )

        print(
            f"{condition}: "
            f"P(jazz)={scores['jazz']:.6f}, "
            f"P(rock)={scores['rock']:.6f}, "
            f"prediction={predictions[condition]}"
        )

    original_probability = probabilities["Original"]
    modified_probability = probabilities["Modified"]
    restored_probability = probabilities["Onset restored"]

    original_difference = abs(
        modified_probability - original_probability
    )

    remaining_difference = abs(
        restored_probability - original_probability
    )

    print(
        f"\nOriginal probability difference: "
        f"{original_difference:.6f}"
    )

    print(
        f"Remaining difference after onset restoration: "
        f"{remaining_difference:.6f}"
    )

    if original_difference > 1e-8:
        recovery = (
            1 - remaining_difference / original_difference
        ) * 100

        print(f"Probability difference reduced by: {recovery:.2f}%")
    else:
        print("Probability difference reduced by: N/A")

    total_change = (
        log_odds["Modified"] - log_odds["Original"]
    )

    onset_change = (
        log_odds["Modified"] - log_odds["Onset restored"]
    )

    other_change = (
        log_odds["Onset restored"] - log_odds["Original"]
    )

    reverse_onset_change = (
        log_odds["Onset only modified"] - log_odds["Original"]
    )

    assert np.isclose(
        total_change,
        onset_change + other_change,
        atol=1e-8
    )

    assert np.isclose(
        onset_change,
        reverse_onset_change,
        atol=1e-8
    )

    print(f"\nLog-odds changes for {source_genre}")
    print(f"Total change: {total_change:+.6f}")
    print(f"Onset contribution: {onset_change:+.6f}")
    print(f"Other feature contribution: {other_change:+.6f}")

    contribution_sum = abs(onset_change) + abs(other_change)

    if contribution_sum > 1e-8:
        onset_share = abs(onset_change) / contribution_sum * 100
        print(f"Onset share of absolute contributions: {onset_share:.2f}%")
    else:
        print("Onset share of absolute contributions: N/A")

    changed = predictions["Modified"] != predictions["Original"]

    recovered = (
        changed
        and predictions["Onset restored"] == predictions["Original"]
    )

    onset_only_changed = (
        predictions["Onset only modified"] != predictions["Original"]
    )

    print(f"Modified prediction changed: {changed}")
    print(f"Original prediction recovered: {recovered}")
    print(f"Onset-only prediction changed: {onset_only_changed}")

    return {
        "changed": changed,
        "recovered": recovered,
        "onset_only_changed": onset_only_changed,
        "original_difference": original_difference,
        "remaining_difference": remaining_difference,
        "onset_contribution": onset_change,
        "other_contribution": other_change
    }


def summarize_onset_results(results, label):
    changed = sum(result["changed"] for result in results)

    recovered = sum(
        result["recovered"] for result in results
    )

    onset_only_changed = sum(
        result["onset_only_changed"] for result in results
    )

    original_difference = np.mean([
        result["original_difference"] for result in results
    ])

    remaining_difference = np.mean([
        result["remaining_difference"] for result in results
    ])

    mean_onset = np.mean([
        abs(result["onset_contribution"]) for result in results
    ])

    mean_other = np.mean([
        abs(result["other_contribution"]) for result in results
    ])

    print(f"\n{label} summary")
    print(f"Conditions evaluated: {len(results)}")
    print(f"Modified predictions changed: {changed}/{len(results)}")
    print(f"Changed predictions recovered: {recovered}/{changed}")

    print(
        f"Onset-only prediction changes: "
        f"{onset_only_changed}/{len(results)}"
    )

    print(
        f"Mean absolute probability difference: "
        f"{original_difference:.6f}"
    )

    print(
        f"Mean remaining difference after onset restoration: "
        f"{remaining_difference:.6f}"
    )

    print(f"Mean absolute onset log-odds contribution: {mean_onset:.6f}")
    print(f"Mean absolute other log-odds contribution: {mean_other:.6f}")


def test_onset_control(
    midi, melody_index, tempo, boundaries,
    original_features, model, feature_names, source_genre
):
    print("\nOnset-position sensitivity investigation")

    tempo_results = []
    phrase_results = []

    print("\nTempo modification investigation")

    for factor in [0.75, 1.25, 1.5]:
        modified = modify_tempo(midi, tempo, factor)
        features = extract_style_features(modified, melody_index)

        result = investigate_onset(
            f"Tempo factor {factor} ({tempo * factor:.4f} BPM)",
            original_features,
            features,
            model,
            feature_names,
            source_genre
        )

        tempo_results.append(result)

    print("\nShort phrase investigation")

    for i, (start, end) in enumerate(
        zip(boundaries[:-1], boundaries[1:]), start=1
    ):
        phrase = extract_phrase(midi, start, end, tempo)

        features = extract_style_features(
            phrase, melody_index
        )

        result = investigate_onset(
            f"Phrase {i} ({end - start:.6f} seconds)",
            original_features,
            features,
            model,
            feature_names,
            source_genre
        )

        phrase_results.append(result)

    summarize_onset_results(
        tempo_results, "Tempo onset investigation"
    )

    summarize_onset_results(
        phrase_results, "Phrase onset investigation"
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["onset", "previous", "all"],
        default="onset"
    )

    args = parser.parse_args()

    model, feature_names, manifest = load_development_model()

    for case_id in ["jazz_001", "rock_001"]:
        midi_path = data_dir / f"{case_id}.mid"
        annotation_path = data_dir / f"{case_id}.json"

        annotation = prepare_annotation(midi_path, annotation_path)
        midi = pretty_midi.PrettyMIDI(str(midi_path))

        melody_index = annotation["melody_index"]
        tempo = annotation["tempo"]
        boundaries = annotation["phrase_boundaries"]
        source_genre = annotation["source_style"]

        original_features = extract_style_features(
            midi, melody_index
        )

        assert len(original_features) == 21
        assert np.isfinite(list(original_features.values())).all()

        original_probabilities = get_probabilities(
            model, feature_names, original_features
        )

        print(f"\nCase: {case_id}")
        print(f"Source genre: {source_genre}")

        if case_id in manifest["fitting_cases"]:
            print("Model role: Fitting sample")
        elif case_id in manifest["development_check_cases"]:
            print("Model role: Internal development sample")
        else:
            raise ValueError("Unexpected case outside development pool")

        print_probabilities(
            "Original full excerpt probabilities",
            original_probabilities
        )

        if args.mode in ["previous", "all"]:
            test_instrument_control(
                midi, melody_index, original_features,
                model, feature_names, original_probabilities
            )

            test_tempo_control(
                midi, melody_index, tempo, original_features,
                model, feature_names, original_probabilities
            )

            test_phrase_control(
                midi, melody_index, tempo, boundaries,
                original_features, model, feature_names,
                original_probabilities
            )

        if args.mode in ["onset", "all"]:
            test_onset_control(
                midi, melody_index, tempo, boundaries,
                original_features, model, feature_names,
                source_genre
            )

    print("\nAll selected feature controls completed.")


if __name__ == "__main__":
    main()