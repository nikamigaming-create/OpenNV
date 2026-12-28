"""The two pictures of the docking port: the ship's plating with the ram below it, and the port itself.

    blender -b --python paint_port.py -- hull,port
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403
from paint_tanker import lines                                                # noqa: E402
from port_plan import *                                                       # noqa: E402,F403

STEEL, YELLOW, BLACK = rgb('6f6c68'), rgb('b58a22'), rgb('1c1a18')


def hull():
    """Grey steel above, a field of rust below, rust and dirt under every rivet and every edge, long runs below the port."""
    c = Canvas(WIDE, WIDE, PLATE_DOTS, 7)
    big, mid, fine, grit = c.cloud(2.6, 1.2), c.cloud(.55, 1.), c.cloud(.09, .8), c.cloud(.02, .4)
    tall = c.cloud(1.1, .9, (2.6, .22))
    x, y = c.x - WIDE / 2, HIGH / 2 - c.y
    side = (c.y < HIGH).astype(np.float32)
    near, tone = np.full(c.shape, 9., np.float32), np.zeros(c.shape, np.float32)
    plates, pick = course_plan(), np.random.default_rng(3)
    for a, b, w, h, _ in plates:
        x0, x1 = np.searchsorted(x[0], (a, a + w))
        y0, y1 = np.searchsorted(-y[:, 0], (-(b + h), -b))
        near[y0:y1, x0:x1] = np.minimum(np.minimum(x[:, x0:x1] - a, a + w - x[:, x0:x1]), np.minimum(y[y0:y1] - b, b + h - y[y0:y1]))
        tone[y0:y1, x0:x1] = pick.random()
    c.bulge(.6, .8, .004)
    c.dents(70, .12, .006)
    c.colour[:] = rgb('504f52')
    c.lay(rgb('74736f'), ramp(tone * .7 + big * .3, .42, .95) * .8)
    c.lay(rgb('37363a'), ramp(tone * .7 + mid * .3, .42, .10) * .75)
    c.lay(rgb('8b8780'), ramp(tall * .65 + fine * .35, .56, .88) * .55)
    c.lay(rgb('2f2b29'), ramp(c.cloud(.7, .9, (3., .2)) * .7 + fine * .3, .55, .88) * .6)
    c.rough[:] = .52 + .24 * (fine - .5) + .1 * (tone - .5)
    c.metal[:] = .25
    # a pale scraped band, and the rust that begins below it
    line_ = -.75 + 1.3 * (tall - .5) + .7 * (big - .5) + .5 * (tone - .5)
    low = ramp(y, line_ + .35, line_ - .35) * side
    c.lay(rgb('a7a298'), np.exp(-((y + .42 - .2 * (big - .5)) / .10) ** 2) * ramp(c.cloud(.3, .8, (.15, 8.)) * .7 + fine * .3, .45, .75) * .85 * side, .5)
    studs_ = np.array(stud_plan(plates))
    spots = [(q[0] + WIDE / 2, HIGH / 2 - q[1]) for q in studs_]
    halo = c.spots(spots, .046)
    seam = np.clip(1 - near / (.02 + .10 * mid ** 2), 0, 1) * side
    field = ramp(big * .4 + mid * .35 + fine * .25, .66, .80)
    share = np.maximum.reduce([low * ramp(fine * .4 + mid * .35 + low * .5, .42, .85), ramp(seam * .7 + fine * .55, .70, 1.05), field * .9 * side, halo * ramp(fine * .5 + mid * .5, .42, .75)])
    solid = c.rust(share, .0016, rgb('94602f') * .5 + rgb('80563b') * .5, rgb('5f3d2a'), rgb('31231c'))
    c.lay(rgb('9a5f2e'), low * ramp(tall * .5 + mid * .5, .45, .78) * .55)
    c.colour *= (1 - .45 * ramp(y, -1.5, -3.2) * side)[..., None]
    # runs: from rivets, from the lower edges of the plates, from the foot of the port
    source = np.maximum(halo * (.3 + .6 * mid), seam * ramp(mid, .55, .8) * .8)
    a = np.linspace(-150, -30, 40)
    foot = c.spots([(WIDE / 2 + (FOOT + .02) * np.cos(np.radians(t)), HIGH / 2 - (FOOT + .02) * np.sin(np.radians(t))) for t in a], .06) * side
    runs = np.maximum(run(source, .32 * c.dots, 51), run(foot * (.35 + .65 * fine), 1.1 * c.dots, 52)) * side
    c.stain(np.clip(runs - solid * .35, 0, 1), rgb('5d3a27'), 1.)
    d = np.hypot(x, y)
    c.lay(rgb('1b1715'), np.exp(-((d - FOOT) / .10) ** 2) * side * (.5 + .5 * fine) * .85, .8)
    c.lay(rgb('1d1714'), np.clip(halo - c.spots(spots, .026), 0, 1) * .55 * side)
    c.lay(rgb('8f8a83'), c.spots(spots, .013) * (1 - low * .6) * .5, .42, .5)
    c.lay(rgb('171210'), np.clip(1 - near / .008, 0, 1) * side * .95, .9, 0.)
    marks, pick = [], np.random.default_rng(31)
    for _ in range(9):                                                        # letters somebody scratched
        a, b, k = pick.uniform(.4, WIDE - 1), pick.uniform(.3, 4.4), pick.uniform(.07, .16)
        for i in range(pick.integers(3, 7)):
            p = np.c_[pick.choice((0, .3, .6), 4), pick.choice((0, .5, 1.), 4)] * k + (a + i * k * .85, b)
            marks += list(zip(p[:-1], p[1:]))
    cut = lines(c, marks, .006) * side
    c.height -= cut * .002
    c.lay(rgb('a9a298'), cut * .6, .5)
    scrape = ramp(c.cloud(.25, .9, (.10, 12)) * .65 + c.cloud(.06, .7, (.08, 9)) * .35, .94, 1.02) * side
    c.lay(rgb('a09c96'), scrape * .8, .36, .6)
    # the port's outer wall: a strip that goes once round
    wall = (np.abs(c.y - RINGWALL - .42) < .42).astype(np.float32)
    grey = rgb('5b5955') * (.7 + .6 * mid[..., None])
    c.colour += (grey - c.colour) * wall[..., None]
    c.height *= 1 - wall
    c.rust(wall * ramp(big * .3 + mid * .4 + fine * .3, .46, .66), .0014, rgb('80563b'), rgb('593a2a'), rgb('30231d'))
    c.lay(rgb('8d887f'), wall * ramp(c.cloud(.3, .8, (3., .3)) * .6 + fine * .4, .60, .85) * .6, .45, .4)
    # the ram: stripes in front, worn through to steel along it; greased iron behind
    v = c.y - RAM
    ram = ((v > -.06) & (v < np.pi * RAM_R + .06)).astype(np.float32)
    bare = rgb('6a6762') * (.65 + .6 * mid[..., None])
    c.colour += (bare - c.colour) * ram[..., None]
    c.height *= 1 - ram
    c.metal += (.55 - c.metal) * ram
    c.rough += (.42 + .25 * (fine - .5) - c.rough) * ram
    front = ram * (c.x < STRIPED)
    dark = (((c.x * 1.15 + v) / (np.pi * RAM_R / 4)) % 1 < .5).astype(np.float32)
    paint_ = YELLOW * (.75 + .4 * mid[..., None])
    paint_ = paint_ + (BLACK - paint_) * dark[..., None]
    drag = c.cloud(.35, .8, (.12, 9.))
    kept = front * ramp(drag * .45 + mid * .35 + fine * .25, .66, .55)
    c.colour += (paint_ - c.colour) * kept[..., None]
    c.height += kept * .0012
    c.metal *= 1 - kept
    c.rough += (.55 - c.rough) * kept
    c.rust(ram * ramp(big * .3 + mid * .4 + fine * .3, .58, .74), .0012, rgb('80563b'), rgb('593a2a'), rgb('30231d'))
    c.lay(rgb('a5a19a'), ram * ramp(drag * .6 + c.cloud(.08, .6, (.1, 9.)) * .4, .70, .86) * .7, .28, .85)
    c.lay(rgb('14110f'), ram * ramp(c.cloud(.9, 1.1), .72, .92) * .7, .24)
    c.write('port_hull', 1.1, half=True, quality=(88, 85, 80))


def port():
    """The disc, the ring, the keyhole's walls, bare iron and the painted head."""
    c = Canvas(SHEET, SHEET, 400, 77)
    big, mid, fine = c.cloud(1.6, 1.2), c.cloud(.35, 1.), c.cloud(.06, .8)
    tall = c.cloud(.8, .9, (2.8, .18))
    drag = c.cloud(.5, .8, (.10, 10.))
    inside = lambda f: ((c.x >= f[0]) & (c.x < f[0] + f[2] + .02) & (c.y >= f[1] - .02) & (c.y < f[1] + f[3] + .02)).astype(np.float32)
    face, iron, ring, walls, claw = map(inside, (FACE, IRON, RING, WALLS, CLAW))
    c.rough[:] = .5 + .25 * (fine - .5)
    # bare iron everywhere to begin with
    c.colour[:] = rgb('55524d')
    c.lay(rgb('7d7a74'), ramp(mid * .6 + fine * .4, .45, .85) * .6)
    c.metal[:] = .5
    # the disc: thick pale paint, polished in circles by the ram, dirt in its corners
    x, y = c.x - 1.1, 1.1 - c.y
    r, turn = np.hypot(x, y), np.arctan2(y, x)
    c.lay(rgb('a59f8f'), face * .92, .58, 0.)
    c.lay(rgb('c2bba8'), face * ramp(tall * .6 + big * .4, .42, .8) * .7)
    c.lay(rgb('6c675b'), face * ramp(tall * .7 + fine * .3, .58, .85) * .65)
    hole = keyhole(np.linspace(-np.pi, np.pi, 1441))
    gap = r - np.interp(turn, np.linspace(-np.pi, np.pi, 1441), hole)
    bands = np.interp(r, np.linspace(0, 1.2, 700), cloud((8, 700), 9, 5, .5)[0]).astype(np.float32)
    arcs = ramp(bands * .75 + fine * .35 + .12 * mid, .74, .90) * face * (gap > 0)
    chip = face * ramp(mid * .45 + fine * .35 + np.exp(-np.clip(gap, 0, 9) / .05) * .5 + np.exp(-np.clip(1.075 - r, 0, 9) / .03) * .3, .70, .80)
    c.height -= chip * .0010
    c.lay(rgb('5c5650'), chip, .5, .5)
    c.lay(rgb('b9b6b0'), arcs * .75, .30, .8)
    c.height -= arcs * .0004
    rust_ = np.maximum(chip * ramp(fine * .6 + mid * .4, .52, .72), face * ramp(big * .4 + mid * .35 + fine * .25, .70, .84))
    low = c.spots([(1.1 + a * np.cos(t), 1.1 - a * np.sin(t)) for a, t in zip(hole[::24], np.linspace(-np.pi, np.pi, 1441)[::24])], .03)
    # the ring: old red over pale primer, both chipped, a dark ring round every bolt
    v = (c.y - RING[1]) / RING[3]
    red = rgb('8e2119') * (.75 + .5 * mid[..., None])
    c.lay(rgb('978c7e'), ring * .95, .6, 0.)
    left = ring * ramp(c.cloud(.45, .9, (1.6, .5)) * .5 + big * .25 + fine * .3, .40, .47)
    c.colour += (red - c.colour) * left[..., None]
    c.lay(rgb('b04a38'), left * ramp(fine * .5 + drag * .5, .60, .85) * .6)
    c.height += left * .0009
    edge = np.exp(-np.clip(np.minimum(v, 1 - v), 0, 1) * RING[3] / .018) * ring
    worn = ring * ramp(edge * .55 + fine * .35 + mid * .35, .62, .74)
    c.lay(rgb('77736c'), worn, .38, .7)
    c.height -= worn * .0008
    bolts = [((k + .5) * SHEET / 12, RING[1] + RING[3] * .62) for k in range(12)]
    c.lay(rgb('241b17'), np.clip(c.spots(bolts, .085) - c.spots(bolts, .055) * .3, 0, 1) * ramp(fine, .2, .6) * .8, .8, 0.)
    weep = run(c.spots(bolts, .05), .14 * c.dots, 9) * ring
    # the walls of the keyhole: black grease, long scuffs where the ram has gone in and out
    c.lay(rgb('2d2a27'), walls * .85, .42, .3)
    c.lay(rgb('8d8982'), walls * ramp(c.cloud(.3, .8, (9., .12)) * .6 + fine * .3 + .22 * (1 - (c.y - WALLS[1]) / WALLS[3]), .66, .84) * .8, .30, .8)
    # the head: yellow and black, worn off along its length
    stripes = (((c.x + (c.y - CLAW[1])) / .32) % 1 < .5).astype(np.float32)
    paint_ = YELLOW * (.7 + .5 * mid[..., None])
    paint_ = paint_ + (BLACK - paint_) * stripes[..., None]
    kept = claw * ramp(c.cloud(.4, .8, (8., .15)) * .4 + mid * .35 + fine * .3, .62, .52)
    c.colour += (paint_ - c.colour) * kept[..., None]
    c.metal *= 1 - kept
    c.height += kept * .001
    c.lay(rgb('aaa69f'), (claw - kept).clip(0, 1) * ramp(fine * .5 + drag * .5, .55, .8) * .7, .30, .85)
    rust_ = np.maximum.reduce([rust_, (1 - face - walls) * ramp(big * .3 + mid * .4 + fine * .3, .60, .76), worn * ramp(mid, .55, .75) * .8])
    solid = c.rust(rust_, .0010, rgb('80563b'), rgb('593a2a'), rgb('30231d'))
    c.stain(np.clip(np.maximum(run(np.maximum(low * .5 * mid, solid * .4 * (soften(solid, 2) > .5)) * face, .22 * c.dots, 12) * face, weep), 0, 1), rgb('5d3a27'), .85)
    c.lay(rgb('1a1613'), face * np.exp(-np.clip(1.09 - r, 0, 9) / .02) * .8, .8)
    c.write('port_ring', 1.1, half=True, quality=(88, 85, 80))


if __name__ == '__main__':
    for name in sys.argv[sys.argv.index('--') + 1].split(','):
        globals()[name]()
