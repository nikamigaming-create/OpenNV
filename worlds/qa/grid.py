"""Measures the lands of Fallout, Fallout 2, Tactics and Florida square by square, from the plugins as they were really built.

    python -m worlds.qa.grid [--write] [--plugin florida=D:/path/HighWater.esp]...

The large squares are those of the country map in docs/plan.md ("America, square by square"): rows A to H from north to south, columns 1
to 12 from west to east. The small ones are the game's own cells, 4096 units or 58.5 metres wide, and every room behind a door.
Fallout, Fallout 2 and Tactics bring their own maps. A square with a piece of one is "original" and counts as given. What lies between
is "ours", and so is every join. Florida has no original map: all of it is ours.

Nothing here can call a square finished. That takes somebody who walked it, and SEEN says who has seen what. Numbers only find faults.
"""
import argparse
import csv
import json
import re
import struct
import sys
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import home
from ..plugin_records import body, fields, records

CELL, QUADS, STEP = 4096, 32, 128                  # a cell, the pieces of ground along its side, and how wide one of them is
STEEP = 1.2                                        # rise over run that nobody walks up: fifty degrees
SEAM = 8.5                                         # units between two edges that should be one. Heights are kept in steps of eight
BARE = 2                                           # so many pieces or fewer, and nobody there: empty
ITEMS = {b'MISC', b'ALCH', b'WEAP', b'AMMO', b'ARMO', b'BOOK', b'NOTE', b'KEYM', b'CONT', b'IMOD', b'CCRD', b'CMNY', b'CHIP'}
IN_FACTION, IS_PERSON = 71, 72                     # what a line of talk asks of whoever says it
ANIMAL = re.compile(r"(?i)\b(rat|ra'at|gecko|radscorpion|giant ant|spore plant|repair bot|sentry bot)\b")     # nothing with a human body
NOT_MAPS = {'sites', 'pane'}                        # our own places beside the roads, and the dark behind a door
DOCS = Path(__file__).resolve().parents[1] / 'docs'
WORKTREES = home.ROOT / '.claude/worktrees'


@dataclass(frozen=True)
class Place:
    """One worldspace of a land: which large squares it covers, from north to south, and where the player's story starts in it."""
    world: str
    squares: tuple
    start: tuple                                   # x and y in units
    said: str


@dataclass(frozen=True)
class Land:
    title: str
    plugin: Path
    places: tuple
    more: tuple = ()                               # large squares that belong to the land and hold nothing yet
    export: Path = None                            # the original maps, as they were read
    prefix: str = ''                               # how the pieces of the original maps are named


OLD = WORKTREES / 'bespoke-towns/local/worlds'
LANDS = {
    'fallout-1': Land('Fallout', OLD / 'built/fallout-1/Data/FCFallout1.esp',
                      (Place('FCF1', ('D1', 'E1'), (26250, 141750), 'the cave of Vault 13'),
                       Place('FCF1Road', ('road',), (82300, 412), 'the road\'s end towards the Mojave')), (), OLD / 'exports/fallout-1', 'FCF1_'),
    'fallout-2': Land('Fallout 2', OLD / 'built/fallout-2/Data/FCFallout2.esp',
                      (Place('FCF2', ('B1', 'C1', 'D1'), (-115120, 114000), 'the temple of Arroyo'),
                       Place('FCF2Road', ('road',), (82300, 412), 'the road\'s end towards the Mojave')), (), OLD / 'exports/fallout-2', 'FCF2_'),
    'florida': Land('Florida', WORKTREES / 'interesting-albattani-141faa/local/high-water/mod/HighWater.esp',
                    (Place('HWMiami', ('G10',), (210, -7000), 'the boat before the hotel'),
                     Place('HWGlades', ('G10',), (0, 0), 'the middle of the swamp')), ('F9', 'F10', 'G9', 'H10')),
}
# What was looked at in the running game, by world or by original map. Only tests so far: no square was walked by a person at the controls.
SEEN = {'HWMiami': 'pictures of a test', 'HWGlades': 'pictures of a test', 'vault13': 'pictures of a test', 'v13ent': 'pictures of a test'}
# Original maps that belong to no place: chance meetings on the road, trials of the makers, and second versions of a map.
NOWHERE = re.compile('z?desert|desrt|mountn|mntcrvn|descrvn|city|coast|rnd|cave|bhrn|cardesrt|cowbomb|gammovie|colatruk|foot|fsauser|talkcow|tardis|usedcar|templat|junkdemo|.*_orig|newr[12]a|arvill2')


