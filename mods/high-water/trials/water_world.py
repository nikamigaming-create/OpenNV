"""The trial world for High Water: deep level water, one wide deck and three roofs. It never ships.

python water_world.py <mod folder>
"""
import shutil
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parents[1] / 'animals')]
from kit import nif, shapes
from kit.creature import FLIES, WALKS, Creature, Part, body_parts, creature
from kit.records import CELL, OWN, P, field, flat_ground, group, placed, plugin, record
from kit.walkable import Floor, listing, meshes as walkable

import records as ours
import thin_legs


PLUGIN, KEY, FOLDER = 'HWTrial.esp', 'HWTrial', 'HighWaterTrial'
REACH = 3                     # cells from the middle to each side
SEABED = -1600
WATER, SOIL, CLIMATE = 0x030009, 0x103ff7, 0x8809b

DECK = Floor(-9216, -3072, -3072, 3072, 128)
ROOFS = {'RoofWest': Floor(1024, -768, 2560, 768, 640), 'RoofEast': Floor(4096, -768, 5632, 768, 896), 'RoofNorth': Floor(2560, 2560, 4096, 4096, 512)}
BUILDINGS = {'Deck': DECK, **ROOFS}

WORLD, PERSISTENT = OWN | 0x800, OWN | 0x801
STATICS, BOAT, BOAT_PLACE = OWN | 0x810, OWN | 0x820, OWN | 0x821
FLAMINGO, FLAMINGO_PARTS, FLYER = OWN | 0x830, OWN | 0x831, OWN | 0x832
CELLS, MESHES, GROUNDS, PLACES = (OWN | n for n in (0x1000, 0x1100, 0x1200, 0x1300))
WIDE = 2 * REACH
OURS = {'gator': (OWN | 0x840, ours.gator), 'pelican': (OWN | 0x850, ours.pelican), 'flamingo': (OWN | 0x860, ours.flamingo)}      # animal, its parts, its acts from +8

CHANGED = {name: OWN | 0x8a0 + n for n, name in enumerate(filter(None, thin_legs.CHANGES))}
GECKO, GECKO_PARTS = OWN | 0x8af, 0x10cd74
CAZADOR_PARTS = 0x125bb7      # the game's own low flyer flies in for the pelican while its crossings are tried
ANIMALS = [(FLAMINGO, Creature(KEY + 'Flamingo', 'Trial flamingo', thin_legs.FOLDER, ('body.nif',), FLAMINGO_PARTS, turning=120)),
           (FLYER, Creature(KEY + 'Flyer', 'Trial flyer', 'creatures\\NVCazadores', ('NVCazadores.nif',), CAZADOR_PARTS, WALKS | FLIES)),
           *((form, Creature(KEY + 'Flamingo' + name, 'Trial ' + name, thin_legs.FOLDER + name, ('body.nif',), FLAMINGO_PARTS, turning=120)) for name, form in CHANGED.items()),
           (GECKO, Creature(KEY + 'Gecko', 'Trial gecko', 'creatures\\NVGecko', ('NVGecko.nif',), GECKO_PARTS, turning=120))]       # a body of the game under a record of ours


# Which way of writing it does the game draw water for? One in each column of cells: flags, height of the water, its kind.
WORLDS_OWN = field('XCLW', b'\xff\xff\x7f\x7f')
WATERS = [(2, field('XCLW', P('<f', 0.)), b''), (2, WORLDS_OWN, b''), (2, field('XCLW', P('<f', 8.)), b''), (2, b'', b''), (0x0a, WORLDS_OWN, b''), (0x42, field('XCLW', P('<f', 8.)), field('XCWT', WATER))]


def cell_number(cell): return (cell[1] + REACH) * WIDE + cell[0] + REACH
def cell_form(cell): return CELLS + cell_number(cell)
def mesh_form(cell): return MESHES + cell_number(cell)


def building(floor):
    """A block that rises out of the seabed. Its middle is the middle of the floor on top of it."""
    half_x, half_y = (floor.east - floor.west) / 2, (floor.north - floor.south) / 2
    return shapes.box((-half_x, -half_y, SEABED - floor.height), (half_x, half_y, 0))


def boat():
    """What stands for the airboat while its driving is tried: a flat hull and a cage at the back."""
    return [shapes.box((-90, -190, -12), (90, 190, 14)), shapes.box((-80, -186, 14), (80, -130, 150)), shapes.box((-24, -60, 14), (24, -20, 44))]


