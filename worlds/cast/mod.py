"""Gives a person of the old lands the body we made for them: a small mod that lies over the finished land.

    python -m worlds.cast.mod <person> <sculpt.npz> <suit.npz> <finished Data folder> <our Data folder>

The person keeps their place, voice, words and quests. Only the look is ours: a race of one with a head of its own, hair,
beard and brows, eyes, and clothes.
"""
import importlib
import struct
import sys
from pathlib import Path

import numpy as np

from .. import home
from ..crosscountry import records as R
from ..names import MAKER
from . import native
from .suit import suit
from .texture import highlights, save

PLUGIN = 'CastTest.esp'
RACE_OF, SUIT_OF, OUR_PLACE = 0x19, 0x104184, 'FCWorlds\\Cast'
PARTS = {0: 'head', 2: 'gums', 3: 'lower', 4: 'upper', 5: 'tongue', 6: 'left', 7: 'right'}     # numbers of a race's head parts
FITTED = b'FGGS', b'FGGA', b'FGTS'               # the numbers of the game's own face maker
FIRST = 0x800


def fields(raw, form, kind):
    """The fields of one record of a plugin."""
    for tag, own, flags, at, size, _ in R.records(raw, tops=(kind,)):
        if own == form:
            return list(R.fields(R.body(raw, flags, at, size)))
    raise KeyError(f'{kind} {form:x}')


def masters(raw):
    size = struct.unpack_from('<I', raw, 4)[0]
    return [R.text(v) for t, v in R.fields(raw[24:24 + size]) if t == b'MAST']


def record(kind, form, rows):
    return R.rec(kind, form, b''.join(R.sub(t if isinstance(t, str) else t.decode(), v) for t, v in rows))


