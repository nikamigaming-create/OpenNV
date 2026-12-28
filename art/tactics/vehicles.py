"""The great wrecks of Fallout Tactics that once drove or flew. The front of each looks along -Y."""
import math

from mathutils import Vector, noise

from landmarks import around, lettering
from machines import hose, ribs
from scenery import model, wheel
from sections import lined, loft, oval, pierced, rag, ragged
from shapes import turned
from works import flange
from wrecks import burnt_army_car, put, seat

RUST, DARK = 'rust', 'rust_dark'


# ---- helicopters -----------------------------------------------------------------------------------------------------

GREEN = 'huey_green'


def blade(s, root, tip, wide, stuff=GREEN, droop=0.0):
    """A long rotor blade, thicker at its front edge."""
    root, tip = Vector(root), Vector(tip)
    way = (tip - root).normalized()
    side = way.cross(Vector((0, 0, 1))).normalized() if abs(way.z) < .95 else Vector((1, 0, 0))
    up = side.cross(way)
    rings = []
    for at in range(7):
        t = at / 6
        spot = root.lerp(tip, t) - Vector((0, 0, droop * t * t))
        rings.append([spot + side * wide * a + up * b for a, b in ((-.5, 0), (-.3, .14), (.5, .04), (.5, -.04), (-.3, -.12))])
    loft(s, rings, stuff, False, stain=(RUST, ragged(3, .16, 1)))


def fuselage(s, rise=0.0, wreck=False):
    """The cabin with its real windows and open doors, the engine on its back and the root of the tail."""
    # A place along the body, the height of its middle, half its width and half its height.
    body = [(4.2, 4, .5, .4), (4.8, 4.1, 1.7, 1.2), (6, 4.6, 2.6, 2.1), (7.6, 5.4, 3.2, 3.1), (10, 6.1, 3.7, 4), (12.6, 6.3, 3.9, 4.3), (16, 6.3, 4, 4.4), (20, 6.3, 4, 4.4), (23.4, 6.4, 3.8, 4.3), (26, 7, 2.9, 3.4), (28.6, 7.5, 2.1, 2.5), (31, 7.8, 1.7, 2)]
    many = 24

    def skin(ring, point):
        # Point 0 is on the right flank and they run over the roof to the left.
        up = math.sin(math.tau * (point + .5) / many)
        across = abs(math.cos(math.tau * (point + .5) / many))
        if ring in (3, 4) and -.05 < up < .84 and not (across < .2):
            return None
        if ring == 2 and -.75 < up < -.2 and .3 < across < .8:
            return None
        if ring in (5, 6) and across > .72 and -.66 < up < .62:
            return None
        return GREEN
    rings = [oval(y, (6, z + rise), w, h, many, .72) for y, z, w, h in body]
    lined(s, rings, skin, 'gun_olive', .22, True, stain=(RUST, ragged(3, .16, 3)))
    # The posts between the panes.
    for ring in (3, 4, 5):
        s.rod([Vector(p) for p in rings[ring][:13]], .16, GREEN, 6, False)
    for point in (5, 7):
        s.rod([rings[ring][point] for ring in (3, 4, 5)], .15, GREEN, 6)
    # Glass that is still there, brown with dirt.
    if not wreck:
        for ring, points in ((3, (3, 7)), (4, (3, 8))):
            for point in points:
                a, b, c, d = rings[ring][point], rings[ring][point + 1], rings[ring + 1][point + 1], rings[ring + 1][point]
                first = s.add([a, b, c, d])
                s.face((first, first + 1, first + 2, first + 3), 'gun_black')
                s.face((first + 3, first + 2, first + 1, first), 'gun_black')
    # What shows inside: a floor, seats, the dashboard and the wall behind.
    s.box((6, 15, 3 + rise), (6.4, 17, .3), 'gun_olive')
    for x in (4.2, 7.8):
        seat(s, (x, 11.4, 3.2 + rise), 1.7, 'seat_green')
    s.box((6, 8.4, 5.2 + rise), (4.6, 1.2, 1.4), 'gun_black')
    s.box((6, 20.6, 6 + rise), (6.6, .3, 6.4), GREEN)
    for x in (3.6, 6, 8.4):
        s.box((x, 19.6, 4.4 + rise), (2.1, 1.7, .3), 'cloth_red' if x == 6 else 'seat_green')
    # The engine cowl with its stack.
    cowl = [(13.6, 10.4, 1, .6), (14.4, 10.9, 1.8, 1.4), (17, 11.2, 2, 1.8), (21, 11, 1.9, 1.7), (24, 10.4, 1.5, 1.4), (26, 9.8, 1, .9)]
    loft(s, [oval(y, (6, z + rise), w, h, 14, .7) for y, z, w, h in cowl], GREEN, stain=(RUST, ragged(2.4, -.12, 5)))
    s.drum((6, 25.6, 10 + rise), [(0, .8), (2.2, .9), (2.3, .7), (1, .6)], RUST, 14, turned(-72, 'X'))
    for out in (-1, 1):
        s.drum((6 + out * 1.9, 16, 11 + rise), [(0, .7), (.3, .8), (.4, .55), (.1, .5)], 'rust_bright', 12, turned(90 * out, 'Y'))


