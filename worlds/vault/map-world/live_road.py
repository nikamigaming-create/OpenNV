"""The live road: what can happen on a drive to a land one already knows.

Every encounter is a row of ROWS: the script that plays it, frame by frame, and nothing else. A new one is a new script and a new row.
The scripts begin/Live*.txt drive, draw and end it. Raiders and robots are the game's own, named by number. The car, the barrier, the
crossing guard's sign and his plywood class are ours. The cab stands still at the origin and the road comes south, as in road.py.
"""
from pathlib import Path
import struct

import numpy as np

import build as b
import hazards
from hazards import Coachwork
from wastes.crosscountry.records import rec, ref, sub

P = struct.pack
BASE, FIRST = b.OWN | 0x1D80, b.OWN | 0x1DA0
FOLDER = Path(b.FOLDER) / 'LiveRoad'

# The number of an encounter is its place in this list, from 1 on.
ROWS = ('LiveHijack', 'LiveBlock', 'LiveSchool')

RUST, SOOT, BONE, WARN = (126, 66, 40), (44, 40, 38), (214, 204, 178), (226, 172, 40)
WOOD, RED, GREEN, PINK = (138, 106, 70), (198, 34, 24), (70, 216, 96), (226, 120, 132)


def raider_car():
    """A Highwayman's poor cousin: rust, a ram of road signs, a hatch cut in the roof. It drives north, its nose at y = 0."""
    body = Coachwork()
    hazards.shells(body, RUST, 'worn')
    hazards.cabin(body, True, RUST, 'worn')
    hazards.nose(body, True, RUST, 'worn')
    hazards.bonnet(body, False, SOOT, 'worn')
    for centre in hazards.AXLES:
        hazards.axle(body, centre, hazards.RADIUS, old=True)
    for x in (-60, -36, -12, 12, 36, 60):
        body.rod(((x, 6, 30), (x * 1.04, -26, 34), (x * 1.06, -44, 26)), (2.6, 2.2, .6), SOOT, 'worn', 6)
    body.rod(((-70, -8, 34), (70, -8, 34)), 4, SOOT, 'worn', 8)
    for side in (-1, 1):
        body.box((side * 76 - 2, 120, 34), (side * 76 + 2, 250, 66), WARN, 'worn')
        for y in range(130, 250, 20):
            body.rod(((side * 78, y, 50), (side * 96, y - 4, 54)), (1.8, .4), SOOT, 'worn', 5)
        body.lathe((side * 40, -2, 58), (0, -1, 0), [(0, 9), (3, 9.6), (4, 7)], (255, 214, 150), 'beam', 14)
    body.rod(((-26, 236, 98), (-26, 236, 150)), 1.4, SOOT, 'worn', 6)
    body.box((-25, 235, 122), (18, 237, 150), (150, 24, 20), 'worn')
    pieces = body.meshes()
    for mesh in pieces:                     # hazards builds its cars to come towards one
        mesh.v = mesh.v * (-1, -1, 1)
        mesh.n = mesh.n * (-1, -1, 1)
    return pieces


def wrecks():
    """What closes the other lane and the verge: a bus roof, tyres, a bath tub, and a fire in a drum."""
    body = Coachwork()
    luck = np.random.default_rng(31)
    body.box((-330, -30, -14), (-120, 60, 84), RUST, 'worn')
    body.box((-322, -32, 40), (-130, -29, 70), SOOT, 'matte')
    for x, y, z in ((-90, 0, 0), (-90, 4, 18), (-88, -2, 36), (-62, 30, 0), (-60, 28, 18), (-104, 38, 0)):
        body.lathe((x, y, z), (0, 0, 1), [(0, 14), (2, 25), (16, 25), (18, 14)], SOOT, 'matte', 14, caps=False)
    for _ in range(26):
        x = luck.uniform(-340, -80)
        way = luck.normal(size=3) * (26, 14, 8)
        at = np.array((x, luck.uniform(-50, 20), luck.uniform(20, 96)))
        body.rod((at - way, at + way), luck.uniform(1.5, 4), WOOD, 'worn', 5)
    body.lathe((-60, -34, 0), (0, 0, 1), [(0, 17), (30, 18), (52, 17)], RUST, 'worn', 14)
    body.lathe((-60, -34, 50), (0, 0, 1), [(0, 15), (9, 9), (24, 1)], (255, 130, 30), 'coal', 9)
    return body.meshes()


