"""The swamp as a land of the game: ground, water, weather, things, and who lives there. land.py puts it into the plugin."""
from dataclasses import dataclass

import numpy as np

import swamp
from kit import nights, theirs
from kit.building import FOLDER, UNIT, Skin
from kit.models import said, write
from kit.records import CELL, OWN, P, POINTS, RIM, SPACING, field, hilly_ground, placed, record, rim, soil, world
from kit.walkable import hills, meshes as walkable

KEY, REACH = 'HWGlades', 2                # cells from the middle to each side
WIDE, SEA_LEVEL = 2 * REACH, 1.

# Forms. Places are REFS + their row, so new ones go to the end of their list.
WORLD, PERSISTENT, WEATHER, CLIMATE, WATER, TONE = (OWN | n for n in range(0x1400, 0x1406))
MUD, MUD_PICTURES, MOSS, MOSS_PICTURES, LANTERN, SHINE = (OWN | n for n in range(0x1408, 0x140e))
THINGS, REFS, TILES = OWN | 0x1410, OWN | 0x1420, OWN | 0x1500
CELLS, MESHES, GROUNDS = (OWN | n for n in (0x1600, 0x1620, 0x1640))
SCATTERED, NEXT = OWN | 0x1700, 0x2000
LYING, SKINNERS = OWN | 0x1900, OWN | 0x1b00
BEYOND, FARTHER = OWN | 0x1830, OWN | 0x1d20     # trees and cells past the edge of what is walked

GLOWS = {name: Skin(f'{FOLDER}{name}.dds', f'{FOLDER}{name}_n.dds', shine=.6, gloss=40., glow=glow) for name, glow in (('egg', (.66, .85, .14)), ('flame', (1., .62, .25)))}


@dataclass
class Land:
    """What the plugin has to know about it."""
    world: bytes
    looks: dict
    lights: bytes
    people: bytes
    listed: tuple
    paths: int


def number(cell): return (cell[1] + REACH) * WIDE + cell[0] + REACH


def looks():
    """A low sun in green fog, the hour in which everything that eats comes out."""
    colours = dict(high=(46, 62, 66), fog=(150, 134, 88), cloud=(126, 122, 92), shade=(104, 112, 94), light=(255, 204, 128), sun=(255, 206, 130), low=(150, 134, 88), horizon=(150, 134, 88), far=(92, 100, 78))
    clouds = ('sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\NVCloudlight.dds')
    return {'IMGS': nights.tone(TONE, KEY + 'Tone', (.86, 1., .72), .10, 1.08), 'WTHR': nights.weather(WEATHER, KEY + 'Haze', colours, 500., nights.HIDDEN, clouds, [(150, 140, 100)] * 4, wind=8),
            'CLMT': nights.climate(CLIMATE, KEY + 'Climate', [(WEATHER, 100)]), 'WATR': nights.water(WATER, KEY + 'Water', (34, 34, 18), (9, 10, 5), (92, 98, 74), murk=110.),
            **{kind: a + b for kind, a, b in zip(('LTEX', 'TXST'), soil(MUD, KEY + 'Mud', MUD_PICTURES, 'mud'), soil(MOSS, KEY + 'Moss', MOSS_PICTURES, 'moss'))}}


def things(out):
    """Every thing with its bounds, in the order of their forms."""
    mound, eggs = swamp.nest()
    cypresses = (301, 17., 1.15), (302, 14.5, .95), (303, 19., 1.3), (304, 9., 1., True)
    made = {**{f'Cypress{n}': swamp.cypress(*kind) for n, kind in enumerate(cypresses)}, 'Nest': mound, 'Eggs': eggs, 'Stand': swamp.stand(), 'Log': swamp.log(), 'SunkBoat': swamp.boat()}
    return {name: write(out, KEY, name, build, skins=GLOWS) for name, build in made.items()}


def on(x, y, over=0.): return x, y, float(swamp.ground(x, y)) + over


def of_hut(x, y, z=swamp.DECK):
    """A place on the boat stand, seen from the stand."""
    angle = np.radians(swamp.HUT_TURN)
    return swamp.HUT[0] + x * np.cos(angle) - y * np.sin(angle), swamp.HUT[1] + x * np.sin(angle) + y * np.cos(angle), z