def write_model(path, name, parts):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(nif.static(name, parts, shapes.solid(parts)))


def bounds(low, high): return field('OBND', P('<6h', *low, *high))


def build(out):
    models = out / 'meshes' / FOLDER
    statics, where = b'', {}
    for n, (name, floor) in enumerate(BUILDINGS.items()):
        write_model(models / f'{name}.nif', name, [building(floor)])
        x, y = (floor.west + floor.east) // 2, (floor.south + floor.north) // 2
        half_x, half_y = (floor.east - floor.west) // 2, (floor.north - floor.south) // 2
        statics += record('STAT', STATICS + n, field('EDID', KEY + name) + bounds((-half_x, -half_y, SEABED - floor.height), (half_x, half_y, 0)) + field('MODL', f'{FOLDER}\\{name}.nif'))
        where.setdefault((x // CELL, y // CELL), []).append(placed(PLACES + n, STATICS + n, (x, y, floor.height)))
    write_model(models / 'Boat.nif', 'Boat', boat())
    boats = record('ACTI', BOAT, field('EDID', KEY + 'Boat') + bounds((-90, -190, -12), (90, 190, 150)) + field('FULL', 'Trial boat') + field('MODL', f'{FOLDER}\\Boat.nif'))

    thin_legs.build(out)
    functions = out / 'nvse/user_defined_functions/HighWaterTrial'
    functions.mkdir(parents=True, exist_ok=True)
    for script in (Path(__file__).parent / 'scripts').glob('*.txt'): shutil.copy(script, functions)
    bodies = body_parts(FLAMINGO_PARTS, KEY + 'FlamingoParts', thin_legs.FOLDER + '\\skeleton.nif', [Part('Torso', 'Bip01 Pelvis')])
    animals, acts = b''.join(creature(form, animal) for form, animal in ANIMALS), b''
    for name, (form, made) in OURS.items():
        bodies += ours.body(name, form + 1, KEY)
        animals += made(form, KEY + 'Real' + name.capitalize(), form + 1)
        acts += ours.acts(name, form + 8, KEY)[0]

    paths, listed = walkable(BUILDINGS.values(), WORLD, cell_form, mesh_form)
    blocks = {}
    for y in range(-REACH, REACH):
        for x in range(-REACH, REACH):
            cell = x, y
            inside = record('LAND', GROUNDS + cell_number(cell), flat_ground(SEABED, SOIL), packed=True) + paths.get(cell, b'') + b''.join(where.get(cell, []))
            flags, height, more = WATERS[x + REACH]
            said = field('DATA', bytes((flags,))) + field('XCLC', P('<iiI', x, y, 0)) + height + more
            blocks.setdefault((y // 32, x // 32), {}).setdefault((y // 8, x // 8), []).append(record('CELL', cell_form(cell), said) + group(cell_form(cell), 6, group(cell_form(cell), 9, inside)))

    edge = REACH * CELL
    world = field('EDID', KEY) + field('FULL', 'High Water trial') + field('CNAM', CLIMATE) + field('NAM2', WATER) + field('NAM3', WATER) + field('NAM4', P('<f', 0.))
    world += field('DNAM', P('<2f', SEABED, 0)) + field('DATA', b'\0') + field('NAM0', P('<2f', -edge, -edge)) + field('NAM9', P('<2f', edge, edge))
    stays = placed(BOAT_PLACE, BOAT, (0, -6000, 0), 180, name=KEY + 'BoatPlace', persistent=True)
    outside = record('CELL', PERSISTENT, field('DATA', b'\0'), 0x400) + group(PERSISTENT, 6, group(PERSISTENT, 8, stays))
    for block, parts in sorted(blocks.items()):
        outside += group(P('<hh', *block), 4, b''.join(group(P('<hh', *part), 5, b''.join(cells)) for part, cells in sorted(parts.items())))

    data = group('ACTI', 0, boats) + group('STAT', 0, statics) + group('CREA', 0, animals) + group('BPTD', 0, bodies) + group('IDLE', 0, acts) + group('NAVI', 0, listing(listed)) + group('WRLD', 0, record('WRLD', WORLD, world) + group(WORLD, 1, outside))
    (out / PLUGIN).write_bytes(plugin(data, 0x1400, 'High Water: trial world. Not for release'))
    print(f'{PLUGIN}: {len(data) >> 10} KB, {len(paths)} walkable meshes')


if __name__ == '__main__': build(Path(sys.argv[1]))