# ---- the ground ----

def heights(raw):
    """The 33 by 33 heights of a cell, south to north. The first number of a row counts on from the row below it, the others from their left."""
    grown = np.frombuffer(raw, 'i1', 1089, 4).reshape(33, 33).astype('i4')
    grown[:, 0] = np.cumsum(grown[:, 0])
    return (struct.unpack_from('<f', raw)[0] + np.cumsum(grown, 1)) * 8


def seams(cells):
    """For every cell the largest step to a neighbour, in units."""
    worst = defaultdict(float)
    for (x, y), here in cells.items():
        for there, mine, theirs in (((x + 1, y), here[:, -1], np.s_[:, 0]), ((x, y + 1), here[-1], np.s_[0])):
            if there in cells:
                step = float(np.abs(mine - cells[there][theirs]).max())
                worst[x, y], worst[there] = max(worst[x, y], step), max(worst[there], step)
    return worst


def walkable(ground):
    """Which quarters of the ground can be walked on. ``ground`` holds the heights of their corners, nan where there is none."""
    corners = np.stack([ground[:-1, :-1], ground[:-1, 1:], ground[1:, :-1], ground[1:, 1:]])
    with np.errstate(invalid='ignore'):
        return corners.max(0) - corners.min(0) <= STEEP * STEP * 1.42      # over the diagonal


def joined(open_):
    """Numbers every connected part of the open ground, by runs along each row. 0 is closed ground."""
    above, parent = [], [0]

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    numbers = np.zeros(open_.shape, 'i4')
    for y, row in enumerate(open_):
        edges = np.flatnonzero(np.diff(np.r_[0, row.astype('i1'), 0]))
        runs, k = [], 0
        for a, b in zip(edges[::2], edges[1::2]):
            mine = len(parent)
            parent.append(mine)
            while k < len(above) and above[k][1] <= a: k += 1
            other = k
            while other < len(above) and above[other][0] < b:
                parent[root(above[other][2])] = root(mine)
                other += 1
            runs.append((a, b, mine))
            numbers[y, a:b] = mine
        above = runs
    return np.array([root(k) for k in range(len(parent))])[numbers]


