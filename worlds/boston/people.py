"""Puts people into the baked block who go about their day, and the walking paths that they need.

python -m worlds.boston.people <folder with FCBoston.esp> <new folder> [--guests]

The paths are Fallout 4's own (paths.py), and so are the spots where somebody leans, sits or works, and the long round through the south.
The people are New Vegas's: faces, clothes, voices and routines. ``SCENE`` is the part done by hand: who does what in the street and in the square.
"""
import argparse
import json
import math
import struct
from collections import namedtuple
from pathlib import Path

import numpy as np

from worlds.cast import mod
from worlds.crosscountry.records import children, group, rec, ref, sub
from worlds.plugin_records import body, fields, records

from . import character, paths
from .bake import MASTER, NAME
from .block import COMMONWEALTH, LIFT, form
from .owned import Files, Master, text
from .quest import copied

PLUGIN, MINE = 'FCBostonFolk.esp', 2 << 24
USE_NEAR, ROUND, ROUND_ARMED, WANDER = 0x1583b3, 0x25482, 0x13dbdb, 0x25754       # New Vegas's routines: the spot beside you, a round from marker to marker, the same with a gun in hand, and wherever within 15 metres
SPOTS = dict(warm=0x25751, talk=0x11f89b, smoke=0xae8b3, folded=0x13441e, sweep=0x7e61c, mend=0x63410, guard=0x40850, shop=0xae8b4, browse=0xbe7e0, yard=0x1a336,
             lean=0x1cfb2, floor=0x6d086, work=0xb24dd, bench=0xe5744)
STEP, BARREL, CART = 0x6a230, 0x9cf54, 0x10a713                     # a stop on a round, a barrel with fire in it, and a cart to sell from
OLD_SPOTS = {'NPCInvWallLean01': 'lean', 'NPCInvGroundSit': 'floor', 'NPCStandingInvGuardPost': 'guard', 'NPCKneelWrenchVertical': 'work', 'NPCSearchStanding': 'mend', 'NPCBarInvShopKeep': 'shop'}
OLD_ROUND = 0x186f29, 0x186f2a, 0x186f2b, 0x186f2c                 # a guard's way past the diner, in Fallout 4's own order
ALIKE = range(0x15e582, 0x15e587), range(0x15e587, 0x15e58c), range(0x15e58c, 0x15e591), range(0x15e591, 0x15e594), range(0x15e594, 0x15e599), range(0x15e599, 0x15e59e), range(0x15e59e, 0x15e5a3), range(0x15e5a3, 0x15e5a8)
LOCALS = [some[k] for k in range(5) for some in ALIKE if k < len(some)]     # New Vegas's townspeople, mixed so that no two alike stand together
GUARDS, TRADERS = [*range(0x165067, 0x16506f), *range(0x16506f, 0x165076)], [0x165061, 0x16505d, 0x165060]
CLOTHES = [0x1cbdb, 0xb1056, 0x1ba00, 0x5bb6f, 0x2b385, 0x18de5, 0x5c682, 0xbf6fd, 0x340d1, 0x1ba00, 0x340cf, 0x1cbdb, 0x5bb70]      # what townspeople wear: New Vegas's own worn everyday clothes
HATS = [0, 0x340c8, 0, 0x28ff9, 0, 0, 0x28ffa, 0, 0x9b189, 0, 0x340cd]                 # and what some have on their heads. Thirteen and eleven: no pair comes twice in this crowd
OWN_THINGS = 0x100
LIKE = 0x15e594                                                     # whose numbers a guest gets
FROM_MODEL = 0x14b                                                  # what a person takes from that model: looks, numbers, clothes and weapons. The routine, the name and the manners are ours
NEAR = 90                                                           # a spot further than this from any path is out of reach

