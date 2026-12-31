"""Check the actual head fields of the built mission cast against local source identities."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re

from worlds.crosscountry.records import text, ui
from worlds.plugin_records import body, fields, records
from worlds.tactics.likeness import CONFIG, SHAPE, TRAITS, index


def signatures(raw):
    """Keep every head part, including repeated PNAMs. Ignore package, gear and voice."""
    for tag, form, flags, at, size, _ in records(raw):
        if tag != b'NPC_':
            continue
        row = list(fields(body(raw, flags, at, size)))
        actor = dict(row)
        label = text(actor[b'EDID'])
        match = re.fullmatch(r'(FCT\d+)Person(\d+)', label)
        recruit = re.fullmatch(r'FCTacticsRecruit(\d+)', label)
        if match is None and recruit is None:
            raise ValueError(f'Unidentified actor {label}')
        if ui(actor[b'ACBS'][22:24]) & TRAITS:
            raise ValueError(f'Traits would override {label}')
        for key in (b'RNAM', b'HCLR', b'ENAM', *SHAPE):
            if not actor.get(key):
                raise ValueError(f'Incomplete {label} {key!r}')
        if not any(any(actor[key]) for key in SHAPE):
            raise ValueError(f'Blank sliders {label}')
        signature = tuple((key, value) for key, value in row
                          if key in (*SHAPE, b'RNAM', b'PNAM', b'HNAM', b'HCLR', b'LNAM', b'ENAM'))
        if recruit:
            yield 'squad', recruit[1], signature
        else:
            yield match[1], match[2], signature


def check(built, export):
    configured = index(json.loads(CONFIG.read_text(encoding='utf8')))
    from worlds.tactics.squad import SQUAD
    expected = {('squad', str(i)): f'Recruit{i}' for i in range(1, len(SQUAD) + 1)}
    missions = {'squad': {serial for _, serial in expected}}
    for location in json.loads((built / 'built.json').read_text(encoding='utf8')):
        world = location['world']
        story = json.loads((export / 'missions' / (location['mission'] + '.json')).read_text(encoding='utf8'))
        people = {}
        for person in story['People']:
            entry = person['Is']
            sprite = Path(entry['Sprite']).stem
            if 'Dog' in sprite or 'Brahmin' in sprite:
                continue
            serial = entry['Id'].rsplit('/', 1)[-1]
            if serial in people:
                raise ValueError(f'Duplicate source actor {world} {serial}')
            people[serial] = entry
        missions[world] = people
        for serial, entry in people.items():
            actor = configured.get((entry.get('Name') or '').casefold())
            if actor:
                expected[world, serial] = actor['Names'][0]
    seen = defaultdict(dict)
    faces = {}
    for world, serial, signature in signatures((built / 'Data/FCTactics.esp').read_bytes()):
        if serial not in missions[world] or serial in seen[world]:
            raise ValueError(f'Unexpected {world} {serial}')
        seen[world][serial] = signature
        name = expected.pop((world, serial), None)
        if name and faces.setdefault(name, signature) != signature:
            raise ValueError(f'Different head for returning {name}')
    if expected:
        raise ValueError(f'Missing principals {expected}')
    if len(set(faces.values())) != len(faces):
        raise ValueError('At least two named principals share a head')
    for world, actors in missions.items():
        missing = set(actors) - set(seen[world])
        if missing:
            raise ValueError(f'Missing human heads in {world} {sorted(missing)}')
        counts = Counter(seen[world].values())
        if not counts:
            raise ValueError(f'No people in {world}')
        if max(counts.values()) != 1:
            raise ValueError(f'Repeated face in {world}')
        print(world, len(seen[world]), 'actors,', len(counts), 'distinct heads, most used', max(counts.values()))
    print(len(faces), 'distinct principals, all returning heads consistent')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('built', type=Path)
    parser.add_argument('export', type=Path)
    args = parser.parse_args()
    check(args.built, args.export)