def barrier():
    """A gate pole on a counterweight, painted by somebody with a sense of order. It turns about its post at the origin, to the left."""
    body = Coachwork()
    body.rod(((0, 0, -60), (0, 0, 8)), 6, SOOT, 'worn', 8)
    for k in range(9):
        body.rod(((-k * 28., 0, 0), (-(k + 1) * 28., 0, 0)), 5 - k * .2, (RED, BONE)[k % 2], 'worn', 10)
    body.box((8, -12, -14), (44, 12, 12), SOOT, 'worn')
    body.lathe((-140, -6, 0), (0, -1, 0), [(0, 15), (1.5, 15)], WARN, 'worn', 8)
    return body.meshes()


def bucket():
    """The toll: a lunch pail wired to a pole, held up to the window. A cap is nailed to it, so that nobody has to read."""
    body = Coachwork()
    body.rod(((-70, 30, -76), (-6, 2, -8)), 2., WOOD, 'worn', 6)
    body.lathe((0, 0, -12), (0, 0, 1), [(0, 8), (15, 10.5), (16, 9.5), (3, 7.5)], (190, 44, 30), 'worn', 16)
    body.rod([(10 * np.cos(a), 0, 4 + 12 * np.sin(a)) for a in np.linspace(0, np.pi, 11)], .6, SOOT, 'metal', 5)
    body.lathe((8, -3, -3), (.8, -.6, 0), [(0, 4.2), (1.2, 4.6), (1.6, 3.6)], (218, 190, 120), 'metal', 14)
    return body.meshes()


def splinters():
    """The pole and the plywood after a truck."""
    body = Coachwork()
    luck = np.random.default_rng(77)
    for k in range(34):
        at, way = luck.normal(size=3) * (70, 26, 26) + (0, 0, 50), luck.normal(size=3) * 17
        body.rod((at - way, at + way), luck.uniform(1, 4.5), (RED, BONE, WOOD, WOOD)[k % 4], 'worn', 5)
    return body.meshes()


def crossing():
    """White stripes over both lanes, and two cones that have stood here since the war."""
    body = Coachwork()
    for x in range(-300, 1, 50):
        body.box((x - 16, -60, -11.5), (x + 16, 60, .8), BONE, 'worn')
    for x in (52, -348):
        body.box((x - 13, -84, 0), (x + 13, -58, 3), (212, 92, 30), 'worn')
        body.lathe((x, -71, 2), (0, 0, 1), [(0, 11), (15, 7.5), (15.1, 7.7), (24, 5.4), (24.1, 5.2), (40, 1.6)], (222, 96, 30), 'worn', 14)
    return body.meshes()


def child(body, x, tall, coat, hair, turn):
    """One of the plywood class: a flat cut-out with a painted front, a stand of lath, and a satchel."""
    wide = tall * .15
    body.box((x - wide, -1, tall * .36), (x + wide, 1, tall * .76), coat, 'worn')
    for side in (-1, 1):
        body.box((x + side * wide * .5 - 3, -1, 2), (x + side * wide * .5 + 3, 1, tall * .36), (70, 84, 120), 'worn')
        body.rod(((x + side * wide, 0, tall * .70), (x + side * (wide + 11), 0, tall * (.5 + .1 * turn * side))), 2.6, coat, 'worn', 6)
    body.lathe((x, 1, tall * .88), (0, -1, 0), [(0, tall * .115), (2, tall * .115)], (232, 190, 150), 'worn', 16)
    body.lathe((x, 1.4, tall * .93), (0, -1, 0), [(0, tall * .105), (1.8, tall * .105)], hair, 'worn', 12)
    for side in (-1, 1):
        body.lathe((x + side * tall * .04, -1.2, tall * .87), (0, -1, 0), [(0, 1.5), (.4, 1.4)], (24, 24, 28), 'matte', 8)
    body.rod(((x - tall * .04, -1.6, tall * .825), (x, -1.6, tall * .81), (x + tall * .04, -1.6, tall * .825)), .6, RED, 'matte', 5)
    body.rod(((x, 2, tall * .5), (x, 34, 1)), 1.6, WOOD, 'worn', 5)


def school():
    """Room 2B of 2077, on its way over the road ever since."""
    body = Coachwork()
    for k, (tall, coat, hair) in enumerate(((78, (190, 50, 44), (70, 44, 26)), (84, WARN, (30, 26, 24)), (72, (76, 130, 160), (206, 164, 80)),
                                            (88, PINK, (120, 56, 30)), (80, (96, 134, 74), (52, 36, 26)))):
        child(body, -218 + 43 * k, tall, coat, hair, (-1) ** k)
    return body.meshes()