Spot = namedtuple('Spot', 'what x y turn who')
SCENE = [
    # the square: a fire to stand at, a cart to buy from, and a bench
    *(Spot('warm', 31546 + 62 * math.sin(a), -13155 + 62 * math.cos(a), math.degrees(a) + 180, 'local') for a in (.5, 2.4, 4.4)),
    Spot('shop', 31729, -13640, 180, 'trader'), Spot('browse', 31716, -13790, 5, 'local'),
    Spot('bench', 31300, -13150, 90, 'local'), Spot('floor', 31430, -13010, 140, 'local'),
    # two who talk, here and there
    Spot('talk', 30876, -11392, 60, 'local'), Spot('talk', 30946, -11352, 240, 'local'),
    Spot('talk', 31825, -13040, 200, 'local'), Spot('talk', 31801, -13106, 20, 'local'),
    Spot('talk', 31940, -14530, 100, 'local'), Spot('talk', 32010, -14542, 280, 'local'),
    # alone, and busy
    Spot('smoke', 31413, -11773, 300, 'local'), Spot('folded', 31184, -11421, 150, 'guard'), Spot('sweep', 31397, -12252, 200, 'local'),
    Spot('mend', 31706, -12474, 90, 'local'), Spot('guard', 31946, -13530, 300, 'guard'), Spot('smoke', 30725, -12211, 45, 'local'),
]
ROUNDS = [      # the stops, and who walks: they start spread along the way
    ([(31184, -11421), (31413, -11773), (31567, -12851), (31624, -13436), (31903, -14057), (31946, -13530), (31825, -13078), (31706, -12474)], ('guard', 'local', 'local', 'local', 'local')),
    ([(30648, -11251), (30824, -11631), (30725, -12211), (30384, -12329), (30559, -11455)], ('local', 'guard', 'local')),
]
GUESTS = [('CompanionPiper', 'folded', 31560, -13560, 20)]          # people of Fallout 4, made by character.py: who, what they do, where
WANDERERS = [(31349, -13307), (31644, -13986), (32318, -13054), (30445, -11067)]


class Ground:
    """The paths as one surface to stand on. Only the part that leads everywhere counts."""

    def __init__(self, meshes):
        part = paths.parts(meshes)
        size = {}
        for p in part.values():
            size[p] = size.get(p, 0) + 1
        self.part, self.main = part, max(size, key=size.get)
        self.corners = np.array([meshes[m].points[meshes[m].corners[n]] for (m, n), p in part.items() if p == self.main], float)

    def at(self, x, y, z=None):
        """The height to stand at, or nothing where no path is. Between two floors the one nearer to ``z`` counts."""
        a, b, c = (self.corners[:, i] for i in range(3))
        whole = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        whole = np.where(abs(whole) < 1e-6, np.nan, whole)
        v = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (y - a[:, 1]) * (c[:, 0] - a[:, 0])) / whole
        w = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (b[:, 1] - a[:, 1]) * (x - a[:, 0])) / whole
        here = (v >= -1e-3) & (w >= -1e-3) & (v + w <= 1.001)
        if not here.any():
            return None
        high = (a[:, 2] + v * (b[:, 2] - a[:, 2]) + w * (c[:, 2] - a[:, 2]))[here]
        return float(high[np.argmin(abs(high - z))] if z is not None else high.min())

    def near(self, x, y, z):
        """Whether somebody who walks can get to a spot."""
        return float(np.sqrt(((self.corners.mean(1) - (x, y, z)) ** 2).sum(1)).min()) < NEAR * 2


