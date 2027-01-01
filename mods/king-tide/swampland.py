"""The swamp as a land of the game: ground, water, weather, things, and who lives there. land.py puts it into the plugin."""
from dataclasses import dataclass

import numpy as np

import doors
import squad
import station
import swamp
from company import SISTERS, SKINNERS
from kit import nights, theirs
from kit.building import FOLDER, UNIT, Skin
from kit.models import said, write
from kit.records import CELL, OWN, P, POINTS, RIM, SPACING, field, hilly_ground, placed, record, rim, soil, world
from kit.walkable import hills, meshes as walkable

KEY, REACH = 'KTGlades', 2                # cells from the middle to each side
WIDE, SEA_LEVEL = 2 * REACH, 1.

# Forms. Places are REFS + their row, so new ones go to the end of their list.
WORLD, PERSISTENT, WEATHER, CLIMATE, WATER, TONE = (OWN | n for n in range(0x1400, 0x1406))
MUD, MUD_PICTURES, MOSS, MOSS_PICTURES, LANTERN, SHINE = (OWN | n for n in range(0x1408, 0x140e))
DUFF, DUFF_PICTURES = OWN | 0x140e, OWN | 0x140f
THINGS, REFS, TILES = OWN | 0x2400, OWN | 0x1420, OWN | 0x1500
ARDITH_AT, NELL_AT = REFS + 22, REFS + 23           # where the sisters stand in places()
CELLS, MESHES, GROUNDS = (OWN | n for n in (0x1600, 0x1620, 0x1640))
SCATTERED = OWN | 0x2000
ROAD_LIGHT, PUMP_LIGHT = OWN | 0x2600, OWN | 0x2601
MOTHER, STRAY, TO_THE_NEST, INTO_THE_WATER = (OWN | n for n in range(0x2630, 0x2634))
LOW, LOGS, LANDMARKS = 400, 700, 740       # rows of SCATTERED: trees come first, then undergrowth, logs, and what stands once
LYING = OWN | 0x1900
HAZE = 2 * CELL - 100.                    # where it hides everything: two cells are what the game always keeps, so nothing is seen to come or go
HEADING = 0x34                            # the game's own mark for a place and a direction
BEYOND, FARTHER = OWN | 0x1700, OWN | 0x1d20     # trees and cells past the edge of what is walked

GLOWS = {name: Skin(f'{FOLDER}{name}.dds', f'{FOLDER}{name}_n.dds', shine=.6, gloss=40., glow=glow) for name, glow in (('foxfire', (.17, .30, .11)), ('lamplight', (1., .80, .50)))}


@dataclass
class Land:
    """What the plugin has to know about it."""
    world: bytes
    looks: dict
    lights: bytes
    listed: tuple
    paths: int


def number(cell): return (cell[1] + REACH) * WIDE + cell[0] + REACH


def looks():
    """A low sun in green fog, the hour in which everything that eats comes out."""
    colours = dict(high=(94, 98, 76), fog=(163, 145, 92), cloud=(126, 122, 92), shade=(104, 112, 94), light=(255, 204, 128), sun=(255, 206, 130), low=(150, 134, 88), horizon=(150, 134, 88), far=(92, 100, 78))
    clouds = ('sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\NVCloudlight.dds')
    return {'IMGS': nights.tone(TONE, KEY + 'Tone', (.86, 1., .72), .10, 1.08), 'WTHR': nights.weather(WEATHER, KEY + 'Haze', colours, 500., HAZE, clouds, [(150, 140, 100)] * 4, wind=8, rise=.8),
            'CLMT': nights.climate(CLIMATE, KEY + 'Climate', [(WEATHER, 100)]), 'WATR': nights.water(WATER, KEY + 'Water', (34, 34, 18), (9, 10, 5), (92, 98, 74), murk=110.),
            **{kind: b''.join(parts) for kind, *parts in zip(('LTEX', 'TXST'), soil(MUD, KEY + 'Mud', MUD_PICTURES, 'mud'), soil(MOSS, KEY + 'Moss', MOSS_PICTURES, 'moss'), soil(DUFF, KEY + 'Duff', DUFF_PICTURES, 'duff'))}}


