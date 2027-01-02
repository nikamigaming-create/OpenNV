"""The records of Miami round the town of the story: squares, houses, lamps, the far tiles, and the walls that hold a boat. city.py says what stands where."""
import numpy as np

import city
import company
import deco
import faraway
import shoals
from kit import nif, nights, theirs
from kit.models import said, write
from kit.records import CELL, OWN, P, flat_ground, hilly_ground, placed, record

UNIT, SPACING, POINTS = city.UNIT, 128, 33
WIDE = 2 * city.CELLS
# Forms. The first free one after the garage is 0x2880, and all of these lie past it. Whoever adds something adds it at the end of its list.
SQUARES, GROUNDS, PIECES, GLOWS, WINDOWS, LIVING, LYING, STANDS, SHINES = (OWN | n for n in (0x3000, 0x3200, 0x3400, 0x3500, 0x3520, 0x3640, 0x3700, 0x4000, 0x5000))      # people themselves: company.BOAT_PEOPLE, 0x3600
NEXT = 0x6000
SAND, ASPHALT = 0x103ff7, 0x1f95c                            # kinds of ground of the game
STREETS = ('across', 216., 15.), ('across', 299., 8.), ('along', -215., 11.), ('along', -131., 7.), ('along', -44., 8.), ('along', 42., 7.), ('along', 121., 8.), ('along', 249., 12.)      # which way, where, and half as wide as it is
LAMPS = {'Pile': ((255, 74, 48), 460, True), 'Market': ((255, 168, 84), 900, True), 'Lantern': ((255, 176, 96), 620, True), 'Beacon': ((255, 226, 170), 2600, False)}        # colour, how far it reaches, does it flicker


def squares(forms):
    """{square: (form, its ground)} out to where things stand. ``forms``: the squares that have a form and a ground of their own already."""
    made = {}
    for y in range(-city.CELLS, city.CELLS):
        for x in range(-city.CELLS, city.CELLS):
            n = (y + city.CELLS) * WIDE + x + city.CELLS
            cell, land = forms.get((x, y), (SQUARES + n, GROUNDS + n))
            made[x, y] = cell, record('LAND', land, bottom(x, y), packed=True)
    return made


def bottom(x, y):
    """The ground of one square. Streets are asphalt where the ground is high enough for a street to be seen."""
    north, east = np.meshgrid(*((np.arange(-1, POINTS + 1) * SPACING + side * CELL) / UNIT for side in (y, x)), indexing='ij')
    heights = np.round(city.ground(east, north) * UNIT / 8)
    steps = heights[1:-1, 1:-1].astype(int)
    if np.ptp(steps) == 0 and steps[0, 0] == round(city.SEA_FLOOR * UNIT / 8): return flat_ground(int(steps[0, 0]) * 8, SAND)
    rise, run = np.gradient(heights * 8, SPACING)
    normals = np.dstack([-run, -rise, np.ones_like(run)])[1:-1, 1:-1]
    normals *= 127 / np.linalg.norm(normals, axis=2, keepdims=True)
    east, north = east[1:-1, 1:-1], north[1:-1, 1:-1]
    road = np.max([city.ease((half + 1.5 - np.abs((north if way == 'across' else east) - middle)) / 2.) for way, middle, half in STREETS], axis=0)
    shallow = city.ease((steps * 8 / UNIT + 8) / 2.5)
    return hilly_ground(steps, normals, np.full((POINTS, POINTS, 3), .86), SAND, [(ASPHALT, road * shallow)])


def square(at): return tuple(int(np.floor(v / CELL)) for v in at[:2])


def units(at): return tuple(float(np.round(v * UNIT, 2)) for v in at)


def things(key, still, out, kinds):
    """Everything that city.py places, by square. ``kinds``: forms of the animals by name."""
    forms = {name: PIECES + n for n, name in enumerate(city.PIECES)}
    for name, piece in city.PIECES.items():
        still['STAT'] += said(key + 'City', name, 'STAT', forms[name], (piece.low, piece.high), model=piece.model)
    rows = {}
    for n, stand in enumerate(city.near()):
        at = units(stand.at)
        rows[square(at)] = rows.get(square(at), b'') + placed(STANDS + n, forms[stand.name], at, stand.turn, flags=ALWAYS_WHOLE if stand.name in city.PALMS else 0)
    glows = {name: GLOWS + n for n, name in enumerate(LAMPS)}
    for n, (at, kind) in enumerate(city.lamps()):
        at = units(at)
        rows[square(at)] = rows.get(square(at), b'') + placed(SHINES + n, glows[kind], at)
    alive = [(company.BOAT_PEOPLE + who, at, way, 'ACHR') for who, at, way in city.people()] + [(kinds[name], at, way, 'ACRE') for name, at, way in city.animals()]
    for n, (base, at, way, kind) in enumerate(alive):
        at = units(at)
        rows[square(at)] = rows.get(square(at), b'') + placed(LIVING + n, base, at, way, kind=kind)
    for where, lie in theirs.laid(city.belongings(), LYING, UNIT, city.CELLS).items(): rows[where] = rows.get(where, b'') + lie
    still['STAT'] += said(key, 'FarWindows', 'STAT', WINDOWS, write(out, key, 'FarWindows', None, far_windows(), solid=False))
    rows[0, 0] = rows.get((0, 0), b'') + placed(WINDOWS + 1, WINDOWS, (0., 0., 0.), flags=ALWAYS_WHOLE)
    return rows


