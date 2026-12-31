"""The pictures of the old freighter: her side, her decks, the walls of her house, and a sheet with funnel, covers and masts.

    blender -b --python paint_tanker.py -- side,deck,house,gear
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint import *                                                           # noqa: E402,F403
from sea_kit import letters                                                   # noqa: E402

SIDE_LONG, SIDE_TOP, SIDE_LOW = 51.2, 22., -10.                               # her side: metres along, and the heights the picture spans
DECK_LONG, DECK_WIDE = 54.6133, 27.3067
HOUSE_LONG, HOUSE_HIGH = 40.96, 20.48
GEAR_LONG, GEAR_HIGH = 40.96, 20.48
FUNNEL_AT, COVERS_AT = (0, 10.), (10.3, 22.9)                                 # columns of the last sheet
TIMBER, STRIPES, MAST = (23.3, 35.9, 0, 9.9), (23.3, 35.9, 10.2, 11.2), (23.3, 40.9, 11.5, 20.4)


def masonry(c, courses, widths, seed, proud=.016, gap=.02):
    """Plates of all sizes set beside each other like the stones of a wall; some are cut again. Gives the nearness to an edge, a
    number for every plate, and the plates as (left, top, wide, high)."""
    pick = np.random.default_rng(seed)
    near, tone = np.full(c.shape, 9., np.float32), np.zeros(c.shape, np.float32)
    plates, y = [], 0.
    while y < c.high - .05:
        high = min(pick.uniform(*courses), c.high - y)
        if c.high - y - high < courses[0] * .6:
            high = c.high - y
        x, first = 0., pick.uniform(0, 3)
        while x < c.wide - .05:
            wide = pick.uniform(*widths) * pick.choice((.5, 1, 1.6))
            if c.wide - x - wide < widths[0]:
                wide = c.wide - x
            if high > 1.7 and pick.random() < .3:
                cut = high * pick.uniform(.35, .65)
                plates += [(x, y, wide, cut), (x, y + cut, wide, high - cut)]
            else:
                plates.append((x, y, wide, high))
            x += wide
        y += high
    shift = pick.uniform(0, c.wide)
    for i, (x, y, w, h) in enumerate(plates):
        for back in (0, -c.wide):
            x0, x1 = np.searchsorted(c.x[0], ((x + shift) % c.wide + back, (x + shift) % c.wide + back + w))
            y0, y1 = np.searchsorted(c.y[:, 0], (y, y + h))
            if x1 <= x0 or y1 <= y0:
                continue
            left = (x + shift) % c.wide + back
            dx = np.minimum(c.x[:, x0:x1] - left, left + w - c.x[:, x0:x1])
            dy = np.minimum(c.y[y0:y1] - y, y + h - c.y[y0:y1])
            near[y0:y1, x0:x1] = np.minimum(dx, dy)
            tone[y0:y1, x0:x1] = pick.random()
            tilt = pick.normal(0, .5, 2) * proud
            c.height[y0:y1, x0:x1] += pick.uniform(0, 1) ** 2 * proud * 1.6 + tilt[0] * (c.x[:, x0:x1] - left) / w + tilt[1] * (c.y[y0:y1] - y) / h
        plates[i] = ((x + shift) % c.wide, y, w, h)
    c.height -= np.clip(1 - near / gap, 0, 1) * proud * 1.2
    return near, tone, plates


def studs(c, places, r=.034, high=.014):
    """Rivet heads: domes in the height; gives a mask of them."""
    out = np.zeros(c.shape, np.float32)
    n = int(np.ceil(r * c.dots * 1.5))
    q = np.arange(-n, n + 1)
    h, w = c.shape
    for x, y in places:
        px, py = (x % c.wide) * c.dots - .5, y * c.dots - .5
        i, k = int(round(px)), int(round(py))
        if n <= k < h - n:
            d = np.sqrt((q[None] + i - px) ** 2 + (q[:, None] + k - py) ** 2) / (r * c.dots)
            dome = np.sqrt(np.clip(1 - d * d, 0, 1))
            cols = (q + i) % w
            rows = slice(k - n, k + n + 1)
            out[rows, cols] = np.maximum(out[rows, cols], dome)
    c.height += out * high
    return out


def rivet_places(plates, seed, each=.17, inset=.09, share=.6):
    """Along the edges of the plates, and inside them in blocks of rows."""
    pick, out = np.random.default_rng(seed), []
    for x, y, w, h in plates:
        if w < .5 or h < .4:
            continue
        if pick.random() < .8:
            for q in (y + inset, y + h - inset):
                out += [(x + t, q) for t in np.arange(inset, w - inset * .5, each)]
        if pick.random() < .8:
            for q in (x + inset, x + w - inset):
                out += [(q, y + t) for t in np.arange(inset + each, h - inset, each)]
        for _ in range(int(w * h * .28 * share + pick.random())):
            cols, rows = pick.integers(4, 10), pick.integers(2, 5)
            wide, high = cols * .15, rows * .26
            if wide < w - .5 and high < h - .5:
                a, b = x + pick.uniform(.25, w - wide - .25), y + pick.uniform(.25, h - high - .25)
                out += [(a + i * .15, b + k * .26) for i in range(cols) for k in range(rows) if pick.random() < .92]
    return out


def words(c, text, x, y, high, bold=.02, worn=.4):
    """Stencilled letters whose middle lies at a place: a mask, worn away in parts."""
    v, f = letters(text, high, bold)
    v = np.c_[v[:, 0] + x, y + high / 2 - v[:, 1]]
    out = np.zeros(c.shape, np.float32)
    for face in f:
        for k in range(1, len(face) - 1):
            a, b, d = v[[face[0], face[k], face[k + 1]]]
            x0, x1 = np.searchsorted(c.x[0], (min(a[0], b[0], d[0]), max(a[0], b[0], d[0])))
            y0, y1 = np.searchsorted(c.y[:, 0], (min(a[1], b[1], d[1]), max(a[1], b[1], d[1])))
            whole = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
            if x1 <= x0 or y1 <= y0 or abs(whole) < 1e-9:
                continue
            px, py = c.x[:, x0:x1] - a[0], c.y[y0:y1] - a[1]
            s, t = (px * (d[1] - a[1]) - (d[0] - a[0]) * py) / whole, ((b[0] - a[0]) * py - px * (b[1] - a[1])) / whole
            out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], (s >= -.001) & (t >= -.001) & (s + t <= 1.001))
    grit = c.cloud(.16, .6)
    return soften(out, .5) * ramp(grit, worn - .22, worn + .1)


def lines(c, segments, wide):
    """Scratches: thin strokes between places."""
    out = np.zeros(c.shape, np.float32)
    for (ax, ay), (bx, by) in segments:
        x0, x1 = np.searchsorted(c.x[0], (min(ax, bx) - wide, max(ax, bx) + wide))
        y0, y1 = np.searchsorted(c.y[:, 0], (min(ay, by) - wide, max(ay, by) + wide))
        if x1 > x0 and y1 > y0:
            px, py, dx, dy = c.x[:, x0:x1] - ax, c.y[y0:y1] - ay, bx - ax, by - ay
            t = np.clip((px * dx + py * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            d = np.hypot(px - t * dx, py - t * dy)
            out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], np.clip(1.3 - d / wide, 0, 1))
    return out


def side():
    """Steel grey above, a ragged field of orange rust, brown and weed below; plates like a wall, every one with its rivets."""
    c = Canvas(SIDE_LONG, SIDE_TOP - SIDE_LOW, 80, 11)
    v = SIDE_TOP - c.y
    big, mid, fine, grit = c.cloud(9., 1.3), c.cloud(1.5, 1.), c.cloud(.24, .8), c.cloud(.05, .4)
    tall = c.cloud(3.2, .9, (2.6, .22))
    near, tone, plates = masonry(c, (1.15, 3.1), (1.6, 6.5), 5, .026, .022)
    c.bulge(.8, 2.4, .010)
    c.dents(90, .7, .030)
    heads = studs(c, rivet_places(plates, 6), .036, .018)
    # old paint, grey with a breath of violet, each plate of its own age
    c.colour[:] = rgb('56555a')
    c.lay(rgb('77767a'), ramp(tone * .75 + big * .25, .45, .95) * .75)
    c.lay(rgb('3f3e42'), ramp(tone * .8 + mid * .2, .42, .10) * .70)
    c.lay(rgb('87847f'), ramp(tall * .7 + fine * .3, .58, .92) * .55)
    c.lay(rgb('33302f'), ramp(c.cloud(2., .9, (3., .2)) * .7 + fine * .3, .56, .9) * .55)
    c.lay(rgb('5b4a40'), ramp(big * .5 + mid * .5, .52, .85) * .6)
    c.rough[:] = .56 + .22 * (fine - .5) + .1 * (tone - .5)
    c.metal[:] = .12
    primed = (tone > .93) * ramp(mid, .15, .4)
    c.lay(rgb('7a4a38'), primed * .7, .75, 0.)
    # rust: a field that climbs from the water, seams, and islands higher up
    line_ = 5.0 + 5.0 * (tall - .5) + 2.2 * (big - .5) + 1.2 * (mid - .5) + 1.0 * (tone - .5)
    low = ramp(v, line_ + 1.3, line_ - 1.0)
    seam = np.clip(1 - near / (.05 + .30 * mid ** 2), 0, 1)
    islands = ramp(big * .4 + mid * .35 + fine * .25, .74, .87)
    solid = c.rust(np.maximum.reduce([low * ramp(fine * .45 + mid * .35 + low * .5, .42, .85), ramp(seam * .7 + fine * .55, .72, 1.08) * .95, islands * .9]), .0030, rgb('80563b'), rgb('593a2a'), rgb('30231d'))
    c.colour *= (1 - .52 * ramp(v, 3.0, -1.6))[..., None]                                                  # darker where the sea has reached
    c.lay(rgb('925a35'), low * ramp(tall * .5 + mid * .5, .50, .82) * ramp(v, 0, 2.5) * .50)
    drip = c.spots([(x + pick_, y + h) for (x, y, w, h), pick_ in zip(plates, np.random.default_rng(8).uniform(.1, 1.5, len(plates)))], .10) * (SIDE_TOP - c.y > 4)
    source = np.maximum(drip, solid * (soften(solid, 4) > .5) * (.2 + .5 * mid) * (v > 3))
    streak = run(source, 2.4 * c.dots, 51)
    c.stain(np.clip(streak - solid * .5, 0, 1), rgb('644030'), .95)
    soot = run(c.spots([(x, .2) for x in np.random.default_rng(3).uniform(0, c.wide, 60)], .25), 5. * c.dots, 60)
    c.lay(rgb('2a2523'), soot * .55 * (.4 + .6 * fine))
    # letters and marks somebody scratched, and long scrapes from quays
    pick, marks = np.random.default_rng(21), []
    for _ in range(13):
        x, y, k = pick.uniform(1, c.wide - 3), SIDE_TOP - pick.uniform(3.5, 12), pick.uniform(.18, .55)
        for i in range(pick.integers(2, 7)):
            p = np.c_[pick.choice((0, .3, .6), 4), pick.choice((0, .5, 1.), 4)] * k + (x + i * k * .85, y) + pick.normal(0, .02, (4, 2))
            marks += list(zip(p[:-1], p[1:]))
    cut = lines(c, marks, .016)
    c.height -= cut * .004
    c.lay(rgb('98918a'), cut * .55, .5)
    scrape = c.cloud(.45, .9, (.13, 12)) * .65 + c.cloud(.12, .7, (.08, 9)) * .35
    bare = ramp(scrape + .12 * np.exp(-((v - 5.5) / 2.) ** 2), .95, 1.02)
    c.lay(rgb('9a9690'), bare * .8, .40, .6)
    c.lay(rgb('241c18'), np.clip(1 - near / .020, 0, 1) * .88, .9, 0.)
    c.lay(rgb('8a8480'), heads * (heads > .75) * (1 - low) * .35, .45, .3)
    c.lay(rgb('2a211d'), np.clip(soften(heads, 3) * 1.6 - heads * 2, 0, 1) * .6)
    # what the sea leaves: scum at the line, weed and shells below it
    w = v + 2.
    wet = np.clip((.25 + .5 * (mid - .5) - w) / .3, 0, 1)
    hairs = c.cloud(.10, .5, (.12, 1.4))
    c.lay(rgb('2f3022') * (.6 + .8 * hairs[..., None]), wet * ramp(c.cloud(2.2, .7) * .6 + fine * .4, .30, .8) * .85, .55, 0.)
    c.height += wet * hairs * .010
    shells = ramp(c.cloud(.05, .3), .82, .92) * ramp(mid, .4, .8) * wet
    c.lay(rgb('958d7a'), shells * .85, .8, 0.)
    c.height += shells * .014
    c.lay(rgb('1a1613'), np.exp(-((w - .25) / .3) ** 2) * (.5 + .4 * fine), .35)
    c.write('tanker_side', 1.05, quality=(84, 80, 74))


def deck():
    """Her decks: grey-brown steel, rubbed bright along the ways, black with oil round the gear."""
    c = Canvas(DECK_LONG, DECK_WIDE, 75, 41)
    big, mid, fine = c.cloud(9., 1.2), c.cloud(1.5, 1.), c.cloud(.25, .8)
    near, tone, plates = masonry(c, (1.5, 2.6), (3., 8.), 9, .010, .018)
    heads = studs(c, rivet_places(plates, 16, .22, .10, .25), .03, .010)
    c.colour[:] = rgb('5d564e')
    c.lay(rgb('7d766a'), ramp(tone * .6 + big * .4, .40, .9) * .7)
    c.lay(rgb('6a4a3a'), ramp(big * .5 + mid * .5, .45, .8) * .65)
    c.lay(rgb('46453f'), ramp(tone, .80, .84) * .6)
    c.rough[:] = .70 + .15 * (fine - .5)
    c.bulge(2.4, 2., .010)
    seam = np.clip(1 - near / (.05 + .4 * mid ** 2), 0, 1)
    solid = c.rust(np.maximum(ramp(big * .4 + mid * .35 + fine * .25, .53, .68), ramp(seam * .7 + fine * .55, .66, 1.02)), .0022)
    c.stain(np.clip(soften(solid, 16) * 1.3 - solid * .6, 0, 1) * (.5 + .5 * mid), much=.75)
    c.lay(rgb('2b2420'), ramp(c.cloud(4.5, 1.1) + .3 * mid + .1 * fine, .90, 1.16) * .5, .32)
    c.lay(rgb('191512'), ramp(c.cloud(5., 1.3) * .8 + mid * .3 + fine * .1, .98, 1.14) * .75, .30)
    c.lay(rgb('9a948a'), ramp(c.cloud(.4, .8, (.2, 9.)) + .08 * mid, .93, 1.02) * .6, .42, .5)
    c.lay(rgb('201a16'), np.clip(1 - near / .016, 0, 1) * .75, .9)
    c.lay(rgb('8d857a'), heads * (heads > .8) * .3)
    c.write('tanker_deck', 1.1, quality=(80, 76, 70))


def house():
    """Walls once painted cream: chalky, patched, brown water under every edge."""
    c = Canvas(HOUSE_LONG, HOUSE_HIGH, 100, 71)
    big, mid, fine = c.cloud(6., 1.2), c.cloud(1.2, 1.), c.cloud(.2, .8)
    tall = c.cloud(2.2, .9, (2.6, .22))
    near, tone, plates = masonry(c, (1.0, 1.7), (1.4, 4.5), 12, .010, .012)
    heads = studs(c, rivet_places(plates, 13, .13, .06, .12), .017, .007)
    c.colour[:] = rgb('9b9280')
    c.lay(rgb('b9b09b'), ramp(tone * .6 + big * .4, .42, .9) * .75)
    c.lay(rgb('77705f'), ramp(tone * .7 + mid * .3, .45, .12) * .65)
    c.lay(rgb('6d6353'), ramp(tall * .6 + fine * .4, .55, .9) * .65)
    c.rough[:] = .64 + .2 * (fine - .5)
    c.bulge(.9, 1.5, .008)
    c.dents(40, .4, .015)
    seam = np.clip(1 - near / (.03 + .22 * mid ** 2), 0, 1)
    field = ramp(big * .35 + mid * .4 + fine * .25, .71, .84)
    solid = c.rust(np.maximum(field, ramp(seam * .65 + fine * .5, .80, 1.08)), .0020, rgb('8c5f42'))
    drip = c.spots([(x + q, y + h) for (x, y, w, h), q in zip(plates, np.random.default_rng(8).uniform(.1, 2., len(plates)))], .05)
    source = np.maximum(drip, solid * (soften(solid, 3) > .5) * (.25 + .55 * mid))
    c.stain(np.clip(run(source, 1.3 * c.dots, 73) - solid * .6, 0, 1), rgb('6b4129'), 1.)
    c.lay(rgb('4d463c'), run(ramp(seam, .6, 1) * mid, 1.6 * c.dots, 74) * .4)
    c.lay(rgb('2c2520'), np.clip(1 - near / .011, 0, 1) * .75, .9)
    c.lay(rgb('c8c0ac'), heads * (heads > .8) * (1 - solid) * .3)
    c.write('tanker_house', 1.05, quality=(80, 76, 70))


def gear():
    """One sheet: the funnel's side, two steel covers, a timber cover, a strip of warning paint, and the paint of the masts."""
    c = Canvas(GEAR_LONG, GEAR_HIGH, 100, 91)
    big, mid, fine = c.cloud(5., 1.2), c.cloud(1.2, 1.), c.cloud(.2, .8)
    tall = c.cloud(2.5, .9, (2.6, .20))
    x, y = c.x, c.y
    near, tone, plates = masonry(c, (1.3, 2.6), (1.2, 3.6), 32, .010, .012)
    inside = lambda b: ((x > b[0]) & (x < b[1]) & (y > b[2]) & (y < b[3])).astype(np.float32)
    timber, stripes, mast = inside(TIMBER), inside(STRIPES), inside(MAST)
    covers = inside((*COVERS_AT, 0, 99))
    funnel = inside((*FUNNEL_AT, 0, 99))
    c.height *= 1 - timber
    seam = np.clip(1 - near / (.03 + .25 * mid ** 2), 0, 1) * (1 - timber)
    heads = studs(c, [p for p in rivet_places(plates, 33, .13, .06, .2) if not (TIMBER[0] - .1 < p[0] % c.wide < TIMBER[1] + .1 and p[1] < TIMBER[3] + .1)], .018, .008)
    c.rough[:] = .62 + .2 * (fine - .5)
    # paints: pale walls of the funnel with a dull red band and a mark; bone white covers; ochre masts gone grey
    c.colour[:] = rgb('8f8a80')
    c.lay(rgb('b3ac9d'), funnel * ramp(tone * .5 + big * .5, .30, .9) * .85)
    band = funnel * (y > 5.2) * (y < 9.6)
    c.lay(rgb('71352a') * (.8 + .4 * big[..., None]), band * .92)
    mark = np.abs(x - 5) / 2.6 + np.abs(y - 7.4) / 1.7
    c.lay(rgb('b7ae9a'), band * (mark < 1) * (mark > .70) * .85)
    c.lay(rgb('b7ae9a'), band * (np.abs(y - 7.4) < .17) * (mark < .72) * .85)
    c.lay(rgb('1e1c1b'), funnel * np.clip(run((y < .12).astype(np.float32) * (.4 + .6 * mid), 7 * c.dots, 90), 0, 1) * .75)
    c.lay(rgb('a9a291'), covers * ramp(tone * .4 + mid * .6, .25, .9) * .9)
    c.lay(rgb('77736a'), mast * (.7 + .3 * tone))
    c.lay(rgb('565450'), mast * ramp(big * .6 + mid * .4, .40, .75) * .85)
    c.lay(rgb('8a7547'), mast * ramp(tone * .6 + mid * .4, .66, .80) * .45)
    c.bulge(1.1, 1.8, .006)
    c.lay(rgb('5d5548'), (1 - timber) * (1 - .6 * mast) * ramp(tall * .6 + fine * .4, .52, .9) * .6)
    for row, (a, b, d) in enumerate((('HOLD 2', 'S.S. MARROW HILL', 'NO FIRE'), ('HOLD 4', 'KEEP CLEAR OF SLINGS', '20 T'))):
        top_, middle = row * 10.24, sum(COVERS_AT) / 2
        for q in np.linspace(0, 12.6, 6)[1:-1]:                               # the panels of a cover lie edge to edge
            gap = np.exp(-((x - COVERS_AT[0] - q) / .035) ** 2) * covers * (y > top_) * (y < top_ + 10.24)
            c.height -= gap * .02
            c.lay(rgb('1d1916'), gap * .9)
        ink = words(c, a, middle - 2.6, top_ + 3.0, 1.5, .03, .28) + words(c, b, middle, top_ + 6.3, .62, .03, .28) + words(c, d, middle + 3.2, top_ + 8.4, .8, .03, .28)
        c.lay(rgb('2b2724'), np.clip(ink, 0, 1) * .85)
        rim = np.minimum(np.minimum(x - COVERS_AT[0], COVERS_AT[1] - x), np.minimum(y - top_, top_ + 10.24 - y))
        c.lay(rgb('a8842c'), covers * (rim < .42) * (rim > 0) * .8)
        c.lay(rgb('1f1c1a'), covers * (rim < .42) * (rim > 0) * (((x + y) / .9) % 1 < .5) * .9)
    c.lay(rgb('b08a2c'), stripes)
    c.lay(rgb('1d1b19'), stripes * (((x + y) / .8) % 1 < .5))
    # timber: planks across, grey and split
    plank = (y - TIMBER[2]) / .31
    each = np.random.default_rng(4).random(40)[np.clip(plank.astype(int), 0, 39)]
    grain = c.cloud(.9, .8, (.12, 9.)) * .6 + c.cloud(.12, .6, (.1, 6.)) * .4
    wood = rgb('5e5040') + (rgb('958770') - rgb('5e5040')) * np.clip(each * .6 + grain * .5, 0, 1)[..., None]
    share = timber[..., None]
    c.colour += (wood - c.colour) * share
    c.height += timber * (grain * .006)
    slit = np.clip(1 - np.minimum(plank % 1, 1 - plank % 1) * .31 / .016, 0, 1) * timber
    c.height -= slit * .02
    c.lay(rgb('15110e'), slit * .92)
    c.lay(rgb('3a2f25'), timber * ramp(mid * .6 + fine * .4, .58, .85) * .55)
    # rust over everything but the timber
    field = ramp(big * .35 + mid * .4 + fine * .25, .68, .82) * (1 - timber)
    more = mast * ramp(big * .4 + mid * .3 + fine * .3, .56, .70)
    solid = c.rust(np.maximum.reduce([field, more, ramp(seam * .65 + fine * .5, .68, 1.0) * (1 - timber)]), .0020)
    c.stain(np.clip(run(solid * (soften(solid, 3) > .5) * (.25 + .55 * mid), 1.5 * c.dots, 93) - solid * .6, 0, 1) * (1 - timber), rgb('6b4129'), .95)
    c.lay(rgb('8f8b84'), stripes * ramp(fine * .6 + mid * .4, .50, .62) * .8, .5, .4)
    c.lay(rgb('2c2520'), np.clip(1 - near / .011, 0, 1) * (1 - timber) * .7, .9)
    c.lay(rgb('c0b8a6'), heads * (heads > .8) * (1 - solid) * .3)
    c.write('tanker_gear', 1.05, quality=(82, 76, 70))


if __name__ == '__main__':
    for name in sys.argv[sys.argv.index('--') + 1].split(','):
        globals()[name]()