def signal(colour, lit):
    """The paddle of the crossing guard with one lamp lit. The two of them are swapped when the light changes."""
    def make():
        body = Coachwork()
        body.rod(((0, 0, -30), (0, 0, 24)), 1.8, WOOD, 'worn', 8)
        body.lathe((0, 1.5, 38), (0, -1, 0), [(0, 21), (3, 21)], colour, 'worn', 8)
        body.lathe((0, 1.8, 38), (0, -1, 0), [(0, 18.8), (3.5, 18.8)], BONE, 'worn', 8)
        body.lathe((0, 2, 38), (0, -1, 0), [(0, 17.4), (4, 17.4)], colour, 'worn', 8)
        for side in (-1, 1):
            body.box((side * 6 - 4, -3.4, 30), (side * 6 + 4, -2.2, 46), BONE, 'worn')       # a hand, or a way through
        body.lathe((0, 0, 66), (0, -1, 0), [(0, 8), (4, 8), (7, 4)], lit, 'tail' if lit is RED else 'coal', 14)
        return body.meshes()
    return make


def floor():
    return [b.box((0, 0, 0), (.02, .02, .02), (.02, .02, .02))]


# Name, model, mouse-over name, solid block. The order is the order of their numbers, and the scripts count on it.
FLOOR = ((-1600, -1800, -8), (1600, 3200, 0))
THINGS = (('Car', raider_car), ('Wrecks', wrecks), ('Pole', barrier), ('Bucket', bucket), ('Splinters', splinters), ('Crossing', crossing),
          ('Class', school), ('Stop', signal((190, 28, 22), RED)), ('Pass', signal((52, 132, 62), GREEN)), ('Floor', floor))
USED = {'Bucket': ('Toll, 150 caps', ((-14, -14, -16), (14, 14, 20)))}
# Name, reach, colour, power: the raiders' lamps, and the fire at the barrier.
LAMPS = (('Beams', 520, (255, 214, 150), 1.5), ('Fire', 700, (255, 138, 54), 1.7))
CAR, WRECKS, POLE, BUCKET, SPLINTERS, STRIPES, CLASS, STOP, PASS, GROUND, BEAMS, FIRE = range(12)


def table():
    """The rows as the scripts read them: asked for 0 it says how many there are, else it gives the script of that row."""
    lines = ['; Written by live_road.py: the encounters by their number. 0 asks how many there are.', 'int iRow', 'ref rScript', 'begin function {iRow}',
             '    if iRow == 0', f'        SetFunctionValue {len(ROWS)}', '        return', '    endif']
    for k, name in enumerate(ROWS, 1):
        lines += [f'    if iRow == {k}', f'        let rScript := CompileScript "FCVault/{name}.txt"', '    endif']
    return '\n'.join([*lines, '    SetFunctionValue rScript', 'end', ''])


def made(out, script):
    """Writes the models and LiveRows.txt. ``script`` is the number of the script that keeps an object still when it is used.
    Gives (STAT rows, ACTI rows, LIGH rows, persistent REFR rows of the road's cell)."""
    out = Path(out)
    stats, acts, lights, refs, files = [], [], [], [], {}
    for k, (name, make) in enumerate(THINGS):
        meshes = list(make())
        block = USED[name][1] if name in USED else FLOOR if name == 'Floor' else None
        if block:
            box = b.box(*block, (0, 0, 0))
            raw = b.nif.static('FCLive' + name, meshes, (box.v, box.t))
        else:
            raw = b.nif.static('FCLive' + name, meshes)
        path = FOLDER / (name + '.nif')
        files[Path('meshes') / path] = raw
        points = np.vstack([m.v for m in meshes] + ([np.array(block)] if block else []))
        data = sub('EDID', 'FCLive' + name) + sub('OBND', P('<6h', *np.floor(points.min(0)).astype(int), *np.ceil(points.max(0)).astype(int)))
        if name in USED:
            data += sub('FULL', USED[name][0]) + sub('MODL', str(path).replace('/', '\\')) + sub('SCRI', P('<I', script))
            acts.append(rec('ACTI', BASE + k, data))
        else:
            stats.append(rec('STAT', BASE + k, data + sub('MODL', str(path).replace('/', '\\'))))
        refs.append((k, name))
    for k, (name, reach, rgb, power) in enumerate(LAMPS, len(THINGS)):
        data = sub('EDID', 'FCLive' + name) + sub('OBND', P('<6h', -4, -4, -4, 4, 4, 4)) + sub('DATA', P('<iI4BIffIf', -1, reach, *rgb, 0, 0, 1., 90., 0, 0.))
        lights.append(rec('LIGH', BASE + k, data + sub('FNAM', P('<f', power))))
        refs.append((k, name))
    for path, raw in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    scripts = out / 'nvse/user_defined_functions/FCVault'
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / 'LiveRows.txt').write_text(table(), newline='\r\n')
    places = b''.join(ref(FIRST + k, BASE + k, (0, -9000 - 400 * k, -900), 0, name='FCLive' + name + 'Ref', persist=True, flags=0x800) for k, name in refs)
    return b''.join(stats), b''.join(acts), b''.join(lights), places