def tail_boom(s, foot, tip, stuff=GREEN):
    """The thin tail with its wings, its fin and the small rotor."""
    foot, tip = Vector(foot), Vector(tip)
    rings = []
    for at in range(8):
        t = at / 7
        spot = foot.lerp(tip, t)
        rings.append([(spot.x + a[0], spot.y, spot.z + a[2]) for a in oval(0, (0, 0), 1.55 - t * .95, 1.8 - t * 1.05, 14)])
    loft(s, rings, stuff, stain=(RUST, ragged(2.6, .14, 9)))
    middle = foot.lerp(tip, .55)
    s.box(middle + Vector((0, 0, .1)), (8.6, 2, .22), stuff, turned(4))
    fin = [tip + Vector(p) for p in ((0, -1.6, -.4), (0, 1, -1), (0, 3.6, 5.2), (0, 1.9, 5.8))]
    loft(s, [[p + Vector((-.2, 0, 0)) for p in fin], [p + Vector((.2, 0, 0)) for p in fin]], stuff, False)
    hub = tip + Vector((.6, 2.6, 4.8))
    s.rod([hub - Vector((.7, 0, 0)), hub + Vector((.3, 0, 0))], .25, RUST, 8)
    blade(s, hub, hub + Vector((0, 2.4, 3.2)), .6, DARK)
    blade(s, hub, hub + Vector((0, -2.4, -3.2)), .6, DARK)
    s.rod([tip + Vector((0, 1, -.8)), tip + Vector((0, 3.4, -2))], .12, RUST, 5)


def mast(s, spot, turn):
    spot = Vector(spot)
    s.drum(spot, [(0, .7), (.4, .5), (2.6, .35), (2.6, .7), (3.1, .7), (3.2, .3), (3.8, .2)], RUST, 12, turn)
    s.box(spot + turn @ Vector((0, 0, 2.9)), (1.3, 4.4, .5), 'rust_bright', turn)
    s.rod([spot + turn @ Vector((-3, -.5, 3.6)), spot + turn @ Vector((3, .5, 3.6))], .12, RUST, 5)
    for x in (-3, 3):
        s.stone(spot + turn @ Vector((x, .5 * x / 3, 3.6)), (.6, .6, .5), RUST, 0, 1)
    for a in around(3):
        s.rod([spot + turn @ Vector((math.cos(a) * .8, math.sin(a) * .8, 0)), spot + turn @ Vector((math.cos(a) * .5, math.sin(a) * .5, 2.6))], .1, DARK, 5)


def skid(s, x, rise, broken=False):
    out = 1 if x > 6 else -1
    if not broken:
        s.rod([(x, 6, 1), (x, 7, .35), (x, 8.4, .2), (x, 22, .2)], .2, RUST, 7)
        for y in (10, 19):
            s.rod([(x, y, .3), (x - out * .8, y, 1.4), (x - out * 2.6, y, 2.4 + rise)], .18, RUST, 6)
    # A pod of rockets on its arm.
    s.drum((x - out * .1, 13, 4 + rise), [(0, .6), (.2, .8), (4.6, .8), (5, .5)], 'rust_bright', 10, turned(-90, 'X'))
    s.box((x - out * 1, 15.2, 4 + rise), (2, .8, .5), DARK)


@model()
def helicopter(s):
    """An army helicopter that stands as it was left, its rotor along its length: 12, 56 and 16."""
    fuselage(s)
    tail_boom(s, (6, 30.4, 7.8), (6, 47.6, 9))
    mast(s, (6, 17, 12.4), turned(0))
    blade(s, (6, 18.8, 15.3), (6, 55.6, 15.2), 1.9, 'huey_green', .8)
    blade(s, (6, 15.2, 15.3), (6, .3, 15.2), 1.9, 'huey_green', .5)
    for x in (2, 10):
        skid(s, x, 0)
    for x in (4.6, 7.4):
        s.rod([(x, 5.4, 6), (x + (x - 6) * .4, 3.4, 7.4)], .06, DARK, 4)


