---
title: ChaacUX Iconarium — From Deity to Glyph
aliases:
  - Pantheon Protocol
  - Iconarium Method
tags:
  - chaacux
  - maya
  - iconography
  - visual-method
status: pilot
version: "0.1"
created: 2026-11-20
---
qqz2s3zz3w2sw		# ChaacUX Iconarium — From Deity to Glyph

> [!abstract] Principle
> **Explore horizontally; reduce vertically.** Research defines the visual anchors, artistic interpretation opens possibilities, and actual-size testing determines what can survive. The goal is a *family of coherent representations*, not miniature reproductions of full illustrations.

![[assets/process-overview.jpg]]

## What the experiment established

The God A–inspired character began as an ornate full-body illustration, passed through a simplified master and character-vocabulary sheet, and ended as a monochrome glyph bitmap-traced in Inkscape. These are **project artworks**, not historical reproductions or authentic Maya writing signs.

### The evidence, side by side

| Full illustration                       | Approved simplified master          |
| --------------------------------------- | ----------------------------------- |
| ![[assets/original-character.png\|320]] | ![[assets/reduced-master.png\|320]] |

**Reduction ladder and size testing**

![[assets/reduction-ladder.png]]

**Character vocabulary: poses, expressions, materials and ornaments**

![[assets/character-vocabulary.png]]

**Traced vector outcome**

![[assets/glyph-preview.png\|240]]

Editable original: `sources/god-a-glyph.svg`

## The two axes

|                          | Question                                                      | Permitted changes                                                                     |
| ------------------------ | ------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **Horizontal — explore** | What different expressions of the same identity are possible? | Pose, expression, framing, symbolic object, composition, ornament arrangement         |
| **Vertical — reduce**    | What can disappear without losing recognition?                | Texture → secondary decoration → anatomical detail → nonessential silhouette features |

```mermaid
flowchart TD
    A[Sources and attested attributes] --> B[Identity specification]
    B --> C[Detailed character master]
    C --> D[Explore a few meaningful variants]
    D --> E{Choose one}
    E --> F[Reduced master]
    F --> G[Icon composition]
    G --> H[Monochrome glyph]
    H --> I[Inkscape trace and cleanup]
    I --> J[16 / 32 / 64 px test]
    J --> K{Still recognizable?}
    K -->|Yes| L[Export and stop]
    K -->|No| G
```

## Three layers of truth

1. **Attested:** period, region, documentary or archaeological source, visible diagnostic attributes. Give evidence and confidence *per attribute*.
2. **Interpreted:** scholarly reconstruction and uncertainty; do not collapse Classic and Postclassic traditions into one universal pantheon.
3. **Invented:** artistic mood, visual palette, costume extensions, Moebius–Druillet polarity. These must never be presented as ancient iconographic facts.

The stylistic polarity is a **modern composition control**, not an explanation of Maya ontology. Neither solar divinity nor death inherently maps to one artistic pole.

## Practical pipeline

1. **Research brief** — define region, period, names, sources and 3–5 diagnostic visual features. Mark uncertainties.
2. **Detailed master** — generate a character sheet informed by attested features; distinguish creative additions.
3. **Horizontal variations** — make only a few purposeful changes: expression, pose, object, or motif. Select one.
4. **Reduced master** — simplify the approved figure, maintaining its diagnostic silhouette and symbolic anchor.
5. **Icon composition** — redesign for a square frame; remove detail rather than merely shrink.
6. **Glyph** — one or two primary shapes and deliberate negative space; avoid calling this an authentic Maya writing glyph.
7. **Trace and test** — Inkscape bitmap trace, simplify path only when needed, inspect at 16, 32 and 64 px.
8. **Export and stop** — archive SVG, transparent PNGs, one comparison sheet.

> [!important] Anti-drift rule
> Derive late-stage icons from the **approved master and identity brief**, not solely from a long chain of progressively regenerated images. Each generation can subtly mutate the subject.
 b
## Reduction criteria

**Keep:** distinctive cranium/head shape; deity-specific attribute or implement; recognizable expression; major negative spaces.

**May discard:** fine hatching; minor shells and beads; fabric texture; small markings that merge at display size.

**Test:** at 32 px, is the glyph recognizable next to other glyphs, without a label? At 16 px, does it remain distinguishable from a blot? If not, *redesign*, don't just rescale.

## Current pilot: three contrasted subjects

| Subject | Visual anchor to test | Artistic interpretation |
|---|---|---|
| **Chaahk** | Rain/lightning implement; deity-specific head features | Storm as both generative and destructive; restrained-to-dynamic |
| **K’inich Ajaw** | Diagnostic solar facial features | Lucid and expansive |
| **God A** | Skull, dark markings, skeletal anatomy | Elegantly unsettling; existing traced glyph serves as completed baseline |

For structured starting briefs and prompt generation, see `sources/pantheon-protocol-v0.1/`. These files are **drafts requiring scholarly source review** before making strong historical claims.

## Prompt recipe (reusable)

```text
Subject: [deity], [region/period].
Historically anchored visual attributes: [3–5 evidenced features].
Interpretive possibilities and uncertainties: [explicitly labelled].
ChaacUX artistic treatment: [mood, palette, density, composition].
Approved visual invariants: [features that cannot drift].
Output stage: [master | reduced | icon | glyph].
Preserve identity; change only what this stage permits.
Avoid generic fantasy, cross-cultural costume blending and invented pseudo-writing.
If reducing: prioritize silhouette and clear negative spaces at [target] px.
```

Local prompt generator (requires PyYAML):

```bash
cd sources/pantheon-protocol-v0.1
python tools/prompts.py chaahk master
python tools/prompts.py kinich-ajaw icon
python tools/prompts.py god-a glyph
```

## Completion criterion

**Pilot ends after three sourced briefs, three master illustrations, three reduced masters, three recognizable glyphs at 32 px, and a single comparison sheet.** No automated agents or expansion to an entire pantheon until that test gives reason.

## Connected notes

- [[ChaacUX — Pantheon Pilot]]
- [[ChaacUX — Sources and Interpretation]]