def things(out):
    """Every thing with its bounds, in the order of their forms. Without bounds it wears a model of the game."""
    made = {**{f'Cypress{n}': tree for n, tree in enumerate(swamp.kinds())}, 'Nest': None, 'Eggs': None, 'Stand': swamp.stand(), 'Log': None, 'SunkBoat': None, 'Lots': swamp.lots(), 'Walk': swamp.boardwalk(),
            **{f'Giant{n}': swamp.growth.fallen_giant(320 + n) for n in range(len(swamp.GIANTS))},
            'LowRoad': station.low_road(), 'Pumps': station.pumps(), 'Dock': station.dock(), 'Drag': swamp.drag(), 'Booth': None}
    return {name: build and write(out, KEY, name, build, skins=GLOWS) for name, build in made.items()}


def on(x, y, over=0.): return x, y, float(swamp.ground(x, y)) + over


def of_hut(x, y, z=swamp.DECK):
    """A place on the boat stand, seen from the stand."""
    angle = np.radians(swamp.HUT_TURN)
    return swamp.HUT[0] + x * np.cos(angle) - y * np.sin(angle), swamp.HUT[1] + x * np.sin(angle) + y * np.cos(angle), z


def of_station(x, y, z):
    """A place in the station of the sisters, seen from its middle."""
    return station.MIDDLE[0] + x, station.MIDDLE[1] + y, z


def belongings():
    """What people have brought here and left: the camp of the skinners, their shop, and those who came before them."""
    camp = lambda x, y, over=0.: on(swamp.CAMP[0] + x, swamp.CAMP[1] + y, over)
    counter, across = swamp.DECK + 1.04, 2 * station.STEP
    built = [*(('deck', (x, y), 0) for x in (-across, 0, across) for y in (-across / 2, across / 2)), ('steps', (2.4, -4.35), 0), ('counter', (1.7, 1.5), 0), ('storm lantern', (.2, -2.9, swamp.DECK + .42), 0),
             ('barrel', (-4.6, 2.9), 0), ('barrel', (-4.7, 2.1), 70), ('barrel', (-4.5, -.4), 140)]
    shop = [('nuka machine', (3.7, 1.2), 180), ('till', (.3, 1.5, counter), 180), ('radio', (1.3, 1.5, counter), 170), ('beer', (.7, 1.4, counter), 0), ('beer', (.82, 1.5, counter), 40), ('whiskey', (.05, 1.4, counter), 80),
            ('mattress', (-2.9, 2.2), 90), ('locker', (-1.0, 1.7), 0), ('rounds', (-1.1, .7), 90), ('first aid', (.45, 2.3, swamp.DECK + 1.1), 180), ('chair', (-2.6, -2.6), 160), ('soda crate', (.2, -2.9), 100),
            ('toolbox', (-3.9, -1.5), 20), ('rifle', (-2.0, -3.2), 60), ('cigarettes', (1.55, 1.3, counter), 30), ('nuka-cola', (.6, -2.6), 0)]
    fire = [('campfire', (0, 0), 0), ('bedroll', (-2.5, .8), 80), ('bedroll', (.4, 2.7), 170), ('bedroll', (2.6, -.6), 262), ('soda crate', (-1.1, -1.9), 25), ('wooden crate', (2.4, 2.3), 310), ('duffle bag', (-2.7, -1.0), 60),
            ('shells', (2.3, 2.0, .50), 20), ('whiskey', (-1.0, -1.7, .52), 0), ('squirrel', (-1.2, -2.0, .52), 45), ('machete', (.95, -1.5), 100), ('grill', (3.1, -2.6), 200), ('beer', (-.5, 1.6), 0), ('beer', (-.3, 1.75), 0)]
    at_the_nest = lambda x, y, over=0.: on(swamp.NEST[0] + x, swamp.NEST[1] + y, over)
    nest = [*(('branches', at_the_nest(2.3 * np.sin(a), 2.3 * np.cos(a)), np.degrees(a), .7) for a in np.arange(6) * np.pi / 3 + .3), ('ribcage', at_the_nest(3.3, -2.0), 35), ('ribcage', at_the_nest(-3.6, -.9), 160)]
    lost = [('duffle bag', on(-3.6, 9.4), 200), ('shotgun', on(-2.9, 9.0), 70), ('stimpak', on(-3.2, 8.8), 10), ('suitcase', on(6.4, 6.2), 40), ('radaway', on(-8.2, 8.3), 0), ('barrel', on(9.6, -2.2), 0)]
    here = lambda at: of_hut(*at)
    return [(name, here(at), way - swamp.HUT_TURN) for name, at, way in built + shop] + [(name, camp(*at), way) for name, at, way in fire] + nest + lost + [(name, of_station(*at), *more) for name, at, *more in station.belongings()]