@model()
def helicopter_wreck(s):
    """The same kind after its fall: on its belly, its tail broken off beside it, its blades bent. 23, 35 and 16."""
    fuselage(s, -1.7, True)
    tilt = turned(7, 'Y') @ turned(-3, 'X')
    s.points = [tilt @ (p - Vector((6, 16, 3))) + Vector((13.5, 12.6, 3)) for p in s.points]
    s.points = [Vector((p.x, p.y, max(p.z, -.6))) for p in s.points]
    # The stump of the tail with torn metal round its end.
    loft(s, [[(14.2 + (y - 26) * .05 + a[0], y, 7 + (y - 26) * .18 + a[2]) for a in oval(0, (0, 0), r, r * 1.15, 12)] for y, r in ((26, 1.75), (30, 1.5), (34, 1.25))], GREEN)
    for a in around(9):
        s.sheet([[(14.6 + math.cos(a + d) * (1.25 + k * .25), 34 + k * .7, 8.4 + math.sin(a + d) * (1.4 + k * .25)) for d in (-.25, .25)] for k in range(3)], .08, RUST)
    s.box((13.2, 32, 8.4), (8, 1.9, .2), GREEN, turned(9, 'Y'))
    # The tail itself lies on the ground.
    many = len(s.points)
    tail_boom(s, (0, 0, 0), (0, 15.6, 1))
    flat = turned(62) @ turned(24, 'Y')
    s.points[many:] = [flat @ p + Vector((15.6, 25.4, 1.6)) for p in s.points[many:]]
    s.points[many:] = [Vector((p.x * .92, p.y, max(p.z * .8, .05))) for p in s.points[many:]]
    # One blade fell across the cabin to the ground, another stands up.
    lean = turned(-34, 'Y') @ turned(-14, 'X')
    mast(s, (12.4, 13.6, 10), lean)
    hub = Vector((12.4, 13.6, 10)) + lean @ Vector((0, 0, 3))
    blade(s, hub, (4.4, 5, .4), 2.1, GREEN)
    blade(s, hub, (5.4, 21, 14.6), 2, GREEN)
    s.box((17.6, 14, 9.4), (1.2, 7.4, .4), 'rust_bright', turned(-12) @ turned(10, 'X'))
    for x in (8.6, 18.6):
        s.drum((x, 9, 2.6), [(0, .6), (.2, .8), (5, .8), (5.4, .5)], 'rust_bright', 10, turned(-90, 'X'))
    s.rod([(20.4, 3, .3), (20.8, 9, .3), (21.4, 17, .4), (21.8, 19, 1.2)], .2, RUST, 6)


# ---- lorries ---------------------------------------------------------------------------------------------------------

WORN = 'iron_brown'


def cola_words(s, x, y, z, high, out, stuff='ad_white'):
    """The name of the drink on a side wall. It is seen from outside on both sides."""
    first = len(s.points)
    lettering(s, 'NUKA', (0, 0, high * .42), high, stuff, .08)
    lettering(s, 'Cola', (high * .5, 0, -high * .55), high * .95, stuff, .08)
    turn = turned(-90 if out < 0 else 90)
    s.points[first:] = [turn @ p + Vector((x + out * .06, y, z)) for p in s.points[first:]]


def lorry_wheels(s, x_in, wide, places, radius, thick, tyre=True):
    for y in places:
        for x in (x_in, wide - x_in):
            wheel(s, (x, y, radius), radius, thick, tyre, 0)


@model()
def cola_lorry(s):
    """A big lorry with a flat face and a red box that carried drinks: 12, 32 and 10."""
    for x in (4, 8):
        s.box((x, 17, 2.4), (.5, 29, .8), DARK)
    lorry_wheels(s, 1.5, 12, (4, 21, 24.6), 1.5, 1.2)
    for y in (21, 24.6):
        s.rod([(1.5, y, 1.5), (10.5, y, 1.5)], .3, DARK, 8)
    # The box, its steel gone rusty at the foot, with torn sheet on its roof.
    s.box((6, 20.4, 6.4), (11, 22.4, 6.6), 'cola_red')
    s.box((6, 20.4, 3.3), (11.3, 22.7, .9), WORN)
    for x in (.45, 11.55):
        for y in range(10, 33, 2):
            s.box((x, y + .2, 4.1), (.14, 1.6, .9), 'steel_rusty')
        for y in (9.3, 31.5):
            s.box((x, y, 6.5), (.3, .3, 6.8), WORN)
        s.box((x, 20.4, 9.6), (.3, 22.4, .3), 'cola_red')
        for y in (13, 17, 28):
            s.box((x, y, 6.5), (.12, .2, 6), 'cola_red')
    for out in (-1, 1):
        cola_words(s, 6 + out * 5.52, 22.5, 7, 3, out)
    scraped = ragged(3.4, .12, 2)
    rag(s, [[(.6 + c * .36, 9.3 + r * .37, 9.76) for c in range(31)] for r in range(61)], 'iron_pale', lambda p: -scraped(p), .04)
    for x in (3.4, 8.6):
        s.box((x, 31.75, 6.4), (5, .2, 6), 'cola_red')
        s.rod([(x + 1.8, 31.95, 3.6), (x + 1.8, 31.95, 9.2)], .1, WORN, 6)
    # The cab stands in front of it: real windows on three sides.
    left, right, front, back, low, top = .8, 11.2, .9, 7.6, 1.8, 8.6
    for x, way, start in ((left, -1, back), (right, 1, front)):
        pierced(s, (x, start, low), (0, way, 0), (0, 0, 1), back - front, top - low, .3, [(1.5, 4.8, 3.6, 6)], WORN)
        wheel_at = 4
        s.box((x + way * .1, wheel_at, 3.2), (.4, 3.8, .5), DARK)
        s.box((x + way * .2, 1.4, 6), (.7, .3, 1.7), DARK)
        for z in (1.4, 2.2):
            s.box((x + way * .1, 6.6, z), (.8, 1.6, .2), DARK)
    pierced(s, (left, front, low), (1, 0, 0), (0, 0, 1), right - left, top - low, .3, [(.7, 9.7, 3.5, 6)], WORN)
    s.box((6, back, 5.2), (10.2, .3, 6.8), WORN)
    loft(s, [[(left - .1, front - .3, top), (right + .1, front - .3, top), (right - .5, front + .5, top + .9), (left + .5, front + .5, top + .9)],
             [(left - .1, back, top), (right + .1, back, top), (right - .5, back, top + 1.1), (left + .5, back, top + 1.1)]], WORN, False)
    s.box((6, front - .2, 2.2), (10.8, .5, 1.6), 'steel_rusty')
    for z in (3.6, 4.1, 4.6):
        s.box((6, front - .2, z), (6.6, .2, .25), DARK)
    for x in (2, 10):
        s.box((x, front - .3, 2.8), (1.6, .3, .9), 'porcelain_grey')
    s.box((6, 1.9, 5), (9.4, 1.4, .9), 'gun_black')
    s.rod([(3.4, 2.6, 5.6), (3.4, 3.2, 5.2)], .1, 'black', 5)
    s.drum((3.4, 2.6, 5.7), [(0, .8), (.12, .85), (.2, .7)], 'black', 14, turned(50, 'X'))
    for x in (3.4, 8.6):
        seat(s, (x, 4.6, 3), 2.2, 'leather_dark')
    s.box((6, 4, 9.6), (2.2, 2.4, .3), DARK)
    for x in (3, 9):
        s.box((x, 1.4, 9.4), (.8, .4, .3), 'gun_yellow')


