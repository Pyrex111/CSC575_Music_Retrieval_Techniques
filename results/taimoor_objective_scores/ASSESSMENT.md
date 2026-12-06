# Objective evaluation scores

The frozen final outputs were tested against an explicit criterion-based rubric. Scores describe measurable properties, using the definitions in `rubric.json`.

## Primary unexposed test subset: 15 compositions

| Method | Melody fidelity /5 | Structural validity /5 | Target descriptor agreement /5 | Chord-map agreement /5 | Rendering validity /5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| B0 | 5.00 | 5.00 | 3.73 | 4.12 | 5.00 |
| B1 | 5.00 | 5.00 | 3.00 | 5.00 | 5.00 |
| Core M | 5.00 | 5.00 | 2.80 | 5.00 | 5.00 |

All 120 final MIDI exports passed a fresh raw-event audit. The primary 15 and supplementary 20 summaries overlap and are not independent samples.

## Interpretation

Target descriptor agreement bins the existing normalized training-reference distance; it is not a rating of perceived genre. The bin thresholds are a post hoc display convention and are not calibrated against listeners.

Chord-map agreement concerns automatically estimated supplied harmony. B1 and M deliberately conform to that map, so their higher agreement is expected and does not establish greater musical coherence.

The rendering criterion uses the saved WAV validation measurements. Exact symbolic melody preservation does not establish how recognizable or prominent that melody sounds in a mix.

A participant listening study was omitted because of the project time limit. These objective scores do not answer the original perceptual-preference question. No participant ratings are reported.

No single overall quality score is calculated. The original classifier scores, descriptor distances, ablation findings and their limitations remain unchanged.