def packages():
    """The mother lies beside her nest. Nest.txt sends her into the channel for a while, and lets her come back."""
    names = [name for name, *_ in places(dict.fromkeys(('Nest', 'Eggs', 'Stand', 'Log', 'SunkBoat')), 0)]
    return b''.join(squad.package(form, KEY + name, squad.TRAVEL, 90, squad.SWIM, REFS + names.index(name)) for form, name in ((TO_THE_NEST, 'MotherHome'), (INTO_THE_WATER, 'MotherBath')))


def places(forms, frogs):
    """What scripts and other records can ask for: (name, base, place in metres, way it looks, kind, size)."""
    lantern = of_hut(.2, -2.9, swamp.DECK + .9)
    _, street_lights = station.street_lamps()
    return [
        ('Nest', forms['Nest'], on(*(swamp.NEST + (.4, -.9)), -.05), 50, 'REFR', 1.3), ('Eggs', forms['Eggs'], on(*(swamp.NEST + (0, .1))), 0, 'REFR', 1.5), ('EggLight', SHINE, on(*swamp.NEST, 1.3), 0, 'REFR', 1.),
        ('Stand', forms['Stand'], (*swamp.HUT, 0), -swamp.HUT_TURN, 'REFR', 1.), ('Lantern', LANTERN, lantern, 0, 'REFR', 1.),
        ('Log', forms['Log'], on(-6.5, 6.6), -25, 'REFR', .8), ('SunkBoat', forms['SunkBoat'], (*swamp.SUNK, -.2), 160, 'REFR', 1.),
        ('Mother', MOTHER, on(3.9, 9.6, .1), 200, 'ACRE', 1.3), ('Gator1', STRAY, on(14.5, 22.5, .1), 130, 'ACRE', 1.), ('Gator2', STRAY, on(13.5, 3.4, .1), 260, 'ACRE', .85), ('Gator3', STRAY, on(-15.5, -4.5, .1), 60, 'ACRE', 1.05), ('Gator4', STRAY, on(13.5, -8.5, .1), 300, 'ACRE', .9),
        ('Frogs', frogs, (0, 0, 2.), 0, 'REFR', 1.), ('CampLight', LANTERN, on(*swamp.CAMP, .6), 0, 'REFR', 1.),
        *((f'Skinner{n + 1}', SKINNERS + n, at, way, 'ACHR', 1.) for n, (at, way) in enumerate(((on(25.6, -35.6, .1), 40), (on(28.6, -31.6, .1), 220), (on(30., -35., .1), 290), (of_hut(-3.4, -2.6, swamp.DECK + .05), 200)))),
        ('Lost', theirs.DEAD, on(-2.6, 8.2, .3), 120, 'ACHR', 1.),
        ('LowRoad', HEADING, tuple(station.spot(112, over=.1)), 180, 'REFR', 1.), ('Truck', HEADING, of_station(-.6, 3.4, station.DECK), 180, 'REFR', 1.), ('Dock', HEADING, of_station(.2, -8.4, station.DOCK), 180, 'REFR', 1.),
        ('Ardith', SISTERS, of_station(-1.6, .4, station.DECK + .05), 40, 'ACHR', 1.), ('Nell', SISTERS + 1, of_station(-.2, -8.6, station.DOCK + .05), 200, 'ACHR', 1.),
        *((f'StreetLight{n + 1}', ROAD_LIGHT, tuple(at - (0, 0, .5) if at[2] > 2 else at + (0, 0, .7)), 0, 'REFR', 1.) for n, at in enumerate(street_lights)),
        ('PumpLight', PUMP_LIGHT, of_station(-1.7, .8, station.DECK + 3.7), 0, 'REFR', 1.), ('DockLight', PUMP_LIGHT, of_station(.9, -6.7, station.DOCK + 1.5), 0, 'REFR', 1.), ('HouseLight', LANTERN, of_station(3.0, .1, station.TILL + .5), 0, 'REFR', 1.),
        # For the truck of the other lands. New places go to the end, so that the numbers of the old ones stay.
        ('Wake', HEADING, tuple(station.spot(98, over=.1)), 194, 'REFR', 1.), ('TruckStand', HEADING, tuple(station.spot(108.5)), 198, 'REFR', 1.), ('RoadOut', HEADING, tuple(station.spot(114, over=.1)), 20, 'REFR', 1.),
        ('PartNest', HEADING, on(-4.6, 8.4, .1), 30, 'REFR', 1.), ('PartCamp', HEADING, on(30.6, -32.4, .1), 230, 'REFR', 1.),
        ('MotherHome', HEADING, on(3.9, 9.6, .1), 200, 'REFR', 1.), ('MotherBath', HEADING, on(5., -9.5, .1), 180, 'REFR', 1.), ('Drag', forms.get('Drag', 0), (0, 0, 0), 0, 'REFR', 1.),
        ('CarStand', HEADING, tuple(station.spot(99.5, over=.1)), 18, 'REFR', 1.)]          # where the hotel's own road comes up, behind the truck. New places go to the end