@model()
def cola_lorry_old(s):
    """An old lorry with a bonnet and three axles. Its red box is rusted to rags: 11, 28 and 11."""
    red = 'cola_red'
    for x in (3.8, 7.2):
        s.box((x, 14.4, 2.6), (.4, 26, .7), DARK)
    lorry_wheels(s, 1.3, 11, (19.6, 23.4), 1.45, 1.3)
    lorry_wheels(s, 1.6, 11, (4.4,), 1.35, .9, False)
    for y in (4.4, 19.6, 23.4):
        s.rod([(1.4, y, 1.4), (9.6, y, 1.4)], .28, DARK, 8)
    # The box is torn sheet over hoops: every hole goes through.
    def torn(place, rows, columns, seed, share):
        rag(s, [[place(r / rows / 2, c / columns / 2) for c in range(columns * 2 + 1)] for r in range(rows * 2 + 1)], red, ragged(2.6, share, seed), .12)
    for out in (-1, 1):
        torn(lambda up, along: (5.5 + out * 5, 11 + along * 16.4, 3.6 + up * 6.2), 9, 24, out + 5, .26)
        s.box((5.5 + out * 5, 19.2, 3.4), (.4, 16.8, .8), WORN)
        cola_words(s, 5.5 + out * 5.08, 20, 6.6, 2.4, out)
    torn(lambda across, along: (.5 + across * 10, 11 + along * 16.4, 9.9 + math.sin(across * math.pi) * .8), 14, 24, 2.4, .12)
    torn(lambda up, across: (.5 + across * 10, 27.4, 3.6 + up * 6.2), 8, 12, 7.7, .22)
    torn(lambda up, across: (.5 + across * 10, 11, 3.6 + up * 6.2), 8, 12, 1.7, .3)
    for y in (11, 14.4, 17.6, 20.8, 24, 27.4):
        s.rod([(.7, y, 3.4), (.7, y, 9.7), (3, y, 10.4), (5.5, y, 10.6), (8, y, 10.4), (10.3, y, 9.7), (10.3, y, 3.4)], .13, WORN, 5)
    for at in range(8):
        s.box((1.1 + at * 1.26, 19.2, 3.5), (1.15, 16.2, .2), 'wood_dark')
    # The cab and the bonnet with its open grille.
    left, right, front, back, low, top = 1.2, 9.8, 7, 10.8, 2.8, 8.4
    for x, way, start in ((left, -1, back), (right, 1, front)):
        pierced(s, (x, start, low), (0, way, 0), (0, 0, 1), back - front, top - low, .25, [(.6, 3.1, 2.9, 5)], WORN)
        s.rod([(x + way * .2, 7.2, 6.4), (x + way * 1, 6.6, 7), (x + way * 1, 6.6, 8.4)], .08, DARK, 5)
    pierced(s, (left, front, low), (1, 0, 0), (0, 0, 1), right - left, top - low, .25, [(.6, 4, 3, 5), (4.6, 8, 3, 5)], WORN)
    s.box((5.5, back, 5.6), (8.4, .25, 5.6), WORN)
    s.box((5.5, 8.8, 8.55), (9, 4.4, .3), RUST)
    seat(s, (5.5, 9.4, 3.4), 6, 'leather_dark')
    loft(s, [oval(y, (5.5, 4.4), w, h, 16, .5) for y, w, h in ((2.5, 1.9, 1.4), (3, 2.1, 1.6), (7, 2.5, 2))], lambda ring, point: None if ring == 1 and point in (3, 4) else WORN)
    s.box((5.5, 5, 4.4), (2.4, 3.4, 2.2), DARK)
    for at in range(7):
        s.box((4.1 + at * .47, 2.4, 4.4), (.16, .2, 2.6), 'steel_rusty')
    for out in (-1, 1):
        s.sheet([[(5.5 + out * (2.3 + w * 2.4), 4.4 + math.cos(a) * 2.2, 1.4 + math.sin(a) * 2.1) for w in (0, 1)] for a in (math.pi * i / 9 for i in range(10))], .12, WORN)
        s.drum((5.5 + out * 2.9, 2.9, 4.2), [(0, .5), (.4, .7), (.8, .75), (.85, .55), (.5, .4)], WORN, 12, turned(90, 'X'))
        s.box((5.5 + out * 4.3, 8.8, 2.3), (1.2, 4, .25), WORN)
    s.box((5.5, .8, 2.7), (9.4, .5, 1.1), 'steel_rusty')
    s.box((5.5, 1.8, 2.4), (4.4, 1.6, .8), DARK)
    s.drum((3.8, 1.3, 2.9), [(0, .5), (3.4, .5)], RUST, 10, turned(90, 'Y'))