# The mark by which the game draws the towers of its Strip from every end of the desert: the thing itself is never taken away. With it goes the
# mark of things that are seen in the distance.
ALWAYS_WHOLE = 0x10000 | 0x8000


def far_windows():
    """All lights that are seen from far away as one model: the rooms where somebody is awake, the lanterns on the piles, and the lamp of the
    lighthouse. A far tile has nothing that shines."""
    rooms = [(at, out, wide, high) for at, out, wide, high in city.windows()]
    round_about = [np.array((np.cos(a), np.sin(a))) for a in np.arange(4) * np.pi / 2]
    lanterns = [((at[0] + .2 * out[0], at[1] + .2 * out[1], at[2]), out, .4, .5) for at, kind in city.lamps() if kind == 'Pile' for out in round_about]
    beacon = [((at[0] + 1.1 * out[0], at[1] + 1.1 * out[1], at[2]), out, 2.2, 1.6) for at, kind in city.lamps() if kind == 'Beacon' for out in round_about]
    return [panes(rooms, (1., .8, .5)), panes(lanterns, (1., .24, .16)), panes(beacon, (1., .9, .7))]


def panes(lights, colour):
    """Upright shining squares. ``lights``: (place, the way out, width, height)."""
    corners, outward = [], []
    for at, out, wide, high in lights:
        along, up = np.array((-out[1], out[0], 0.)) * wide / 2, np.array((0, 0, high / 2))
        corners += [np.array(at) + a * along + b * up for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        outward += [(*out, 0.)] * 4
    many = len(lights)
    faces = (np.arange(many)[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3)
    skin = nif.Skin('textures\\king_tide\\lamplight.dds', 'textures\\king_tide\\lamplight_n.dds', glow=colour)
    return nif.Mesh(skin, np.array(corners) * UNIT, np.array(outward), np.tile([(0, 1), (1, 1), (1, 0), (0, 0)], (many, 1)).astype(float), np.ones((many * 4, 4)), faces)


def lamps(key): return b''.join(nights.lamp(GLOWS + n, f'{key}City{name}Light', colour, reach, flickers=flickers, strength=1.2) for n, (name, (colour, reach, flickers)) in enumerate(LAMPS.items()))


SOLID = set(deco.HOTELS) | {'Hotel', 'House'}                # of our own models
OPEN = {'Span', 'BrokenSpan', 'GateSpan', 'TornSpan', 'Wheel', 'Bridge'}


def horizon(out, world, own):
    """The far tiles, and the walls for the boat. ``own``: (name, its model, place in metres, turn) of what the town in the middle has."""
    near = [(s.name, s.at, s.turn) for s in city.near()]
    models = {name: (piece.model, piece.shape) for name, piece in city.PIECES.items()}
    for name, model, at, way in own:
        if name not in SOLID | OPEN: continue
        models[OURS + name] = model, 'solid' if name in SOLID else 'open'
        near.append((OURS + name, at, (0., 0., way)))
    places = [(name, np.array(units(at)), faraway.turned(turn)) for name, at, turn in near]
    beyond = [(s.name, np.array(units(s.at)), faraway.turned(s.turn)) for s in city.beyond()]
    land = faraway.City(out, world)
    corners = land.houses(models, [place for place in places + beyond if models[place[0]][1] != 'none'])
    land.sea(lambda x, y: city.ground(x / UNIT, y / UNIT) * UNIT, 1.)
    folder = out / 'nvse/user_defined_functions/KingTide/Walls'
    boxes, _ = shoals.write(folder, [corners[name] @ turn.T + at for name, at, turn in places if name in corners], city.CELLS * CELL)
    print(f'{world}: {boxes} boxes hold the boat, in {len(list(folder.glob("*.txt")))} scripts')


OURS = 'Own'                                                 # before the names of our models, for some of them are called like one of the game's
