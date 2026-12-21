#!/usr/bin/env python3
"""Render human-readable stage prompts from deity YAML. Requires PyYAML."""
import argparse
from pathlib import Path
import yaml

STAGES = {
    'master': 'Create one detailed full-body character and motif sheet with a primary view, two small anatomical detail studies, and a restrained material palette. No lettering or pseudo-glyphs.',
    'reduced': 'Reinterpret the approved master at lower visual complexity; preserve invariants, reduce textures and accessory count, use strong exterior contours. Do not merely resize.',
    'icon': 'Make one square icon designed for 64-128 pixels, with one dominant silhouette, 2-4 broad color regions and minimal small detail. Preserve the invariant set.',
    'glyph': 'Make a monochrome, high-contrast silhouette and negative-space symbol for 24-32 pixels. Prioritize distinctive face/object geometry; avoid thin outlines, textures and text.'
}

def lines(items):
    return '\n'.join('- ' + str(x) for x in items)

def render(record, stage, template):
    fields = {
        'stage': stage, 'name': record['names']['primary'],
        'period': record['classification']['period'], 'region': record['classification']['region'],
        'attributes': lines([f"{a['feature']} [confidence: {a['confidence']}; evidence: {a['evidence']}]" for a in record['historical']['attributes']]),
        'associations': lines(record['interpretation']['associations']),
        'mood': record['art_direction']['mood'],
        'palette': ', '.join(record['art_direction']['palette']),
        'polarity': str(record['art_direction']['polarity']),
        'invariants': lines(record['reduction']['invariants']),
        'stage_instruction': STAGES[stage],
        'cautions': lines(record['interpretation']['cautions']),
    }
    for key, value in fields.items():
        template = template.replace('{{' + key + '}}', str(value))
    return template

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('deity', choices=['chaahk', 'kinich-ajaw', 'god-a'])
    parser.add_argument('stage', choices=STAGES)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    record = yaml.safe_load((root / 'deities' / f'{args.deity}.yaml').read_text())
    template = (root / 'templates' / 'prompt.md').read_text()
    print(render(record, args.stage, template))