@model()
def logging_cab(s):
    """The tractor of a lorry that hauled logs, its cab at the front and its frame bare behind: 11, 23 and 12."""
    skin = RUST
    for x in (3.9, 7.1):
        s.box((x, 13, 2.8), (.5, 19.6, 1), RUST)
    for y in (10, 13, 16.4, 20, 22.4):
        s.box((5.5, y, 2.8), (3, .5, .7), DARK)
    lorry_wheels(s, 1.6, 11, (19.4,), 1.75, 2, True)
    lorry_wheels(s, 1.5, 11, (3.4,), 1.5, 1.1, False)
    for x in (1.2, 9.8):
        s.drum((x, 12.6 - 1, 2), [(0, 1), (.15, 1.2), (2.6, 1.2), (2.75, 1)], 'tin', 16, turned(-90, 'X'))
    s.rod([(1.6, 19.4, 1.75), (9.4, 19.4, 1.75)], .4, DARK, 8)
    s.drum((5.5, 18.4, 3.4), [(0, 1.7), (.3, 1.8), (.45, 1.5)], 'steel_dark', 18)
    s.box((5.5, 12.4, 3.8), (4.6, 4, 1), 'rust_bright')
    s.stone((5.5, 15.6, 3.6), (2.6, 2.4, 1.6), 'tin', .3, 2)
    for at in range(4):
        hose(s, [(4.4 + at * .7, 8.4, 5 + at * .4), (4.2 + at * .8, 10, 4.6), (4.8 + at * .4, 12.6, 4.5), (5 + at * .3, 15, 4.2)], .13, 'rubber' if at % 2 else DARK)
    s.box((8.6, 22, 1.4), (1.6, .3, 1.8), 'paint_white', turned(8, 'X'))
    # The high cab: no glass left, its frame bent at the front.
    left, right, front, back, low, top = .9, 10.1, .8, 8, 2.4, 10.6
    for x, way, start in ((left, -1, back), (right, 1, front)):
        front_at = (lambda a, b: (back - front - b, back - front - a)) if way < 0 else (lambda a, b: (a, b))
        a, b = front_at(.6, 4)
        c, d = front_at(5, 6.6)
        pierced(s, (x, start, low), (0, way, 0), (0, 0, 1), back - front, top - low, .3, [(a, b, 4, 7), (c, d, 4.6, 6.6)], skin)
        s.box((x + way * .2, 3.4, 3.3), (.6, 3.8, .4), DARK)
        for z in (1.2, 2.2):
            s.box((x + way * .1, 6.8, z), (.9, 1.7, .25), 'tin')
        s.rod([(x + way * .3, 8.4, 3), (x + way * .3, 8.6, 11.4)], .35, 'tin', 10)
    pierced(s, (left, front, low), (1, 0, 0), (0, 0, 1), right - left, top - low, .3, [(.6, 8.6, 4, 7)], skin)
    s.box((5.5, back, 6.5), (9, .3, 8.2), 'steel_rusty')
    for at in range(6):
        s.box((2.4 + at * 1.24, back + .25, 6.6), (.3, .3, 7.4), DARK)
    hose(s, [(3, 8.5, 9.4), (3.4, 9, 7), (5.6, 9.1, 6), (6.4, 9, 4)], .3, 'tin', 4)
    s.box((5.5, 4.3, top + .2), (9.6, 7.8, .4), 'rust_bright')
    left_over = ragged(2.4, .16, 3)
    rag(s, [[(.8 + c * .34, .5 + r * .34, top + .43) for c in range(28)] for r in range(23)], 'car_blue', lambda p: -left_over(p), .04)
    s.box((5.5, 2.2, 5.4), (8.6, 1.3, 1), 'gun_black')
    for x in (3.4, 7.6):
        seat(s, (x, 4.8, 3), 2, 'leather_dark')
    # The bull bars before its nose.
    for x in (1, 4, 7, 10):
        s.rod([(x, .3, 1), (x, .1, 4.4), (x, .6, 5)], .14, 'steel_rusty', 6)
    for z in (1.2, 2.8, 4.4):
        s.rod([(1, .15, z), (10, .15, z)], .13, 'steel_rusty', 6)
    for x in (2.2, 8.8):
        s.box((x, .7, 3.2), (1.7, .3, 1), 'porcelain_grey')


