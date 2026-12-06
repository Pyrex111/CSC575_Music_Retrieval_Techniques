# Mixed-track transcription: external Rock conversion diagnosis

6 December 2026. Investigated the exact `basic_pitch_transcription_fixed.mid`
and companion JSON supplied for Abdullah's "Mere Rashke Qamar" machine check.
The attached MIDI is byte-identical to the earlier prepared package. Its SHA-256
is `851e27612fd4b7adbeb12f3396af769446c399fc7dbfc4857b805ba340395efc`.

## Confirmed cause

The source has **one pitched PrettyMIDI instrument**, program 4, containing
**1,315 notes**, pitches 24–100, with up to **seven simultaneous notes**.
Multiple notes sound during **58.3% of its sounding time**. This is the mixed
polyphonic transcription already described in the supplied JSON provenance.
There is no separately selectable clean melody instrument in this file.

`protected_output()` intentionally deep-copies the selected instrument. The
adaptive arranger creates its output from that protected instrument and three
new instruments; it does not append to the original multi-instrument MIDI.
Consequently, any backing inside the selected instrument survives. All other
original instruments would be discarded. A regression fixture with separate old
bass/chord/drum tracks confirms that replacement behavior, including when the
selected melody is not instrument zero.

The reproduced Rock output contains:

| Instrument index | Role | Zero-based GM program | Notes |
| --- | --- | --- | --- |
| 0 | Original selected mixed instrument | 4 | 1,315 |
| 1 | Newly generated bass | 33 | 312 |
| 2 | Newly generated chords | 27 | 543 |
| 3 | Newly generated drums, percussion channel | 0 | 886 |

The raw-MIDI audit passes with zero selected-instrument note-event changes.
This demonstrates why technical preservation passed while the musical problem
remained: the wrong musical material was designated for preservation. The earlier
one-tick retrigger repair addressed event serialization, not melody separation.

## Annotation dependency

The JSON uses 120 BPM from the MIDI file, assumed 4/4 and beat-zero bar origin,
and 111 per-bar chord estimates. Its chord-review field marks 49 bars ambiguous
and two silent bars as carried over. The 28 phrases are consecutive four-bar
blocks (final block three bars), not verified song sections. `source_style=rock`
is explicitly a schema placeholder. Neither the song's actual chord progression
nor its beat/phrase alignment has been established by this preparation.

Generated bass/chord notes are mapped to these supplied chords and are arranged
within these supplied phrase boundaries. Their chord-membership checks passing
does not verify agreement with the original song's harmony.

## Changes and retest

- Streamlit now warns before generation when the selected instrument has
  substantial note overlap, explaining that the whole instrument is retained.
  It also explains that supplied chords/phrases are not verified against the song.
- Each new workflow run records selected-instrument note count, pitch range,
  overlap duration/fraction, peak polyphony and the exact preservation policy.
- `scripts/prepare_melody_candidate.py` is an **offline diagnostic utility**. It
  creates a separate, provisional upper-voice candidate using the highest active
  pitch within an explicit range. It never silently edits an uploaded source or
  changes the primary arranger. The generated JSON clearly records the source
  hash, discarded/trimmed-note policy and lack of aural verification.
- A private retest package contains both the reproduced original conversion and
  a monophonic candidate conversion, playable MP3 comparisons, paired candidate
  MIDI/JSON, run logs and raw audit results. Source material is not added to Git.

To reproduce the optional candidate (default range 60–84, an engineering choice,
not a verified vocal range):

```bash
python -m scripts.prepare_melody_candidate \
  --midi /path/to/basic_pitch_transcription_fixed.mid \
  --annotation /path/to/basic_pitch_transcription_fixed.json \
  --output results/local/melody_candidate
```

On the Mac, upload **both** `melody_candidate.mid` and `melody_candidate.json`,
choose melody instrument 0 and Rock, then generate. Audition the candidate alone
first. If the tune is wrong, do not use this heuristic as a corrected reference:
provide a dedicated melody transcription (or a vocal-isolated transcription)
and song-aligned annotations. The upper voice can be a backing or instrumental
line, and a monophonic MIDI alone does not prove that it is the tune.

No auditory assessment is claimed here. Audio files were rendered and validated;
recognizability, chord correctness and convincing target style require an actual
audition. Abdullah's audible machine check remains pending.

The frozen evaluation inputs, 120 final MIDI outputs, core generator files,
classifier and arrangement weights are unchanged. This external case is not
added to the held-out evaluation or used to retune its settings.