class Looks:
    """The files of one person and the records that name them."""

    SEX = b'MNAM'                                # the half of a race that holds his head. FNAM is hers

    def __init__(self, name, parts, folder, first):
        self.name, self.parts, self.folder = name, parts, folder
        self.forms = {kind: first + k for k, kind in enumerate(('race', 'hair', 'eyes', 'beard', 'brows', 'suit'))}

    def path(self, part):
        return f'{OUR_PLACE}\\{self.name}_{part}'

    def drawn(self, part, colour, bumps, cut=0):
        """Saves the pictures of a part and gives their names."""
        save(self.folder/'textures'/self.path(part), colour, bumps, cut)
        return [f'textures\\{self.path(part)}{end}.dds' for end in ('', '_n')]

    def dress(self, bones, parts):
        parts = [(name, piece, self.drawn(name, *pictures)) for name, (piece, *pictures) in parts.items()]
        (self.folder/'meshes'/(self.path('suit') + '.nif')).write_bytes(native.clothes(bones, parts))

    def write(self):
        for part, (piece, colour, bumps, kind) in self.parts.items():
            strands = kind in ('hair', 'beard') and colour.shape[2] == 4
            pictures = self.drawn(part, colour, bumps, native.CUT / 255 if strands else 0)
            if strands:
                save(self.folder/'textures'/(self.path(part) + '_hl'), highlights(colour))
                pictures.append(f'textures\\{self.path(part)}_hl.dds')
            mesh = self.folder/'meshes'/self.path(part)
            mesh.parent.mkdir(parents=True, exist_ok=True)
            if kind == 'head':
                save(self.folder/'textures'/(self.path(part) + '_sk'), np.full((32, 32, 3), (.085, .026, .02)))
                raw = native.head(piece, BONES, [*pictures, f'textures\\{self.path(part)}_sk.dds'])
                mesh.with_suffix('.egt').write_bytes(native.unpainted())
            else:
                raw = native.loose(f'{self.name}_{part}', piece, pictures, kind)
            mesh.with_suffix('.nif').write_bytes(raw)
            moves, count = native.movements(piece)
            if kind == 'hair':
                for title in ('hat', 'nohat'):
                    mesh.with_name(mesh.name + title + '.egm').write_bytes(native.unshaped(len(piece.points)))
            else:
                mesh.with_suffix('.tri').write_bytes(moves)
                mesh.with_suffix('.egm').write_bytes(native.unshaped(count))

    def race(self, source):
        """The game's race with every part of the head exchanged. Hands and body stay."""
        rows, part, sex, on_head = [], None, None, False
        for tag, value in source:
            if tag in (b'NAM0', b'NAM1'):
                on_head = tag == b'NAM0'
            elif tag in (b'MNAM', b'FNAM'):
                sex = tag
            elif tag == b'INDX':
                part = R.ui(value)
            own = on_head and sex == self.SEX and part in PARTS
            if own and tag == b'MODL':
                rows.append((tag, self.path(PARTS[part]) + '.nif'))
                if part in (6, 7):
                    continue
                rows.append(('ICON', self.path(PARTS[part]) + '.dds'))
            elif tag == b'EDID':
                rows.append((tag, f'FCCast_{self.name}_race'))
            elif tag == b'DATA':
                rows.append((tag, value[:-4] + R.u(R.ui(value[-4:]) & ~1)))      # nobody can choose to be him
            elif tag in (b'HNAM', b'ENAM'):
                rows.append((tag, value + R.u(self.forms['hair' if tag == b'HNAM' else 'eyes'])))
            elif tag in FITTED:
                rows.append((tag, bytes(len(value))))
            elif not (own and tag in (b'MODT', b'MODD', b'ICON')):
                rows.append((tag, value))
        return record('RACE', self.forms['race'], rows)

    def records(self, race):
        said = lambda what: [('EDID', f'FCCast_{self.name}_{what}'), ('FULL', self.name.title())]
        mesh = lambda part: ('MODL', self.path(part) + '.nif')
        return {'HAIR': record('HAIR', self.forms['hair'], [*said('hair'), mesh('hair'), ('ICON', self.path('hair') + '.dds'), ('DATA', b'\4')]),
                'HDPT': b''.join(record('HDPT', self.forms[p], [*said(p), mesh(p), ('DATA', b'\0')]) for p in ('beard', 'brows')),
                'EYES': record('EYES', self.forms['eyes'], [*said('eyes'), ('ICON', self.path('left') + '.dds'), ('DATA', b'\0')]),
                'RACE': self.race(race)}

    def garment(self, source, title):
        """A garment that wears like the game's own of that kind, and looks like ours."""
        rows, left = [], (b'MODS', b'MO2S', b'MO3S', b'MODT', b'MO2T', b'MO3T')
        for tag, value in source:
            new = {b'EDID': f'FCCast_{self.name}_suit', b'FULL': title, b'MODL': self.path('suit') + '.nif'}.get(tag, value)
            if tag not in left:
                rows.append((tag, new))
        return record('ARMO', self.forms['suit'], rows)

    def person(self, source, who):
        """The land's own record of them, in the new body."""
        rows = []
        for tag, value in source:
            if tag == b'CNTO' and R.ui(value[:4]) in who.LEFT_IN_CHAIR:
                continue
            if tag == b'CNTO' and R.ui(value[:4]) in who.UNDRESS:
                value = R.u(self.forms['suit']) + value[4:]
            if tag in (b'PNAM', b'HNAM', b'ENAM', b'HCLR', b'LNAM'):
                continue
            new = {b'RNAM': self.forms['race'], b'NAM6': struct.pack('<f', who.HEIGHT), b'FULL': who.TITLE}.get(tag, value)
            rows.append((tag, bytes(len(value)) if tag in FITTED else new))
            if tag == b'DNAM':
                rows += [('PNAM', self.forms['beard']), ('PNAM', self.forms['brows']), ('HNAM', self.forms['hair']), ('LNAM', struct.pack('<f', .5)),
                         ('ENAM', self.forms['eyes']), ('HCLR', bytes(who.HAIR_COLOUR) + b'\0')]
        return rows


BONES = 'Bip01 Spine2', 'Bip01 Neck1', 'Bip01 Head'


def plugin(sections, above):
    kept, R.MASTERS = R.MASTERS, tuple(above)
    try:
        return R.plugin(b''.join(R.group(kind, 0, sections[kind]) for kind in ('HDPT', 'HAIR', 'EYES', 'RACE', 'ARMO', 'NPC_') if kind in sections),
                        FIRST + 0x1000, description=f'{MAKER} | the cast, for trials')
    finally:
        R.MASTERS = kept


def main(name, sculpt, cloth, land, folder):
    who = importlib.import_module(f'{__package__}.{name}')
    land, folder = Path(land)/who.LAND, Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    raw, base = land.read_bytes(), (home.new_vegas()/'Data/FalloutNV.esm').read_bytes()
    above = [*masters(raw), land.name]
    looks = Looks(name, who.person(sculpt), folder, len(above) << 24 | FIRST)
    looks.write()
    looks.dress(*suit(cloth, who.NUMBER))
    sections = looks.records(fields(base, RACE_OF, b'RACE'))
    sections['ARMO'] = looks.garment(fields(base, SUIT_OF, b'ARMO'), who.SUIT)
    sections['NPC_'] = record('NPC_', who.FORM, looks.person(fields(raw, who.FORM, b'NPC_'), who))
    (folder/PLUGIN).write_bytes(plugin(sections, above))
    print({part: (len(piece.points), len(piece.faces)) for part, (piece, *_) in looks.parts.items()})


if __name__ == '__main__':
    main(*sys.argv[1:])