@model()
def logging_trailer(s):
    """A long bare trailer with curved stakes that held the logs: 11, 42 and 12. Its wheels are at the front (-Y)."""
    for x in (4.2, 6.8):
        s.box((x, 21, 3.7), (.45, 38, 1), RUST)
        s.box((x, 21, 4.2), (.8, 38, .15), 'rust_bright')
    for at in range(13):
        s.box((5.5, 3 + at * 3, 3.7), (2.4, .4, .7), DARK)
    lorry_wheels(s, 1.7, 11, (7.6, 13), 1.9, 2.1)
    for y in (7.6, 13):
        s.rod([(1.7, y, 1.9), (9.3, y, 1.9)], .4, DARK, 8)
        for x in (3.4, 7.6):
            s.box((x, y, 2.6), (.6, 4.2, .5), RUST)
    for x in (2, 9):
        s.box((x, 10.4, 4.1), (2.6, 9.4, .2), 'rust_bright', turned(3 if x < 5 else -3, 'Y'))
    # The spare lies under the frame.
    wheel(s, (5.5, 18.6, 1.3), 1.7, 1, True, 90)
    for y in (4, 17, 27.4, 39.6):
        s.box((5.5, y, 4.7), (10.4, .9, .7), RUST)
        for out in (-1, 1):
            foot = Vector((5.5 + out * 5, y, 4.6))
            broken = (y, out) in ((17, -1), (27.4, 1))
            path = [foot, foot + Vector((out * .35, 0, 1.8)), foot + Vector((out * .4, 0, 3.4)), foot + Vector((out * .1, 0, 5.2)), foot + Vector((-out * .5, 0, 7))][:3 if broken else 5]
            loft(s, [[p + Vector((a, b, 0)) for a, b in ((-.28, -.4), (.28, -.4), (.28, .4), (-.28, .4))] for p in path], DARK, False)
    for y in (1.4, 41):
        s.box((5.5, y, 3.8), (9.6, .4, .5), RUST, turned(s.chance.uniform(-2, 2)))
    for x in (3.4, 7.6):
        s.rod([(x, 30.4, 3.6), (x, 30.4, .5)], .25, RUST, 8)
        s.box((x, 30.4, .2), (1.2, 1.2, .3), DARK)
    s.rod([(3.4, 30.4, 2.6), (7.6, 30.4, 2.6)], .14, RUST, 6)
    for start, end in (((4.2, 20, 3.4), (6.8, 26, 3.4)), ((6.8, 32, 3.4), (4.2, 38, 3.4))):
        s.rod([start, end], .16, DARK, 5)


