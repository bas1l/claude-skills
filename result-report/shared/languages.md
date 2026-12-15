# Languages

English is the default. French (or another language) only on request, as a **duplicate build from the same content file**: same numbers, same structure, a second set of words.

## Declaring a language

`meta.languages: [en, fr]` (first is primary). Every human text field then becomes a mapping:

```
question:
  text: {en: "How closely does one line follow the readings?", fr: "Dans quelle mesure une droite suit-elle les mesures ?"}
```

The build raises if a declared language is missing on any text field (title, premise text and term, question, stage title and purpose, result claim and example, conjecture text and reason, diagram box names). A pipeline map's text is English only (the build raises for another language). Legacy `diagram:` `desc`, `lines` and `detail` may also be mappings; a mapping whose keys are all language codes is collapsed to the requested language. Tokens are resolved after collapsing, so numbers are shared.

## Building a language

Run each builder with `--lang fr` and a separate output name (`report_fr.html`, `video_fr`). Fixed words (section titles, status words, legends, panel labels, voice, rate, decimal mark, subtitle language tag) come from the per-language dictionary in `scripts/rr_lang.py`; add a language by adding one complete entry (the module refuses a dictionary with missing keys).

| | en | fr |
|---|---|---|
| decimal mark | `.` | `,` (applied to tokens) |
| voice | en-US-JennyNeural | fr-FR-DeniseNeural, rate +20% |
| subtitle tag | eng | fra |

## Narration

Spell out symbols in `say` per language where the voice would mispronounce them. Pronunciation fixes are per language, never shared.