def old_spots(master, cells):
    """Fallout 4's own spots in these cells that we have something for, and the stops of its round: (what, place, turn), {number: place}."""
    names = {r.form: text(dict(r.fields()).get(b'EDID', b'')) for r in master.rows((b'FURN',), (b'FURN',))}
    found, stops = [], {}
    for r in master.rows((b'WRLD',), (b'REFR',)):
        if not any(kind == 1 and form(label) == COMMONWEALTH for kind, label in r.parents):
            continue
        said = dict(r.fields())
        what = OLD_SPOTS.get(names.get(form(said[b'NAME']))) if b'NAME' in said else None
        if not what and r.form not in OLD_ROUND:
            continue
        x, y, z, _, _, turn = struct.unpack('<6f', said[b'DATA'])
        z += LIFT
        if r.form in OLD_ROUND:
            stops[r.form] = x, y, z
        elif (int(x // 4096), int(y // 4096)) in cells and not r.flags & 0x820 and b'XESP' not in said:
            found.append((what, (x, y, z), math.degrees(turn)))
    return found, stops


def person(number, title, base, source, routine, wears=()):
    """Somebody who looks, dresses and is armed like one of New Vegas's people, but minds our business."""
    said, model = b'', FROM_MODEL & ~OWN_THINGS if wears else FROM_MODEL
    for key, value in source:
        if key == b'EDID':
            value = title.encode() + b'\0'
        elif key == b'FULL':
            value = b'Guard\0' if base in GUARDS else b'Trader\0' if base in TRADERS else b'Settler\0'
        elif key == b'ACBS':
            value = value[:22] + struct.pack('<H', model)
            said += sub('ACBS', value)
            continue
        elif key == b'AIDT':
            said += b''.join(sub('CNTO', struct.pack('<Ii', thing, 1)) for thing in wears)
            value = bytes((0, 2)) + value[2:]                       # starts no fight, and stands by friends
        elif key == b'CNAM':
            said += sub('PKID', routine)
        elif key == b'VTCK':
            said += sub('VTCK', value) + sub('TPLT', base)
            continue
        elif key in (b'PKID', b'SNAM', b'SCRI', b'TPLT', b'INAM') or wears and key in (b'CNTO', b'COED'):
            continue
        said += sub(key.decode(), value)
    return rec('NPC_', number, said)


def guest(looks, number, title, source):
    """The record of one of Fallout 4's people: the numbers and the manners of a townsperson, with a race, a head and clothes of their own."""
    rows = []
    for key, value in source:
        if key in (b'PKID', b'SNAM', b'SCRI', b'TPLT', b'INAM', b'CNTO', b'COED', b'PNAM', b'HNAM', b'ENAM', b'HCLR', b'LNAM'):
            continue
        if key == b'AIDT':
            rows.append(('CNTO', struct.pack('<Ii', looks.forms['suit'], 1)))
            value = bytes((0, 2)) + value[2:]
        elif key == b'CNAM':
            rows.append(('PKID', USE_NEAR))
        elif key == b'ACBS':
            woman = looks.SEX == b'FNAM'
            value = struct.pack('<I', struct.unpack_from('<I', value)[0] & ~1 | woman) + value[4:22] + bytes(2)
        value = {b'EDID': f'FCBoston{looks.name}', b'FULL': title, b'RNAM': looks.forms['race'], b'NAM6': struct.pack('<f', 1)}.get(key, value)
        rows.append((key, bytes(len(value)) if key in mod.FITTED else value))
        if key == b'DNAM':
            rows += looks.face()
    return mod.record('NPC_', number, rows)


def build(baked, folder, guests=False):
    files = Files()
    master = Master(files.folder / 'Fallout4.esm')
    homes, solid = {}, {tuple(at) for at in json.loads((baked / 'about.json').read_text())['cells']}       # the city round the block has no solid houses: nobody goes there
    for tag, number, flags, said, _ in copied(baked / f'{NAME}.esp', lambda tag, _: tag in (b'WRLD', b'CELL')):
        if tag == b'WRLD':
            world = number, said
        elif b'XCLC' in dict(said):
            if struct.unpack_from('<2i', dict(said)[b'XCLC']) in solid:
                homes[struct.unpack_from('<2i', dict(said)[b'XCLC'])] = number, flags, said
        else:
            root = number, flags, said
    meshes = paths.of_cells(master, set(homes))
    ground, last = Ground(meshes), [MINE | 0x7ff]

    def new():
        last[0] += 1
        return last[0]

    made, listing = paths.records(meshes, world[0], {at: h[0] for at, h in homes.items()}, {m: new() for m in meshes})
    spots, stops = old_spots(master, set(homes))
    scene = [(s.what, (s.x, s.y, ground.at(s.x, s.y)), s.turn, s.who) for s in SCENE]
    scene += [(what, place, turn, 'guard' if what == 'guard' else 'local') for what, place, turn in spots if ground.near(*place)]
    lost = [s for s in scene if s[1][2] is None]
    if lost:
        raise ValueError(f'No path leads to {lost}')
    pools = dict(local=iter(LOCALS * 9), guard=iter(GUARDS * 9), trader=iter(TRADERS * 9))
    wanted, kept, people, told = [], b'', b'', dict(spots=0, rounds=0, wander=0)

    def somebody(who, place, turn, routine, towards=None, what='wander'):
        base, number, here = next(pools[who]), new(), new()
        wanted.append((number, base, routine))
        link = sub('XLKR', towards) if towards else b''
        people_here.append((here, what, place))
        return ref(here, number, place, turn, name=f'FCBostonFolk{len(wanted):02}', persist=True, extra=link, kind='ACHR')

    people_here = []
    kept += ref(new(), BARREL, (31546, -13155, ground.at(31546, -13155)), persist=True)
    kept += ref(new(), CART, (31729, -13715, ground.at(31729, -13715)), 90, persist=True)
    for what, place, turn, who in scene:
        kept += ref(new(), SPOTS[what], place, turn, persist=True) + somebody(who, place, turn, USE_NEAR, what=what)
        told['spots'] += 1
    old = [(x, y, z) for x, y, z in (stops[k] for k in OLD_ROUND)]
    for stops_, walkers in [*(([(x, y, ground.at(x, y)) for x, y in way], who) for way, who in ROUNDS), (old, ('guard', 'local'))]:
        marks = [new() for _ in stops_]
        for i, place in enumerate(stops_):
            there = stops_[(i + 1) % len(stops_)]
            kept += ref(marks[i], STEP, place, math.degrees(math.atan2(there[0] - place[0], there[1] - place[1])), persist=True, extra=sub('XLKR', marks[(i + 1) % len(marks)]))
        for i, who in enumerate(walkers):
            at = i * len(stops_) // len(walkers)                    # spread along the way
            kept += somebody(who, stops_[at], 0, ROUND_ARMED if who == 'guard' else ROUND, marks[(at + 1) % len(marks)], 'round')
            told['rounds'] += 1
    for x, y in WANDERERS:
        kept += somebody('local', (x, y, ground.at(x, y)), 0, WANDER)
        told['wander'] += 1

    invited = []
    for who, what, x, y, turn in GUESTS if guests else ():
        place = x, y, ground.at(x, y)
        invited.append(new())
        here = new()
        people_here.append((here, 'guest', place))
        kept += ref(new(), SPOTS[what], place, turn, persist=True) + ref(here, invited[-1], place, turn, name=f'FCBostonRef{who}', persist=True, kind='ACHR')

    raw = (Path(files.folder).parents[1] / 'Fallout New Vegas/Data' / MASTER).read_bytes()
    bases = {base for _, base, _ in wanted} | {LIKE}
    sources = {number: list(fields(body(raw, flags, at, size))) for tag, number, flags, at, size, _ in records(raw, tops=(b'NPC_',)) if number in bases}
    for n, (number, base, routine) in enumerate(wanted):
        wears = [thing for thing in (CLOTHES[n % len(CLOTHES)], HATS[n % len(HATS)]) if thing] if base in LOCALS else ()
        people += person(number, f'FCBostonSoul{n:02}', base, sources[base], routine, wears)

    sections = {}
    for (who, *_), number in zip(GUESTS if guests else (), invited):
        looks, one, about = character.convert(who, folder, last[0] + 1)
        last[0] += len(looks.forms)
        for kind, rows in {**looks.records(mod.fields(raw, mod.RACE_OF, b'RACE')), 'ARMO': looks.garment(mod.fields(raw, CLOTHES[0], b'ARMO'), f"{one.name}'s clothes")}.items():
            sections[kind] = sections.get(kind, b'') + rows
        people += guest(looks, number, one.name, sources[LIKE])
        told.setdefault('guests', []).append(about)

    def again(tag, number, flags, said):
        return rec(tag, number, b''.join(sub(k.decode(), v) for k, v in said), flags)

    blocks = {}
    for (x, y), (number, flags, said) in homes.items():
        inner = again('CELL', number, flags, said) + (children(number, 9, made[x, y]) if (x, y) in made else b'')
        some = blocks.setdefault((y // 32, x // 32), {})
        some[y // 8, x // 8] = some.get((y // 8, x // 8), b'') + inner
    cells = again('CELL', *root) + children(root[0], 8, kept)
    for at, parts in sorted(blocks.items()):
        cells += group(struct.pack('<hh', *at), 4, b''.join(group(struct.pack('<hh', *s), 5, d) for s, d in sorted(parts.items())))
    data = b''.join(group(kind, 0, sections[kind]) for kind in ('HDPT', 'HAIR', 'EYES', 'RACE', 'ARMO') if kind in sections) + group('NPC_', 0, people) + group('NAVI', 0, listing) + group('WRLD', 0, again('WRLD', world[0], 0, world[1]) + group(world[0], 1, cells))
    top = sub('HEDR', struct.pack('<fII', 1.34, last[0] & 0xffffff, last[0] + 1)) + sub('CNAM', 'OpenNV by Filthy Casuals') + sub('SNAM', 'Made on this PC from the player\'s own Fallout 4. Do not share it.')
    top += b''.join(sub('MAST', name) + sub('DATA', bytes(8)) for name in (MASTER, f'{NAME}.esp'))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / PLUGIN).write_bytes(rec('TES4', 0, top) + data)
    told.update(people=len(wanted), meshes=len(meshes), triangles=sum(len(m.corners) for m in meshes.values()), together=len(ground.corners),
                who=[(here & 0xffffff, what, [round(v) for v in place]) for here, what, place in people_here])
    (folder / 'about-folk.json').write_text(json.dumps(told))
    print(json.dumps({k: v for k, v in told.items() if k != 'who'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('baked', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--guests', action='store_true', help='Fallout 4\'s own people too')
    args = parser.parse_args()
    build(args.baked, args.folder, args.guests)