@model()
def cola_tank(s):
    """A red tank of drink lying in a riveted cradle between pipes: 14, 28 and 8."""
    red = 'cola_red'
    s.box((7, 14, .5), (9, 25, 1), DARK)
    loft(s, [oval(y, (7, 4.8), r, r, 26) for y, r in ((3.6, 1.2), (3.9, 2.4), (4.8, 2.8))] + [oval(y, (7, 4.8), 2.9, 2.9, 26) for y in (5.6, 10, 14, 18, 22.4)] + [oval(y, (7, 4.8), r, r, 26) for y, r in ((23.2, 2.8), (24.1, 2.4), (24.4, 1.2))],
         lambda ring, point: 'steel_rusty' if ring in (2, 7) else red if 2 < ring < 7 else WORN)
    for y in (5.4, 22.6):
        s.drum((7, y - .3, 4.8), [(0, 2.9), (0, 3.15), (.6, 3.15), (.6, 2.9)], WORN, 26, turned(-90, 'X'))
        for a in around(16):
            s.stone((7 + math.cos(a) * 3.15, y, 4.8 + math.sin(a) * 3.15), (.25, .25, .25), 'steel_rusty', 0, 1)
    first = len(s.points)
    lettering(s, 'NUKA', (0, 0, .7), 2.4, 'ad_white', .12)
    lettering(s, 'Cola', (.6, 0, -1.2), 2.2, 'ad_white', .12)
    letters = s.points[first:]
    for out in (-1, 1):
        # The words lie round the curve of the tank.
        if out > 0:
            faces = [f for f in s.faces if min(f[0]) >= first]
            second = s.add(letters)
            for corners, stuff, uv, smooth in faces:
                s.face([c - first + second for c in corners], stuff, uv, smooth)
        base = first if out < 0 else second
        s.points[base:base + len(letters)] = [Vector((7 + out * math.cos(.62 + p.z * .33) * (2.95 - p.y * .5), 14 - out * -p.x * 1.15, 4.8 + math.sin(.62 + p.z * .33) * (2.95 - p.y * .5))) for p in letters]
    # The cradle: sloped plates with riveted straps along both sides.
    for out in (-1, 1):
        s.box((7 + out * 4.8, 14, 1.7), (3.6, 24, .4), RUST, turned(33 * out, 'Y'))
        s.box((7 + out * 3.4, 14, 2.9), (.6, 24.4, 1.1), DARK)
        for at in range(8):
            y = 3.6 + at * 2.97
            s.box((7 + out * 5, y, 1.95), (4, .8, .4), 'steel_rusty', turned(33 * out, 'Y'))
            s.box((7 + out * 6.5, y, .5), (.9, 1, 1), 'steel_rusty')
            for t in (-1.2, 0, 1.2):
                s.stone((7 + out * (5 + t), y, 2.2 - t * .65), (.3, .3, .3), 'steel_rusty', 0, 1)
        # The pipes run over it from post to post.
        for x, z in ((3.3, 6.4), (4.2, 4)):
            s.rod([(7 + out * x, 2.4, z), (7 + out * x, 25.6, z)], .35, WORN, 10)
        for y in (2.2, 9.6, 18.4, 25.8):
            s.rod([(7 + out * 3.6, y, 1), (7 + out * 3.6, y, 7)], .45, WORN, 10)
            flange(s, (7 + out * 3.6, y, 6.6), .85, 'steel_rusty')
            s.drum((7 + out * 3.6, y, 6.9), [(0, .6), (.7, .6), (.8, .8), (1.1, .5)], WORN, 12)
        for y, way in ((1.2, -1), (26.8, 1)):
            hose(s, [(7 + out * 5.4, y, .3), (7 + out * 5.4, y, 3), (7 + out * 5, y, 4.8), (7 + out * 3.7, y - way * .8, 5.4)], .45, WORN, 3)
    for y, way in ((2.6, -1), (25.4, 1)):
        s.box((7, y, 2.6), (6.6, .6, 3.4), WORN)
        ribs(s, (4.4, y + way * .4, 2.6), (9.6, y + way * .4, 2.6), 9, (.25, .4, 3), 'steel_rusty')


@model()
def crashed_army_car(s):
    """The army car before it burnt: bare metal, with a cluster of lamps on its roof."""
    burnt_army_car(s)
    paint = {'burnt_metal': 'iron_pale', 'steel_rusty': 'steel'}
    s.faces = [(corners, paint.get(stuff, stuff), uv, smooth) for corners, stuff, uv, smooth in s.faces]
    for x, z in ((8.6, 12.4), (10.4, 13)):
        s.rod([(x, 20.6, 10.6), (x, 20.6, z)], .16, 'steel', 6)
        s.drum((x, 21, z), [(0, .4), (.5, .9), (1.3, 1), (1.4, .85)], 'iron_pale', 14, turned(90, 'X'))


# ---- what is left of the bombers -------------------------------------------------------------------------------------

def drift(s, wide, deep, high, stuff='sand_heaped'):
    """A low bank of ground pushed up round a wreck, ragged at its edge."""
    rows, columns = 18, 18
    grid = []
    for r in range(rows + 1):
        row = []
        for c in range(columns + 1):
            x, y = c / columns * 2 - 1, r / rows * 2 - 1
            far = math.hypot(x, y) / max(abs(x), abs(y), 1e-6) if x or y else 1
            x, y = x / far, y / far
            reach = 1 + noise.noise(Vector((x * 2.2, y * 2.2, wide))) * .22
            edge = math.hypot(x, y)
            up = max(0, 1 - edge ** 2.4) * high * (1 + noise.noise(Vector((x * 3, y * 3, 5))) * .7)
            row.append((wide / 2 + x * wide / 2 * reach, deep / 2 + y * deep / 2 * reach, up - (.2 if edge > .97 else 0)))
        grid.append(row)
    s.sheet(grid, .05, stuff)