def belongings():
    """What people have brought here and left: the camp of the skinners, their shop, and those who came before them."""
    camp = lambda x, y, over=0.: on(swamp.CAMP[0] + x, swamp.CAMP[1] + y, over)
    counter = swamp.DECK + .95
    shop = [('nuka machine', (3.55, 2.75), 180), ('till', (1.0, -.80, counter), 180), ('radio', (2.3, -.78, counter), 170), ('beer', (1.6, -.85, counter), 0), ('beer', (1.72, -.76, counter), 40), ('whiskey', (.72, -.85, counter), 80),
            ('mattress', (-1.6, 2.2), 90), ('locker', (.6, 2.85), 90), ('rounds', (1.6, 2.9), 90), ('first aid', (3.9, 1.2, swamp.DECK + 1.3), 90), ('chair', (-2.6, -2.6), 160), ('soda crate', (.2, -2.9), 100),
            ('toolbox', (-3.9, -1.5), 20), ('rifle', (-2.0, -3.2), 60), ('cigarettes', (2.7, -.80, counter), 30), ('nuka-cola', (.6, -2.6), 0)]
    fire = [('campfire', (0, 0), 0), ('bedroll', (-2.5, .8), 80), ('bedroll', (.4, 2.7), 170), ('bedroll', (2.6, -.6), 262), ('soda crate', (-1.1, -1.9), 25), ('wooden crate', (2.4, 2.3), 310), ('duffle bag', (-2.7, -1.0), 60),
            ('shells', (2.3, 2.0, .50), 20), ('whiskey', (-1.0, -1.7, .52), 0), ('squirrel', (-1.2, -2.0, .52), 45), ('machete', (.95, -1.5), 100), ('grill', (3.1, -2.6), 200), ('beer', (-.5, 1.6), 0), ('beer', (-.3, 1.75), 0)]
    lost = [('duffle bag', on(-3.6, 9.4), 200), ('shotgun', on(-2.9, 9.0), 70), ('stimpak', on(-3.2, 8.8), 10), ('suitcase', on(6.4, 6.2), 40), ('radaway', on(-8.2, 8.3), 0), ('barrel', on(9.6, -2.2), 0)]
    here = lambda at: of_hut(*at)
    return [(name, here(at), way - swamp.HUT_TURN) for name, at, way in shop] + [(name, camp(*at), way) for name, at, way in fire] + lost


def places(forms, gator, frogs):
    """What scripts and other records can ask for: (name, base, place in metres, way it looks, kind, size)."""
    lantern = of_hut(-3.6, -2.3, swamp.DECK + 2.6)
    return [
        ('Nest', forms['Nest'], on(*swamp.NEST, .02), 0, 'REFR', 1.), ('Eggs', forms['Eggs'], on(*swamp.NEST, .02), 0, 'REFR', 1.), ('EggLight', SHINE, on(*swamp.NEST, 1.3), 0, 'REFR', 1.),
        ('Stand', forms['Stand'], (*swamp.HUT, 0), -swamp.HUT_TURN, 'REFR', 1.), ('Lantern', LANTERN, lantern, 0, 'REFR', 1.),
        ('Log', forms['Log'], on(-6.5, 6.6), -25, 'REFR', 1.), ('SunkBoat', forms['SunkBoat'], (*swamp.SUNK, -.42), 160, 'REFR', 1.),
        ('Mother', gator, on(3.9, 9.6, .1), 200, 'ACRE', 1.3), ('Gator1', gator, on(-7.6, 12.6, .1), 130, 'ACRE', 1.), ('Gator2', gator, on(-3.4, 3.4, .1), 260, 'ACRE', .85), ('Gator3', gator, on(-15.5, -4.5, .1), 60, 'ACRE', 1.05), ('Gator4', gator, on(13.5, -8.5, .1), 300, 'ACRE', .9),
        ('Frogs', frogs, (0, 0, 2.), 0, 'REFR', 1.), ('CampLight', LANTERN, on(*swamp.CAMP, .6), 0, 'REFR', 1.),
        *((f'Skinner{n + 1}', SKINNERS + n % 3, at, way, 'ACHR', 1.) for n, (at, way) in enumerate(((on(25.6, -35.6, .1), 40), (on(28.6, -31.6, .1), 220), (on(30., -35., .1), 290), (of_hut(-3.4, -2.6, swamp.DECK + .05), 200)))),
        ('Lost', theirs.DEAD, on(-2.6, 8.2, .3), 120, 'ACHR', 1.)]