def reached(cells, start):
    """Which part of every cell can be walked to from the start over the bare ground, 0 to 1. Pieces that stand in the way do not count."""
    xs, ys = zip(*cells)
    x0, y0, wide, tall = min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    ground = np.full((tall * QUADS + 1, wide * QUADS + 1), np.nan, 'f4')
    for (x, y), rows in cells.items():
        a, b = (y - y0) * QUADS, (x - x0) * QUADS
        ground[a:a + 33, b:b + 33] = rows
    parts = joined(walkable(ground))
    i, j = int(start[1] // STEP - y0 * QUADS), int(start[0] // STEP - x0 * QUADS)
    around = parts[max(0, i - 6):i + 7, max(0, j - 6):j + 7]
    around = around[around > 0]
    if not len(around): return dict.fromkeys(cells, 0.)
    mine = parts == np.bincount(around).argmax()
    return {(x, y): float(mine[(y - y0) * QUADS:(y - y0 + 1) * QUADS, (x - x0) * QUADS:(x - x0 + 1) * QUADS].mean()) for x, y in cells}


def covered(box, x, y, turn, scale):
    """The cells that the box of a piece reaches into."""
    corners = np.array([(box[a], box[b]) for a in (0, 3) for b in (1, 4)]) * scale
    c, s = np.cos(turn), np.sin(turn)                                      # the game turns with the clock
    corners = corners @ np.array(((c, -s), (s, c))) + (x, y)
    (ax, ay), (bx, by) = np.floor(corners.min(0) / CELL).astype(int), np.floor(corners.max(0) / CELL).astype(int)
    return {(i, j) for i in range(ax, bx + 1) for j in range(ay, by + 1)}


def square_of(squares, y, low, high):
    """The large square of a row of cells: a land that covers several is cut into equal bands, the first in the north."""
    band = int((high - 1 - y) * len(squares) / (high - low))
    return squares[min(max(band, 0), len(squares) - 1)]


# ---- archives ----

def archive(path):
    """The files of one archive: name, then place, length and whether it is packed. And how many bytes of name stand before each."""
    with open(path, 'rb') as stream:
        head = stream.read(36)
        _, version, _, flags, folders, files, named, titles, _ = struct.unpack('<4s8I', head)
        lists = stream.read(folders * 16 + folders + named + files * 16 + titles)
    counts = [struct.unpack_from('<QII', lists, 16 * k)[1] for k in range(folders)]
    at, rows = 16 * folders, []
    for count in counts:
        long = lists[at]
        folder = lists[at + 1:at + long].decode('cp1252')
        at += 1 + long
        for k in range(count):
            _, size, place = struct.unpack_from('<QII', lists, at + 16 * k)
            rows.append((folder, size & 0x3fffffff, place, bool(size & 0x40000000) != bool(flags & 4)))
        at += 16 * count
    names = lists[at:at + titles].split(b'\0')
    return {f'{folder}\\{name.decode("cp1252")}'.lower(): (place, size, packed) for (folder, size, place, packed), name in zip(rows, names)}, bool(flags & 0x100)


def owned():
    """Everything that New Vegas and its add-ons bring along."""
    data = home.new_vegas() / 'Data'
    return data, {name for path in data.glob('*.bsa') for name in archive(path)[0]}


def pictures(raw):
    return {m.decode('cp1252').lower().replace('/', '\\') for m in re.findall(rb'(?i)textures[\\/][\w\\/ .()&+-]+?\.dds', raw)}


def lost_files(plugin, models, known):
    """Which models of the plugin are nowhere, and which pictures each model names that are nowhere."""
    folder, mine, sources = plugin.parent, set(), {}
    for path in folder.glob('*.bsa'):
        files, titled = archive(path)
        mine |= set(files)
        with open(path, 'rb') as stream:
            for name in {'meshes\\' + m for m in models} & set(files):
                place, size, packed = files[name]
                stream.seek(place)
                raw = stream.read(size)
                if titled: raw = raw[1 + raw[0]:]
                sources[name] = zlib.decompress(raw[4:]) if packed else raw
    loose = {str(p.relative_to(folder)).lower(): p for kind in ('meshes', 'textures') for p in (folder / kind).rglob('*') if p.is_file()}
    mine |= set(loose)
    for name in {'meshes\\' + m for m in models} & set(loose): sources[name] = loose[name].read_bytes()
    all_ = mine | known
    return {m for m in models if 'meshes\\' + m not in all_}, {name[7:]: gone for name, raw in sources.items() if (gone := pictures(raw) - all_)}


# ---- what stands in a square ----

@dataclass
class Square:
    """One cell or room, as counted."""
    name: str = ''
    ground: bool = False
    sea: bool = False
    pieces: int = 0                                 # that stand here
    over: int = 0                                   # that stand elsewhere and reach in here
    strayed: int = 0                                # kept in this cell, though they stand outside of it
    original: set = field(default_factory=set)
    doors: int = 0
    ways: list = field(default_factory=list)        # (this door, the door it leads to)
    paths: int = 0
    people: int = 0
    mute: int = 0                                   # people of our own making without a word of their own
    disguised: int = 0                              # animals and machines that were given a human body
    beasts: int = 0
    loot: int = 0
    lights: int = 0
    lost: set = field(default_factory=set)
    print: list = field(default_factory=list)


def kinds(paths):
    """What every form of the masters is, by number within its own file."""
    skip = {b'CELL', b'WRLD', b'DIAL', b'NAVI', b'IDLE', b'INFO', b'QUST', b'PACK'}
    found = []
    for path in paths:
        if not path.is_file():
            found.append({})
            continue
        table = {}
        with open(path, 'rb') as stream:
            head = stream.read(24)
            at = 24 + struct.unpack_from('<I', head, 4)[0]
            end = path.stat().st_size
            while at < end:
                stream.seek(at)
                tag, size, label = struct.unpack('<4sI4s', stream.read(12))
                if label not in skip:
                    stream.seek(at + 24)
                    raw, pos = stream.read(size - 24), 0
                    while pos < len(raw):
                        kind, long, _, number = struct.unpack_from('<4sIII', raw, pos)
                        if kind == b'GRUP': pos += 24
                        else:
                            table[number & 0xffffff] = kind
                            pos += 24 + long
                at += size
        found.append(table)
    return found


@dataclass
class Read:
    """A plugin, taken apart."""
    worlds: dict = field(default_factory=dict)      # name: (low x, low y, high x, high y)
    cells: dict = field(default_factory=dict)       # (world, x, y) or (room,): Square
    ground: dict = field(default_factory=lambda: defaultdict(dict))
    doors: dict = field(default_factory=dict)       # every door that leads somewhere: the one behind it
    models: dict = field(default_factory=dict)      # form: model
    bounds: dict = field(default_factory=dict)      # form: its box, from the lowest corner to the highest
    quests: list = field(default_factory=list)
    markers: list = field(default_factory=list)


def read(plugin, prefix=''):
    blob = plugin.read_bytes()
    held = list(records(blob))
    masters = [d.rstrip(b'\0').decode() for t, d in fields(body(blob, *held[0][2:5])) if t == b'MAST']
    data = owned()[0]
    foreign = kinds([data / master for master in masters])
    got, mine, titles, worlds, rooms, speaks, belongs = Read(), {}, {}, {}, {}, set(), defaultdict(set)
    whole = len(masters)
    said = []

    def kind(form):
        top, low = form >> 24, form & 0xffffff
        if top >= whole: return mine.get(form, (b'', ''))[0]
        return foreign[top].get(low, b'') if top < len(foreign) else b''

    for tag, form, flags, at, size, parents in held:
        if tag in (b'TES4', b'DIAL', b'NAVI'): continue
        if tag == b'INFO':
            for name, raw in fields(body(blob, flags, at, size)):
                if name == b'CTDA':
                    asks, who = struct.unpack_from('<HxxI', raw, 8)
                    if asks in (IN_FACTION, IS_PERSON): speaks.add(who)
            continue
        if tag == b'NAVM':
            said.append((tag, form, parents, None))
            continue
        rows = list(fields(body(blob, flags, at, size)))
        row = dict(rows)
        name = row.get(b'EDID', b'').rstrip(b'\0').decode('cp1252')
        if tag == b'WRLD':
            worlds[form] = name
            low, high = struct.unpack('<2f', row[b'NAM0']), struct.unpack('<2f', row[b'NAM9'])
            got.worlds[name] = tuple(int(v // CELL) for v in (*low, *high))
        elif tag == b'CELL':
            world = next((int.from_bytes(label, 'little') for kind_, label in parents if kind_ == 1), None)
            if b'XCLC' in row:
                key = worlds[world], *struct.unpack_from('<2i', row[b'XCLC'])
            else:
                key = (worlds[world], 'always') if world else (name,)
            rooms[form] = key
            square = got.cells.setdefault(key, Square())
            square.name = row.get(b'FULL', b'').rstrip(b'\0').decode('cp1252') or name
        elif tag in (b'REFR', b'ACHR', b'ACRE', b'LAND'): said.append((tag, form, parents, row))
        else:
            mine[form] = tag, name
            if tag in (b'NPC_', b'CREA'): titles[form] = row.get(b'FULL', b'').rstrip(b'\0').decode('cp1252')
            if b'OBND' in row: got.bounds[form] = struct.unpack('<6h', row[b'OBND'])
            if b'MODL' in row: got.models[form] = row[b'MODL'].rstrip(b'\0').decode('cp1252').lower()
            if tag in (b'NPC_', b'CREA'): belongs[form] = {int.from_bytes(raw[:4], 'little') for t, raw in rows if t == b'SNAM'}
            if tag == b'QUST': got.quests.append(row.get(b'FULL', b'').rstrip(b'\0').decode('cp1252'))
    for tag, form, parents, row in said:
        key = next((rooms.get(int.from_bytes(label, 'little')) for kind_, label in parents if kind_ == 6), None)
        if key is None: continue
        if tag == b'LAND':
            square = got.cells[key]
            square.ground = b'VHGT' in row
            if square.ground: got.ground[key[0]][key[1:]] = heights(row[b'VHGT'])
            continue
        if tag == b'NAVM':
            got.cells[key].paths += 1
            continue
        x, y, z = struct.unpack_from('<3f', row[b'DATA'])
        base = struct.unpack('<I', row[b'NAME'])[0]
        if len(key) > 1:
            here = key[0], int(x // CELL), int(y // CELL)
            if key[-1] != 'always' and key != here: got.cells[key].strayed += 1
            if base in got.bounds:
                scale = struct.unpack('<f', row[b'XSCL'])[0] if b'XSCL' in row else 1.
                for there in covered(got.bounds[base], x, y, struct.unpack_from('<f', row[b'DATA'], 20)[0], scale) - {here[1:]}: got.cells.setdefault((here[0], *there), Square()).over += 1
            key = here
        square = got.cells.setdefault(key, Square())
        what, title = kind(base), mine.get(base, (b'', ''))[1]
        if b'XMRK' in row: got.markers.append((row.get(b'FULL', b'').rstrip(b'\0').decode('cp1252'), key))
        if prefix and title.startswith(prefix) and (map_ := title[len(prefix):].split('_')[0]) not in NOT_MAPS: square.original.add(map_)
        square.print.append((base, round(x % CELL), round(y % CELL)))
        if tag == b'ACHR' or tag == b'ACRE':
            called = titles.get(base, '')
            if tag == b'ACRE' or ANIMAL.search(called):
                square.beasts += 1
                square.disguised += tag == b'ACHR'
            else:
                square.people += 1
                square.mute += base >> 24 >= whole and base not in speaks and not belongs[base] & speaks
            continue
        square.pieces += what not in (b'', b'LIGH') or base >> 24 >= whole
        square.doors += what == b'DOOR'
        square.loot += what in ITEMS
        square.lights += what == b'LIGH'
        if b'XTEL' in row:
            there = struct.unpack_from('<I', row[b'XTEL'])[0]
            got.doors[form] = there
            square.ways.append((form, there))
        if base in got.models: square.lost.add(got.models[base])
    return got


# ---- what a square is worth ----

def verdict(square, ours, step, share, twin, broken, gone, outdoors=True):
    """Its state in one word, and why. ``step`` to a neighbour, ``share`` that can be walked to, ``gone`` models and pictures."""
    if outdoors and not square.ground: return 'missing', ['no ground']
    faults = []
    if step > SEAM: faults.append(f'step of {step / 70:.1f} m at its edge')
    if broken: faults.append(f'{broken} doors lead nowhere')
    if gone: faults.append(f'{gone} models or pictures missing')
    if twin: faults.append(f'the same as {twin}')
    if square.strayed: faults.append(f'{square.strayed} pieces kept here that stand in other squares')
    if square.sea: return 'empty', ['open sea', *faults]
    if square.pieces + square.over <= BARE and not square.people + square.beasts: return 'empty', [f'{square.pieces + square.over} pieces, nobody', *faults]
    if outdoors and share < .02: faults.append('no way in on foot over the ground')
    if square.disguised: faults.append(f'{square.disguised} animals or machines with a human body')
    if square.mute: faults.append(f'{square.mute} of {square.people} people without a word')
    if ours and outdoors and not (square.people or square.beasts or square.loot or square.doors): faults.append('scenery only')
    if square.people + square.beasts and not square.paths: faults.append('somebody lives here without a path to walk on')
    if square.original and not square.paths and not (square.people + square.beasts): faults.append('no paths for anybody')
    if not outdoors and not square.lights: faults.append('no lamp')
    if not outdoors and not square.ways: faults.append('no door out')
    return 'rough', faults or ['nothing wrong measured, never walked']


FIELDS = ('land', 'large', 'square', 'kind', 'state', 'pieces', 'over', 'doors', 'ways', 'paths', 'people', 'mute', 'beasts', 'loot', 'lights', 'reached', 'seen', 'maps', 'why')


def measured(key, land, known):
    """Every small square of one land as a row of the table, and what else the land's plugin said."""
    got = read(land.plugin, land.prefix)
    lost_models, lost_pictures = lost_files(land.plugin, set(got.models.values()), known)
    rows, prints = [], {}
    for square in got.cells.values(): square.lost = {m for m in square.lost if m in lost_models or m in lost_pictures}
    for place in land.places:
        low_x, low_y, high_x, high_y = got.worlds[place.world]
        ground = got.ground[place.world]
        steps, share = seams(ground), reached(ground, place.start)
        for y in range(high_y - 1, low_y - 1, -1):
            for x in range(low_x, high_x):
                square = got.cells.get((place.world, x, y), Square())
                square.sea = square.ground and float(ground[x, y].max()) < sea_level(place.world) and square.pieces <= BARE
                mark = tuple(sorted(square.print))
                twin = prints.setdefault((place.world, mark), f'{x},{y}') if len(mark) > BARE else ''
                if twin == f'{x},{y}': twin = ''
                broken = sum(there not in got.doors for _, there in square.ways)
                state, why = verdict(square, not square.original, steps.get((x, y), 0.), share.get((x, y), 0.), twin, broken, len(square.lost))
                rows.append(dict(land=key, large=square_of(place.squares, y, low_y, high_y), square=f'{place.world} {x},{y}', kind='original' if square.original else 'ours',
                                 state=state, pieces=square.pieces, over=square.over, doors=square.doors, ways=len(square.ways), paths=square.paths, people=square.people, mute=square.mute,
                                 beasts=square.beasts, loot=square.loot, lights=square.lights, reached=f'{share.get((x, y), 0.):.2f}', seen=SEEN.get(place.world, ''), maps=' '.join(sorted(m for m in square.original if not re.search(r'm\d$', m))), why='; '.join(why)))
    for room, square in got.cells.items():
        if len(room) > 1: continue
        broken = sum(there not in got.doors for _, there in square.ways)
        state, why = verdict(square, False, 0., 1., '', broken, len(square.lost), outdoors=False)
        rows.append(dict(land=key, large=land.places[0].squares[0], square=room[0], kind='original' if land.prefix else 'ours', state=state, pieces=square.pieces, over=square.over, doors=square.doors,
                         ways=len(square.ways), paths=square.paths, people=square.people, mute=square.mute, beasts=square.beasts, loot=square.loot, lights=square.lights,
                         reached='', seen=next((SEEN[m] for m in square.original if m in SEEN), ''), maps=' '.join(sorted(m for m in square.original if not re.search(r'm\d$', m))), why='; '.join(why)))
    return rows, got, lost_models, lost_pictures


def sea_level(world):
    return {'FCF1': -280., 'FCF2': -280.}.get(world, -1e9)     # Florida's squares are under water on purpose


def unread(land, got):
    """Floors of the original maps that the plugin does not hold: (map, floor, the name on it). Chance meetings do not count."""
    there = {name for square in got.cells.values() for name in square.original}
    rooms = {key[0].lower() for key in got.cells if len(key) == 1}
    prefix = land.prefix.rstrip('_').lower()
    said = json.loads((land.export / 'ways.json').read_text(encoding='utf8'))
    places = json.loads((land.export / 'land.json').read_text(encoding='utf8'))['places']
    walked = connected({Path(way['map']).stem for place in places for way in place['ways']}, said)
    gone = []
    for row in said['maps']:
        name = Path(row['map']).stem.lower()
        if name not in walked and NOWHERE.match(name): continue
        numbered = any(re.fullmatch(name + r'm\d', one) for one in there)
        for floor in row['floors']:
            level = floor['elevation']
            outside = f'{name}m{level}' in there if numbered else name in there and level == 0
            if not outside and f'{prefix}{name}l{level}' not in rooms: gone.append((name, level, floor.get('name') or ''))
    return gone


def connected(starts, said):
    """Every map that can be walked to from the starts, by the edges, stairs and lifts of the originals."""
    near, lines = defaultdict(set), defaultdict(set)
    for row in said['maps']: near[Path(row['map']).stem] |= {Path(way['to']['map']).stem for way in row['edges'] + row['climbs'] if way['to']}
    for stop in said['lifts']: lines[stop['line']].add(Path(stop['map']).stem)
    for stops in lines.values():
        for stop in stops: near[stop] |= stops
    seen, todo = set(starts), list(starts)
    while todo:
        fresh = near[todo.pop()] - seen
        seen |= fresh
        todo += fresh
    return seen


# ---- Tactics: there is no plugin, only the original maps ----

TACTICS = home.ROOT / 'local/shared-export/new/fallout-tactics/missions'
TACTICS_SQUARES = (('C4', 'C5', 'C6', 'C7', 'C8'), ('D4', 'D5', 'D6', 'D7', 'D8'))


def on_the_country(at, wide, tall):
    """The large square of a point on the original's own world map, which covers C4 to D8."""
    row, column = min(int(at[1] * 2 / tall), 1), min(int(at[0] * 5 / wide), 4)
    return TACTICS_SQUARES[row][column]


def missions(folder):
    """Every mission of the original as one small square to be built: it has no ground in New Vegas."""
    said = json.loads((folder / 'campaign.json').read_text(encoding='utf8'))
    wide, tall = said['Squares']['Columns'] * said['Squares']['Side'], said['Squares']['Rows'] * said['Squares']['Side']
    where = {node['Mission'].rpartition('/')[2]: on_the_country(node['Place'], wide, tall) for node in said['Nodes'] if 'Place' in node}
    rows = []
    for path in sorted(folder.glob('*.json')):
        one = json.loads(path.read_text(encoding='utf8'))
        if 'Zones' not in one: continue
        spots = np.array([p['Is']['Position'] for kind in ('People', 'Items', 'Fixtures') for p in one[kind] if 'Position' in p['Is']] or [(0, 0, 0)], 'f8')
        size = np.ceil(np.ptp(spots[:, [0, 2]], axis=0) * 70 / CELL).astype(int) + 1
        name = path.stem
        large = where.get(name) or ('road' if name.startswith(('missiony', 'missionz')) else 'none')
        row = blank('tactics', large, name, 'original', name, f'read, about {size[0]} by {size[1]} cells, no ground in New Vegas')
        rows.append({**row, 'people': len(one['People']), 'loot': len(one['Items'])})
    return rows


def blank(land, large, square, kind, maps, why):
    """The row of a square that is not there."""
    return {**dict.fromkeys(FIELDS, 0), 'land': land, 'large': large, 'square': square, 'kind': kind, 'state': 'missing', 'reached': '', 'seen': '', 'maps': maps, 'why': why}


def summary(rows):
    """Large square, kind: how many small ones in each state."""
    table = defaultdict(Counter)
    for row in rows: table[row['large'], row['kind']][row['state']] += 1
    return table


def main(words=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--write', action='store_true', help='write docs/grid.csv')
    parser.add_argument('--plugin', action='append', default=[], help='land=path, to measure another build')
    said = parser.parse_args(words)
    other = dict(pair.split('=', 1) for pair in said.plugin)
    known, every = owned()[1], []
    for key, land in LANDS.items():
        if key in other: land = Land(**{**land.__dict__, 'plugin': Path(other[key])})
        rows, got, models, images = measured(key, land, known)
        every += rows
        print(f'\n== {land.title}: {land.plugin.name}, {len(rows)} small squares')
        for (large, kind), states in sorted(summary(rows).items()): print(f'{large:5}{kind:10}' + '  '.join(f'{k} {v}' for k, v in sorted(states.items())))
        print('models missing', len(models), sorted(models)[:5], '| models with pictures missing', len(images), list(images.items())[:3])
        print('quests', len(got.quests))
        faults = Counter(re.sub(r'[\d.,-]+', '#', why) for row in rows for why in row['why'].split('; '))
        for why, count in faults.most_common(16): print(f'{count:6} {why}')
        if land.export:
            gone = unread(land, got)
            every += [blank(key, 'inside', f'{name} {level}', 'original', name, f'floor "{title}" of the original not built') for name, level, title in gone]
            print('original floors not there', len(gone), ', '.join(f'{m} {n}'.strip() for m, _, n in gone))
        every += [blank(key, large, large, 'ours', '', 'nothing built') for large in land.more]
        for place in land.places:
            x, y = (int(v // CELL) for v in place.start)
            print('start', place.said, next(row for row in rows if row['square'] == f'{place.world} {x},{y}'))
        for name, where in got.markers:
            row = next((r for r in rows if r['square'] == f'{where[0]} {where[1]},{where[2]}'), None) if len(where) == 3 else None
            if row: print(f'   {name:32}{row["square"]:18}{row["state"]:7} reached {row["reached"]}  {row["why"]}')
    rows = missions(TACTICS)
    every += rows
    print('\n== Tactics', len(rows), 'missions read;', dict(Counter(row['large'] for row in rows)))
    if said.write:
        with open(DOCS / 'grid.csv', 'w', newline='', encoding='utf8') as stream:
            table = csv.DictWriter(stream, FIELDS)
            table.writeheader()
            table.writerows(every)
    return every


if __name__ == '__main__': sys.exit(0 if main() else 1)
