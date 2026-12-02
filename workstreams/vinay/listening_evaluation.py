import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


METHODS = ("B0", "B1", "M")

EXTENDED_METHODS = METHODS + (
    "no_continuity",
    "learned",
    "development_selected",
)

METHOD_ALIASES = {
    "instrument_only": "B0",
    "fixed": "B1",
    "adaptive": "M",
}

RATING_QUESTIONS = {
    "style_fit": (
        "How well does this arrangement match "
        "the requested target genre?"
    ),
    "source_recognizability": (
        "How recognizable is the original musical "
        "material in this arrangement?"
    ),
    "musical_coherence": (
        "How musically coherent and natural "
        "does this arrangement sound?"
    ),
}

RATING_SCALE = {
    1: "Very poor",
    2: "Poor",
    3: "Moderate",
    4: "Good",
    5: "Excellent",
}


def normalize_method(method):
    return METHOD_ALIASES.get(method, method)


def make_identifier(*values):
    text = "|".join(str(value) for value in values)

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()[:12]


def validate_manifest(data, methods=METHODS):
    data = data.copy()
    methods = tuple(methods)

    if len(methods) < 2 or len(set(methods)) != len(methods):
        raise ValueError("Invalid method selection.")

    if not set(methods).issubset(EXTENDED_METHODS):
        raise ValueError("Unknown arrangement method.")

    required = {
        "composition_id",
        "target_genre",
        "method",
        "audio_path",
    }

    missing = required - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    if data.empty:
        raise ValueError("Listening manifest is empty.")

    for column in required:
        if data[column].isna().any():
            raise ValueError(
                f"Missing values in column: {column}"
            )

        data[column] = (
            data[column].astype(str).str.strip()
        )

        if (data[column] == "").any():
            raise ValueError(
                f"Blank values in column: {column}"
            )

    data["method"] = data["method"].map(normalize_method)

    if not data["method"].isin(methods).all():
        raise ValueError(
            f"Methods must be in {methods}."
        )

    keys = [
        "composition_id",
        "target_genre",
        "method",
    ]

    if data.duplicated(keys).any():
        raise ValueError(
            "Duplicate composition/genre/method rows."
        )

    if data["audio_path"].duplicated().any():
        raise ValueError(
            "Each arrangement must have a distinct audio path."
        )

    if "source_audio_path" not in data.columns:
        data["source_audio_path"] = None

    grouped = data.groupby(
        ["composition_id", "target_genre"]
    )

    for group_key, group in grouped:
        if set(group["method"]) != set(methods):
            raise ValueError(
                f"Incomplete method group: {group_key}"
            )

        source_paths = (
            group["source_audio_path"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        source_paths = source_paths[source_paths != ""]

        if source_paths.nunique() > 1:
            raise ValueError(
                f"Conflicting source audio: {group_key}"
            )

    return data


def load_manifest(manifest_path, methods=METHODS):
    manifest_path = Path(manifest_path)

    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Manifest not found: {manifest_path}"
        )

    data = pd.read_csv(manifest_path)

    return validate_manifest(data, methods)


def balanced_method_orders(methods=METHODS):
    methods = tuple(methods)
    count = len(methods)

    if count < 2 or len(set(methods)) != count:
        raise ValueError("Invalid method selection.")

    if methods == METHODS:
        return [
            ("B0", "B1", "M"),
            ("B1", "M", "B0"),
            ("M", "B0", "B1"),
            ("B0", "M", "B1"),
            ("M", "B1", "B0"),
            ("B1", "B0", "M"),
        ]

    # Balanced Latin-square ordering
    indices = [0]

    for position in range(1, count):
        if position % 2:
            indices.append((position + 1) // 2)
        else:
            indices.append(count - position // 2)

    orders = [
        tuple(
            methods[(index + shift) % count]
            for index in indices
        )
        for shift in range(count)
    ]

    if count % 2:
        orders += [
            tuple(reversed(order))
            for order in orders
        ]

    return orders


def create_listening_trials(
    manifest,
    participant_count=12,
    seed=42,
    methods=METHODS,
):
    if participant_count < 1:
        raise ValueError(
            "Participant count must be positive."
        )

    methods = tuple(methods)
    manifest = validate_manifest(manifest, methods)

    rng = np.random.default_rng(seed)

    group_columns = [
        "composition_id",
        "target_genre",
    ]

    groups = list(
        manifest.groupby(group_columns, sort=True)
    )

    method_orders = balanced_method_orders(methods)

    group_orders = {}

    for group_key, _ in groups:
        order_indices = np.arange(len(method_orders))
        rng.shuffle(order_indices)
        group_orders[group_key] = order_indices

    public_rows = []
    private_rows = []
    response_rows = []

    for participant_index in range(participant_count):
        participant_id = f"P{participant_index + 1:03d}"

        group_indices = rng.permutation(len(groups))
        trial_number = 0

        for group_index in group_indices:
            group_key, group = groups[int(group_index)]

            composition_id, target_genre = group_key

            cycle_position = (
                participant_index % len(method_orders)
            )

            order_index = group_orders[
                group_key
            ][cycle_position]

            method_order = method_orders[int(order_index)]

            group_lookup = {
                row["method"]: row
                for _, row in group.iterrows()
            }

            source_values = (
                group["source_audio_path"]
                .dropna()
                .astype(str)
                .str.strip()
            )

            source_values = source_values[
                source_values != ""
            ]

            source_audio = (
                source_values.iloc[0]
                if len(source_values)
                else None
            )

            group_id = make_identifier(
                composition_id,
                target_genre,
            )

            for position, method in enumerate(
                method_order,
                start=1,
            ):
                trial_number += 1

                candidate = group_lookup[method]

                trial_id = make_identifier(
                    participant_id,
                    group_id,
                    method,
                    seed,
                )

                public_rows.append({
                    "participant_id": participant_id,
                    "trial_number": trial_number,
                    "trial_id": trial_id,
                    "group_id": group_id,
                    "target_genre": target_genre,
                    "presentation_position": position,
                    "source_audio_path": source_audio,
                    "audio_path": candidate["audio_path"],
                })

                private_rows.append({
                    "participant_id": participant_id,
                    "trial_id": trial_id,
                    "composition_id": composition_id,
                    "target_genre": target_genre,
                    "method": method,
                    "group_id": group_id,
                })

                response_rows.append({
                    "participant_id": participant_id,
                    "trial_id": trial_id,
                    "style_fit": None,
                    "source_recognizability": None,
                    "musical_coherence": None,
                })

    return (
        pd.DataFrame(public_rows),
        pd.DataFrame(private_rows),
        pd.DataFrame(response_rows),
    )


def create_questionnaire():
    return {
        "title": (
            "Cross-Genre Song Transformer "
            "- Listening Evaluation"
        ),
        "instructions": [
            "Listen to the original source excerpt first.",
            "Listen to each transformed arrangement carefully.",
            "Rate each arrangement independently using the three questions.",
            "Do not attempt to identify the arrangement method.",
            "You may replay the audio before submitting your ratings.",
        ],
        "rating_scale": RATING_SCALE,
        "questions": [
            {
                "id": question_id,
                "question": question,
                "minimum": 1,
                "maximum": 5,
            }
            for question_id, question
            in RATING_QUESTIONS.items()
        ],
    }


def validate_trial_balance(
    public_trials,
    private_key,
):
    identifiers = [
        "participant_id",
        "trial_id",
    ]

    merged = public_trials.merge(
        private_key[identifiers + ["method"]],
        on=identifiers,
        how="outer",
        validate="one_to_one",
        indicator=True,
    )

    if merged.empty:
        raise ValueError("Listening trials are empty.")

    if (merged["_merge"] != "both").any():
        raise ValueError(
            "Public trials and private key do not match."
        )

    methods = tuple(
        method
        for method in EXTENDED_METHODS
        if method in set(merged["method"])
    )

    if set(merged["method"]) != set(methods):
        raise ValueError("Unknown method in listening trials.")

    participant_count = merged["participant_id"].nunique()

    method_count = len(methods)

    for _, group in merged.groupby(
        ["participant_id", "group_id"]
    ):
        if (
            len(group) != method_count
            or set(group["method"]) != set(methods)
            or set(group["presentation_position"])
            != set(range(1, method_count + 1))
        ):
            raise ValueError(
                "Incomplete participant trial group."
            )

    balance = (
        merged.groupby([
            "group_id",
            "presentation_position",
            "method",
        ])
        .size()
        .reset_index(name="count")
    )

    cycle_size = len(balanced_method_orders(methods))

    if participant_count % cycle_size == 0:
        expected_count = participant_count // method_count

        expected_index = pd.MultiIndex.from_product(
            [
                merged["group_id"].unique(),
                range(1, method_count + 1),
                methods,
            ],
            names=[
                "group_id",
                "presentation_position",
                "method",
            ],
        )

        counts = (
            balance.set_index([
                "group_id",
                "presentation_position",
                "method",
            ])["count"]
            .reindex(expected_index, fill_value=0)
        )

        if not (counts == expected_count).all():
            raise ValueError(
                "Balanced trial validation failed."
            )

    return balance


def save_listening_study(
    public_trials,
    private_key,
    response_template,
    questionnaire,
    balance,
    output_directory,
    seed,
    participant_count,
):
    output_directory = Path(output_directory)

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    public_trials.to_csv(
        output_directory / "public_trials.csv",
        index=False,
    )

    private_key.to_csv(
        output_directory / "private_trial_key.csv",
        index=False,
    )

    response_template.to_csv(
        output_directory / "response_template.csv",
        index=False,
    )

    balance.to_csv(
        output_directory / "trial_balance.csv",
        index=False,
    )

    with (
        output_directory / "questionnaire.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(questionnaire, file, indent=4)

    methods = tuple(
        method
        for method in EXTENDED_METHODS
        if method in set(private_key["method"])
    )

    cycle_size = len(balanced_method_orders(methods))

    metadata = {
        "seed": seed,
        "participant_count": participant_count,
        "methods": list(methods),
        "method_count": len(methods),
        "trial_count": len(public_trials),
        "trials_per_participant": (
            len(public_trials) // participant_count
        ),
        "rating_questions": list(RATING_QUESTIONS),
        "balanced_cycle_size": cycle_size,
        "fully_balanced": (
            participant_count % cycle_size == 0
        ),
        "notes": [
            "Keep the private trial key separate from participants.",
            "Audio filenames and delivery interfaces must not reveal method identities.",
            "Incomplete balancing cycles may not be perfectly balanced.",
            "Actual audio availability must be verified before participant evaluation.",
        ],
    }

    with (
        output_directory / "study_metadata.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4)

    print("Listening study generated successfully.")
    print(f"Participants: {participant_count}")
    print(f"Methods: {', '.join(methods)}")
    print(f"Trials: {len(public_trials)}")
    print(f"Output: {output_directory}")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "manifest",
        help="CSV containing matched arrangement audio.",
    )

    parser.add_argument(
        "--participants",
        type=int,
        default=12,
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    parser.add_argument(
        "--extended",
        action="store_true",
        help="Include all six arrangement methods.",
    )

    parser.add_argument(
        "--output",
        default=(
            "workstreams/vinay/results/"
            "listening_study"
        ),
    )

    args = parser.parse_args()

    methods = (
        EXTENDED_METHODS
        if args.extended
        else METHODS
    )

    manifest = load_manifest(
        args.manifest,
        methods=methods,
    )

    (
        public_trials,
        private_key,
        response_template,
    ) = create_listening_trials(
        manifest,
        participant_count=args.participants,
        seed=args.seed,
        methods=methods,
    )

    balance = validate_trial_balance(
        public_trials,
        private_key,
    )

    questionnaire = create_questionnaire()

    save_listening_study(
        public_trials,
        private_key,
        response_template,
        questionnaire,
        balance,
        args.output,
        args.seed,
        args.participants,
    )


if __name__ == "__main__":
    main()