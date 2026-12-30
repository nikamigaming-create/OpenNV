"""Reads a finished mod folder as the game would and says what is wrong: forms used twice, things that lie nowhere, models and pictures
that are missing, doors that do not lead back, goals that point nowhere, stages nobody can reach, things outside their square, and people
without a recording.

python check.py <mod folder>
"""
import collections
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent / 'things'), str(Path(__file__).parent / 'animals')]
from kit.people import fields
from kit.records import OWN
from row import GOALS, STAGES
from talk import file, spoken

OWN_BYTE, PLACED = OWN >> 24, ('REFR', 'ACHR', 'ACRE')
SQUARE, PERSISTENT = 4096, 0x400


def read(raw):
    """Every record: (kind, form, its fields by name)."""
    at = 0
    while at < len(raw):
        size, = struct.unpack_from('<I', raw, at + 4)
        if raw[at:at + 4] == b'GRUP': at += 24; continue
        flags, form = struct.unpack_from('<2I', raw, at + 8)
        data = raw[at + 24:at + 24 + size]
        if flags & 0x40000: data = zlib.decompress(data[4:])
        kept = {}
        for tag, value in fields(data): kept.setdefault(tag, value)
        yield raw[at:at + 4].decode(), form, kept
        at += 24 + size


def outside(raw):
    """Things that lie in another square than the one they are filed under. The game shows and hides them with the wrong square."""
    ends, square, world, at = [], None, 0, 0
    while at < len(raw):
        while ends and at >= ends[-1]: ends.pop()
        size, = struct.unpack_from('<I', raw, at + 4)
        if raw[at:at + 4] == b'GRUP': ends.append(at + size); at += 24; continue
        kind, (flags, form) = raw[at:at + 4].decode(), struct.unpack_from('<2I', raw, at + 8)
        data = raw[at + 24:at + 24 + size]
        kept = dict(fields(zlib.decompress(data[4:]) if flags & 0x40000 else data)) if kind in PLACED + ('CELL', 'WRLD') else {}
        if kind == 'WRLD': world = kept['EDID'][:-1].decode()
        if kind == 'CELL': square = struct.unpack_from('<2i', kept['XCLC']) if 'XCLC' in kept else None
        if kind in PLACED and square and not flags & PERSISTENT:
            x, y = struct.unpack_from('<2f', kept['DATA'])
            if (int(x // SQUARE), int(y // SQUARE)) != square: yield world, form, square
        at += 24 + size


def faults(mod):
    rows = list(read((mod / 'HighWater.esp').read_bytes()))
    forms = collections.Counter(form for _, form, _ in rows)
    yield from (f'form {form:x} is used {many} times' for form, many in forms.items() if many > 1)
    whole, = struct.unpack_from('<I', next(kept['HEDR'] for kind, _, kept in rows if kind == 'TES4'), 8)
    yield from (f'form {form:x} lies past the next free one' for form in forms if form >> 24 == OWN_BYTE and form & 0xffffff >= whole)
    doors = {}
    for kind, form, kept in rows:
        if kind in PLACED:
            base, = struct.unpack('<I', kept['NAME'])
            if base >> 24 == OWN_BYTE and base not in forms: yield f'{kind} {form:x} asks for {base:x}, which is nowhere'
            if 'XTEL' in kept: doors[form], = struct.unpack_from('<I', kept['XTEL'])
        elif 'MODL' in kept:
            model = kept['MODL'][:-1].decode('latin1').replace('\\', '/')
            if model.lower().startswith('highwater/') and not (mod / 'meshes' / model).exists(): yield f'{model} is missing'
    yield from (f'door {form:x} does not lead back' for form, other in doors.items() if doors.get(other) != form)
    for path in (mod / 'meshes/HighWater').glob('*.nif'):
        for picture in {name.decode('latin1').replace('\\', '/') for name in re.findall(rb'(?i)textures[\\/]highwater[\w\\/ .]*?\.dds', path.read_bytes())}:
            if not (mod / picture).exists(): yield f'{path.name} asks for {picture}, which is missing'
    astray = collections.Counter(world for world, *_ in outside((mod / 'HighWater.esp').read_bytes()) if world == 'HWGlades')
    yield from (f'{many} things in {world} lie outside the square they are filed under' for world, many in astray.items())
    yield from (f'the goal "{words}" points at {who:x}, which is nowhere' for _, words, who in GOALS if who not in forms)
    begun = {line.goes_to for *_, line in spoken()}
    yield from (f'nobody can bring about stage {stage}' for stage, *_ in STAGES if stage not in begun)
    yield from (f'{speaker.name} has no recording of "{line.answer}"' for number, speaker, topic, line in spoken() if not (mod / f'{file(number, speaker, topic)}.wav').exists())


if __name__ == '__main__':
    found = list(faults(Path(sys.argv[1])))
    print('\n'.join(found) or 'nothing is wrong')
    sys.exit(bool(found))
