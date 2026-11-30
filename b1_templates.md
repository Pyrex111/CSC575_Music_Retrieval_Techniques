# B1 fixed templates

Objective 2, PI2. These are the fixed drum, bass and chord templates for the B1 baseline, written in the pattern format shared with the arranger (M).

Files: `b1_templates.json` (the templates), `b1_templates.py` (loader and checker).

## What B1 does with them

B1 keeps the melody and the reviewed chord progression and replaces the accompaniment with one predefined pattern, repeated in every bar. For each target style B1 uses the template marked `b1_default`, which is `regular`.

M (adaptive arrangement) chooses between all three templates per phrase. B1 and M therefore draw from the same library, so a difference between them reflects how patterns are chosen, not which patterns exist.

## The format

One template is one bar of 4/4. All positions are in beats from the start of the bar (0 up to, not including, 4). A fraction such as a swung off-beat is written as a string, for example `"2/3"`.

| Field | Meaning |
| --- | --- |
| `bass` | List of `[beat, degree]`. The degree picks a chord tone, so the same template fits any chord: 0 is the root, 1 the second chord tone (the third), 2 the third chord tone (the fifth), 3 the fourth (the seventh). It wraps round for chords with fewer tones. |
| `chords` | List of beats. At each beat every tone of the current chord is played together. |
| `drums` | List of `[beat, General MIDI drum note]`. 36 kick, 38 snare, 42 closed hi-hat, 44 pedal hi-hat, 51 ride. |
| `style`, `name`, `id` | `rock` or `jazz`; `sparse`, `regular` or `busy`; and `style_name`. |
| `b1_default` | True for the one template per style that B1 uses. |
| `meter`, `length_bars` | Always `4/4` and `1` for now. |
| `tempo_range_bpm` | The tempos the template is intended for. |
| `description`, `provenance` | A plain-language description and where the template came from. |

Because bass and chord patterns store chord degrees rather than pitches, the actual pitches come from the chord map when the template is applied (PI3).

## The six templates

| Id | What it is |
| --- | --- |
| `rock_sparse` | Half-time feel. Kick on beat 1, snare on beat 2, quarter-note hi-hat. Bass: root on beats 1 and 3. One chord hit on beat 1. |
| `rock_regular` (B1) | Backbeat. Kick on 1 and 3, snare on 2 and 4, eighth-note hi-hat. Bass: root, root, fifth, root. Chord hits on beats 1 and 3. |
| `rock_busy` | Backbeat plus an extra kick on the "and" of 3 and an extra snare on the "and" of 4. Bass: eighth notes cycling root, third, fifth. Chord hits on 1, the "and" of 2, 3 and the "and" of 4. |
| `jazz_sparse` | Ride on beat 1, the swung off-beat of beat 2, and beat 4. Bass: root on 1, fifth on 3. One chord hit on the swung off-beat of beat 1. |
| `jazz_regular` (B1) | Swing ride pattern. Ride on 1, 2, 3, 4 plus the swung off-beats of 2 and 4. Foot hi-hat on 2 and 4, kick on 1. Bass: walking root, third, fifth, third. Chord hits on the swung off-beats of 1 and 3. |
| `jazz_busy` | Swing ride pattern with light snare accents on the swung off-beats of 2 and 4. Bass: root, third, fifth, root, fifth, third with off-beat pickups. Chord hits on all four swung off-beats. |

## Palettes

Both B0 and B1 use the same instrument palette (General MIDI programs, zero-based), stored in the JSON file.

| Style | Bass | Chords | Drums |
| --- | --- | --- | --- |
| Rock | Electric Bass, finger (33) | Electric Guitar, clean (27) | Standard kit (0) |
| Jazz | Acoustic Bass (32) | Acoustic Grand Piano (0) | Standard kit (0) |

The jazz style uses the standard kit because the SoundFont is not known to include a jazz kit. The jazz feel comes from the ride-cymbal pattern and swung positions.

## Provenance

The six patterns were hand-authored by Taimoor Shahzad in `workstreams/taimoor/arranger.py` and transcribed into this file so that B1 and M share one library. They are original and use no external dataset. The checker was compared against his code and every bass, chord and drum position is identical.

The project plan also describes using training-split drum grooves from the Groove MIDI Dataset. That has not been done: the drum parts here are hand-authored. This is a known gap and not a claim of completeness.

## Tempo ranges

The ranges (rock 70 to 180 BPM, jazz 80 to 200 BPM) are engineering defaults chosen so the patterns stay playable, not values fitted to data. To list excerpts that fall outside them:

```
python b1_templates.py --manifest data/excerpt_manifest.csv
```

## Swing

The jazz templates already contain swung positions (`"2/3"` after the beat). No separate swing step is applied, and it affects accompaniment timing only. The melody is never moved.

## Checking the file

```
python b1_templates.py
```

This checks that every template has bass, chord and drum events, that all positions fall inside the bar, that drum notes are valid, that ids are unique, that each style has exactly one `b1_default`, and that provenance and tempo range are filled in.

## Limits

- Presets are limited demonstrations of rock and jazz accompaniment, not complete definitions of either genre.
- One chord per bar, so chord changes within a bar are not followed.
- Chord hits are block chords with no voice leading.
- The tempo ranges have not been checked by listening at the extremes.
- Two rhythmically different fixed variants per style (PI5) are not included yet.