@model()
def bomber_nose(s):
    """The front of an old bomber half under sand, its cockpit frames empty: 13, 30 and 7. Its nose looks along -Y."""
    drift(s, 13, 30, 2.6)
    many = 20
    rings = [oval(y, (6.6, 3 + (y - 3) * .035), w, h, many, .85) for y, w, h in ((2.6, .6, .6), (3.2, 1.7, 1.6), (5, 2.2, 2.2), (8, 2.4, 2.5), (11, 2.5, 2.7), (13, 2.5, 2.9), (15, 2.5, 3), (17, 2.5, 3), (19, 2.5, 2.9), (22, 2.5, 2.8), (25, 2.4, 2.7), (27.4, 2.3, 2.6))]

    def skin(ring, point):
        up = math.sin(math.tau * (point + .5) / many)
        if ring in (2, 4, 5, 6, 8) and up > .6:
            return None
        return 'copper_worn'
    lined(s, rings, skin, DARK, .2, gone=ragged(2.4, .4, 1), stain=('steel_rusty', ragged(2.2, .16, 6)))
    for ring in range(2, 11):
        s.rod(rings[ring][1:10], .16, WORN, 5)
    for point in (3, 5, 6):
        s.rod([rings[ring][point] for ring in range(2, 11)], .14, WORN, 5)
    for y in (12.6, 16.6):
        seat(s, (6.6, y, 3.2), 1.5, 'leather_dark')
        s.box((6.6, y - 2, 4.4), (2.8, .5, 1), 'gun_black')
    # The stump of a wing and torn panels in the sand.
    loft(s, [[(4.4 - x, 18.6 + a, 3 - x * .25 + b) for a, b in ((-3.4, 0), (-1.6, .5), (3.4, .1), (-1, -.35))] for x in (0, 3, 4.2)], 'copper_worn', False)
    for x, y, size, turn in ((1.8, 9, 2.6, 24), (10.6, 13, 2.2, 60), (11, 21, 3, -12), (3, 27, 2.4, 50)):
        s.box((x, y, 1.5), (size, size * .6, .14), 'copper_worn', turned(turn) @ turned(16, 'X'))


@model()
def bomber_engine(s):
    """An engine torn from its wing lies in the sand with bent propeller blades: 13, 20 and 11. Its hub looks along -Y."""
    drift(s, 13, 20, 2.4)
    tilt = turned(-8, 'X')
    start = len(s.points)
    rings = [oval(y, (0, z), r, r, 20) for y, z, r in ((0, 0, 1), (.6, 0, 1.9), (2, 0, 2.5), (5, 0, 2.6), (8, -.2, 2.5), (11, -.6, 1.9), (13.4, -1, 1))]
    lined(s, rings, lambda ring, point: None if ring in (2, 3) and point in (3, 4, 5) else 'copper_worn', DARK, .2, True, ragged(2, .42, 4), (WORN, ragged(2.4, .1, 2)))
    for a in around(9):
        s.box((math.cos(a) * 1.5, 3.6, math.sin(a) * 1.5), (.9, 2.4, .9), DARK, turned(-math.degrees(a), 'Y'))
    s.drum((0, .2, 0), [(0, 1), (.7, .8), (1.5, .35)], WORN, 14, turned(90, 'X'))
    for a, bend in ((math.radians(80), .4), (math.radians(200), 2.6), (math.radians(320), 1.6)):
        path = [Vector((math.cos(a) * r, -.7 + (r / 5.6) ** 2 * bend, math.sin(a) * r)) for r in (.6, 2, 3.4, 4.8, 5.8)]
        side = Vector((-math.sin(a), .35, math.cos(a)))
        loft(s, [[p - side * w, p + Vector((0, -.12, 0)), p + side * w, p + Vector((0, .12, 0))] for p, w in zip(path, (.3, .6, .75, .65, .3))], WORN, False)
    s.points[start:] = [tilt @ p + Vector((6.4, 5.4, 5)) for p in s.points[start:]]
    for x, y, turn in ((2.6, 14, 40), (10.4, 11, -25), (9, 17, 70)):
        s.box((x, y, 1.6), (2.6, 1.5, .14), 'copper_worn', turned(turn) @ turned(-14, 'X'))


@model()
def bomber_scrap(s):
    """Spars and torn frames of an aircraft stuck in the sand: 11, 15 and 6."""
    drift(s, 11, 15, 1.7)
    for a, b in (((3, 5, .8), (5.2, 9, 5.6)), ((7, 4, .8), (5, 8, 4.6)), ((2.6, 9, .8), (7.4, 11, 3)), ((8.6, 9, .8), (6, 6, 3.6)), ((5, 12.4, .6), (8.8, 7.6, 2.4))):
        a, b = Vector(a), Vector(b)
        way = b - a
        s.box((a + b) / 2, (.5, .35, way.length), 'copper_worn', way.to_track_quat('Z', 'Y').to_matrix())
    for x in (2.4, 3.6):
        s.rod([(x, 7, 2), (x + 4, 14, 3.4)], .12, WORN, 5)
    for at in range(7):
        t = at / 6
        s.rod([(2.4 + 4 * t, 7 + 7 * t, 2 + 1.4 * t), (3.6 + 4 * t, 7 + 7 * t, 2 + 1.4 * t)], .09, WORN, 5)
    for x, y, turn in ((8, 5, 20), (3, 12, 65), (8.4, 11.6, -30)):
        s.box((x, y, 1.2), (2.2, 1.4, .12), 'steel_rusty', turned(turn) @ turned(12, 'X'))
