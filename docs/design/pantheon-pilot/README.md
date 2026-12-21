# ChaacUX Pantheon Protocol 0.1

## Three components
- `schema.yaml`: example schema, with evidence and artistic interpretations separated.
- `templates/prompt.md` and `tools/prompts.py`: stage-specific prompt generation.
- `deities/*.yaml`: three pilot deity briefs.

## Use
Install PyYAML (`python -m pip install pyyaml`, ideally in a virtual environment), then:

```bash
python tools/prompts.py chaahk master
python tools/prompts.py kinich-ajaw icon
python tools/prompts.py god-a glyph
```

Prompts are printed to the terminal; redirect to a file if desired.

## Boundaries
One selected image at each approved stage; do not generate every possible grid cell.
Research annotations are starting points and not a substitute for reading the referenced sources.
The polarity slider is a modern visual-art choice, not an ethnographic claim.
God A's `approved_stage: glyph` reflects an existing experimental glyph, not certified authenticity.

## Pilot done criteria
Three dated/source-linked briefs; three master sketches; three reduced variants;
three legible 32px glyphs; one contact sheet. Stop there and review.