def grounds():
    """The heights of all cells together, those of the rim too, in whole steps of 8 units, with their normals, how light
    they are, and what lies on the mud. Whatever is large and uneven is put here, because the pictures of the ground repeat."""
    line = (np.arange((WIDE + 2 * RIM) * CELL // SPACING + 1) * SPACING - (REACH + RIM) * CELL) / UNIT
    x, y = np.meshgrid(line, line)
    steps = np.round(swamp.ground(x, y) * UNIT / 8).astype(int)
    south, east = np.gradient(steps * 8., SPACING)
    normals = np.dstack([-east, -south, np.ones_like(east)])
    normals = np.round(127 * normals / np.linalg.norm(normals, axis=2, keepdims=True))
    dry = steps * 8 / UNIT
    uneven = lambda *sizes: sum(swamp.lumps(x, y, wide, 30 + n) for n, wide in enumerate(sizes)) / len(sizes)
    moss = np.clip((dry - .12) / .3, 0, 1) * np.clip(.55 + 1.3 * uneven(9, 5), 0, 1)
    under = np.zeros(x.shape)
    for kind, tx, ty, _, size in swamp.trees() + swamp.trees_beyond(): under = np.maximum(under, np.exp(-((x - tx) ** 2 + (y - ty) ** 2) / (3.4 * size * (1.7 if kind == swamp.GRANDMOTHER else .5 if kind == swamp.YOUNG else 1)) ** 2))
    duff = np.clip(1.5 * under + .55 * uneven(13, 6, 4) - .22, 0, 1) * np.clip((dry + .25) / .3, 0, 1)
    wet = np.exp(-((dry - .02) / .13) ** 2)
    light = .80 + .30 * uneven(24, 10) + .16 * uneven(5, 4) - .26 * wet - .22 * np.clip(-dry / .8, 0, 1)
    warm = .07 * uneven(17, 8)
    return x, y, steps, normals, light[..., None] * np.dstack([1 + warm, np.ones_like(x), 1 - warm]), ((MOSS, moss), (DUFF, duff))


def blocked(x, y, stands):
    """The squares in which something stands. A path does not go through them."""
    middle_x, middle_y = (x[:-1, :-1] + x[1:, 1:]) / 2, (y[:-1, :-1] + y[1:, 1:]) / 2
    closed = np.zeros(middle_x.shape, bool)
    for px, py, wide in stands: closed |= np.hypot(middle_x - px, middle_y - py) < wide
    return closed


def build(out, still, frogs):
    """Writes the models, adds the things to ``still``, and gives the rest."""
    forms = {}
    for n, (name, bounds) in enumerate(things(out).items()):
        forms[name] = THINGS + n
        still['STAT'] += said(KEY, name, 'STAT', forms[name], bounds) if bounds else theirs.worn(KEY, name, forms[name])

    # Everything lies in the cell it stands in. The game drops the cells that are more than two away, but the haze has closed long before that.
    rows = {}
    def lay(row, base, at, way=0., size=1.):
        cell = tuple(int(float(v) * UNIT // CELL) for v in at[:2])
        rows[cell] = rows.get(cell, b'') + placed(SCATTERED + row, base, tuple(float(v) * UNIT for v in at), way, size=size)
    trees = swamp.trees()
    for n, (kind, tx, ty, way, size) in enumerate(trees): lay(n, forms[f'Cypress{kind}'], (tx, ty, swamp.settled(kind, tx, ty, size)), way, size)
    for n, (kind, tx, ty, way, size) in enumerate(swamp.trees_beyond()): lay(BEYOND - SCATTERED + n, forms[f'Cypress{kind}'], (tx, ty, swamp.settled(kind, tx, ty, size)), way, size)
    wide = 2 * swamp.HALF / swamp.TILES
    for n, ((column, row), low) in enumerate(sorted(swamp.undergrowth().items())):
        middle = (column + .5) * wide - swamp.HALF, (row + .5) * wide - swamp.HALF
        part = swamp.Build(1)
        part.add(low, (-middle[0], -middle[1], 0))
        still['STAT'] += said(KEY, f'Low{n}', 'STAT', TILES + n, write(out, KEY, f'Low{n}', part, solid=False, skins=GLOWS))
        lay(LOW + n, TILES + n, (*middle, 0))
    for n, (tx, ty, way, size) in enumerate(swamp.fallen()): lay(LOGS + n, forms['Log'], on(tx, ty, -.05), way, .8 * size)

    lying = theirs.laid(belongings(), LYING, UNIT, REACH)                  # records by the cell they lie in

    x, y, steps, normals, light, covers = grounds()
    for n, (tx, ty, way) in enumerate(swamp.GIANTS): lay(LANDMARKS + n, forms[f'Giant{n}'], (tx, ty, max(float(swamp.ground(tx, ty)), -.35)), -way)
    lay(LANDMARKS + 10, forms['Walk'], (*swamp.WALK[:2], 0), -swamp.WALK[2]), lay(LANDMARKS + 11, forms['Lots'], (*swamp.LOTS[:2], 0), -swamp.LOTS[2])
    lay(LANDMARKS + 12, forms['LowRoad'], (0, 0, 0)), lay(LANDMARKS + 13, forms['Pumps'], of_station(0, 0, 0)), lay(LANDMARKS + 14, forms['Dock'], of_station(0, 0, 0))
    lay(LANDMARKS + 15, forms['Booth'], of_hut(.45, 1.3), -swamp.HUT_TURN), lay(LANDMARKS + 16, forms['Booth'], of_station(*station.HOUSE), 90)
    for n, (name, at, way) in enumerate(station.street_lamps()[0]): lay(LANDMARKS + 17 + n, theirs.THINGS[name][0], at, way)      # the first stands past the edge of what is walked
    stands = [(tx, ty, 1.05 * size * swamp.FOOT[kind]) for kind, tx, ty, _, size in trees] + [(*swamp.NEST, 2.6), (*swamp.CAMP, 1.)]
    inner = slice(RIM * (POINTS - 1), (RIM + WIDE) * (POINTS - 1) + 1), slice(RIM * (POINTS - 1), (RIM + WIDE) * (POINTS - 1) + 1)
    heights, closed = station.lead(x[inner], y[inner], steps[inner] * 8 / UNIT, blocked(x[inner], y[inner], stands))
    paths, listed = walkable(hills(heights * UNIT, (-REACH * CELL,) * 2, closed), WORLD, lambda c: CELLS + number(c), lambda c: MESHES + number(c))
    def ground(cell):
        """The LAND of a cell, of the rim too."""
        column, row = ((v + REACH + RIM) * (POINTS - 1) for v in cell)
        part = slice(row, row + POINTS), slice(column, column + POINTS)
        return hilly_ground(steps[part], normals[part], light[part], MUD, [(cover, shown[part]) for cover, shown in covers])
    whole = [(x, y) for y in range(-REACH, REACH) for x in range(-REACH, REACH)]
    cells = {cell: (CELLS + number(cell), record('LAND', GROUNDS + number(cell), ground(cell), packed=True) + paths.get(cell, b'')) for cell in whole}
    cells.update(rim(REACH, FARTHER, ground))
    for cell, here in rows.items(): lying[cell] = lying.get(cell, b'') + here
    cells = {cell: (form, inside + lying.pop(cell, b'')) for cell, (form, inside) in cells.items()}
    if lying: raise ValueError(f'Things lie outside of every cell: {sorted(lying)}')
    stays = b''.join(placed(REFS + n, base, tuple(np.array(at) * UNIT), way, kind=kind, name=f'{KEY}{name}Place', persistent=True, size=size) for n, (name, base, at, way, kind, size) in enumerate(places(forms, frogs))) + doors.at_the_dock()
    return Land(world(WORLD, PERSISTENT, 'KTGlades', 'The Glades', (CLIMATE, WATER, TONE), (float(steps.min() * 8), SEA_LEVEL), REACH, cells, stays), looks(),
                nights.lamp(LANTERN, KEY + 'LanternLight', (255, 168, 78), 620, flickers=True, strength=1.4) + nights.lamp(SHINE, KEY + 'EggLight', (170, 215, 40), 380, strength=1.3)
                + nights.lamp(ROAD_LIGHT, KEY + 'RoadLight', (255, 196, 120), 720, strength=1.4) + nights.lamp(PUMP_LIGHT, KEY + 'PumpLight', (255, 206, 140), 780, strength=.2),
                listed, len(paths))