def grounds():
    """The heights of all cells together, those of the rim too, in whole steps of 8 units, with their normals and where moss lies on the mud."""
    line = (np.arange((WIDE + 2 * RIM) * CELL // SPACING + 1) * SPACING - (REACH + RIM) * CELL) / UNIT
    x, y = np.meshgrid(line, line)
    steps = np.round(swamp.ground(x, y) * UNIT / 8).astype(int)
    south, east = np.gradient(steps * 8., SPACING)
    normals = np.dstack([-east, -south, np.ones_like(east)])
    normals = np.round(127 * normals / np.linalg.norm(normals, axis=2, keepdims=True))
    dry = steps * 8 / UNIT
    return x, y, steps, normals, np.clip((dry - .22) / .3, 0, 1) * np.clip(.62 + .9 * swamp.lumps(x, y, 6, 11), 0, 1)


def blocked(x, y, stands):
    """The squares in which something stands. A path does not go through them."""
    middle_x, middle_y = (x[:-1, :-1] + x[1:, 1:]) / 2, (y[:-1, :-1] + y[1:, 1:]) / 2
    closed = np.zeros(middle_x.shape, bool)
    for px, py, wide in stands: closed |= np.hypot(middle_x - px, middle_y - py) < wide
    return closed


def build(out, still, animals, frogs):
    """Writes the models, adds the things to ``still``, and gives the rest."""
    forms = {}
    for n, (name, bounds) in enumerate(things(out).items()):
        forms[name] = THINGS + n
        still['STAT'] += said(KEY, name, 'STAT', forms[name], bounds)

    lying = {}                                                             # records by the cell they lie in
    def lay(row, base, at, way=0., size=1.):
        spot = tuple(float(v) * UNIT for v in at)
        cell = tuple(int(v // CELL) for v in spot[:2])
        lying[cell] = lying.get(cell, b'') + placed(SCATTERED + row, base, spot, way, size=size)
    trees = swamp.trees()
    for n, (kind, tx, ty, way, size) in enumerate(trees): lay(n, forms[f'Cypress{kind}'], (tx, ty, float(swamp.ground(tx, ty)) + .15), way, size)
    for n, (kind, tx, ty, way, size) in enumerate(swamp.trees_beyond()): lay(BEYOND - SCATTERED + n, forms[f'Cypress{kind}'], (tx, ty, float(swamp.ground(tx, ty)) + .15), way, size)
    wide = 2 * swamp.HALF / swamp.TILES
    for n, ((column, row), low) in enumerate(sorted(swamp.undergrowth().items())):
        middle = (column + .5) * wide - swamp.HALF, (row + .5) * wide - swamp.HALF
        part = swamp.Build(1)
        part.add(low, (-middle[0], -middle[1], 0))
        still['STAT'] += said(KEY, f'Low{n}', 'STAT', TILES + n, write(out, KEY, f'Low{n}', part, solid=False))
        lay(len(trees) + n, TILES + n, (*middle, 0))

    for cell, rows in theirs.laid(belongings(), LYING, UNIT, REACH).items(): lying[cell] = lying.get(cell, b'') + rows

    x, y, steps, normals, moss = grounds()
    stands = [(tx, ty, 1.2 * size) for _, tx, ty, _, size in trees] + [(*swamp.NEST, 2.6), (*swamp.CAMP, 1.)]
    inner = slice(RIM * (POINTS - 1), (RIM + WIDE) * (POINTS - 1) + 1), slice(RIM * (POINTS - 1), (RIM + WIDE) * (POINTS - 1) + 1)
    paths, listed = walkable(hills(steps[inner] * 8, (-REACH * CELL,) * 2, blocked(x[inner], y[inner], stands)), WORLD, lambda c: CELLS + number(c), lambda c: MESHES + number(c))
    def ground(cell):
        """The LAND of a cell, of the rim too."""
        column, row = ((v + REACH + RIM) * (POINTS - 1) for v in cell)
        part = slice(row, row + POINTS), slice(column, column + POINTS)
        return hilly_ground(steps[part], normals[part], MUD, MOSS, moss[part])
    whole = [(x, y) for y in range(-REACH, REACH) for x in range(-REACH, REACH)]
    cells = {cell: (CELLS + number(cell), record('LAND', GROUNDS + number(cell), ground(cell), packed=True) + paths.get(cell, b'')) for cell in whole}
    cells.update(rim(REACH, FARTHER, ground))
    cells = {cell: (form, inside + lying.pop(cell, b'')) for cell, (form, inside) in cells.items()}
    if lying: raise ValueError(f'Things lie outside of every cell: {sorted(lying)}')
    stays = b''.join(placed(REFS + n, base, tuple(np.array(at) * UNIT), way, kind=kind, name=f'{KEY}{name}Place', persistent=True, size=size) for n, (name, base, at, way, kind, size) in enumerate(places(forms, animals['gator'], frogs)))
    return Land(world(WORLD, PERSISTENT, 'HWGlades', 'The Glades', (CLIMATE, WATER, TONE), (float(steps.min() * 8), SEA_LEVEL), REACH, cells, stays), looks(),
                nights.lamp(LANTERN, KEY + 'LanternLight', (255, 168, 78), 620, flickers=True, strength=1.4) + nights.lamp(SHINE, KEY + 'EggLight', (170, 215, 40), 380, strength=1.3),
                b''.join(theirs.person(SKINNERS + n, f'{KEY}Skinner{pick.capitalize()}', 'Gator Skinner', pick) for n, pick in enumerate(theirs.RAIDERS)), listed, len(paths))
