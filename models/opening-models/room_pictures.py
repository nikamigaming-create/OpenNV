"""The pictures on the walls and the floor of the ruined room: wallpaper that has hung for a lifetime, a rug, two framed
views, a magazine. All of our own drawing."""
from paint2d import *


def paper_print(x, y):
    """The printed pattern: a warm grey-green ground with fine stripes, sprays of three leaves, small atom stars and
    leaning ovals between them, in the taste of the nineteen-fifties. Repeats every 0.53 m across and 0.64 m up, with half a step sideways."""
    dot = .0016
    c = np.ones((*x.shape, 3)) * rgb('c9c09c')
    c = over(c, rgb('b9b08c'), .55 * fill(np.abs(((x / .0265) % 1) - .5) * .0265 - .0011, dot))
    u0, v0 = x, y
    for k in range(2):
        ox, oy = k * .265, k * .32
        u = (u0 + ox) % .53 - .265
        v = (v0 + oy) % .64 - .32
        c = over(c, rgb('7d9a86'), .8 * fill(oval(u, v, (.05, -.03), (.085, .036), .7), dot))
        c = over(c, rgb('b9793f'), .82 * fill(oval(u, v, (-.052, .035), (.060, .026), -.65), dot))
        ink = rgb('4c4636')
        d = np.abs(oval(u, v, (.058, -.022), (.085, .036), .7)) - .0010
        c = over(c, ink, .8 * fill(d, dot))
        stem = [(-.03, -.17), (-.012, -.06), (.004, .05), (.03, .15)]
        d = np.minimum.reduce([stroke(u, v, a, b, .0012) for a, b in zip(stem[:-1], stem[1:])])
        for t, (px, py) in enumerate(((-.02, -.11), (-.012, -.06), (-.004, -.005), (.004, .05), (.016, .10))):
            for s in (-1, 1):
                q = (px + s * .034, py + .030)
                d = np.minimum(d, oval(u, v, ((px + q[0]) / 2, (py + q[1]) / 2), (.0215, .0062), math.atan2(.030, s * .034)))
        c = over(c, ink, .85 * fill(d, dot))
        for (sx, sy, r) in ((.165, .10, .034), (-.15, -.12, .024), (.13, -.20, .014)):
            p, q = u - sx, v - sy
            star = 9.
            for i in range(4):
                a = math.pi * i / 4 + .2
                w = (math.cos(a) * r, math.sin(a) * r)
                star = np.minimum(star, stroke(p, q, (-w[0], -w[1]), w, .0010))
                for s in (-1, 1):
                    star = np.minimum(star, np.hypot(p - s * w[0], q - s * w[1]) - .0030)
            c = over(c, rgb('8a3f2c') if r > .03 else ink, .85 * fill(star, dot))
            c = over(c, rgb('d9a24a'), .9 * fill(np.hypot(p, q) - r * .24, dot))
    return c


def aged_wall(wide, high, per_metre, seed, bare, burnt, frames=()):
    """Paper on a wall after the war: bare(x, y) above nought is where it still holds, burnt(x, y) is how near the wound is, 0 to 1.
    Gives the picture and the heights that lie in it."""
    x, y = field(wide, high, per_metre)
    dot = 1 / per_metre
    wave = (cloud(x, y, .5, 3, seed + 1) - .5) * .004
    paper = paper_print(x + wave, y)
    grain = cloud(x, y, .004, 2, seed + 2)
    broad = cloud(x, y, 1.1, 4, seed + 3)
    # sun, smoke and damp have been at it
    paper *= (.90 + .2 * (grain - .5))[..., None]
    faded = paper.mean(2, keepdims=True) * np.array([1.02, .98, .86])
    k = np.clip(.18 + .55 * (broad - .3), 0, .6)[..., None]
    paper = paper * (1 - k) + faded * k
    for (cx, cy, w, h) in frames:                                             # what hung here kept its colours
        d = np.maximum(np.abs(x - cx) - w, np.abs(y - cy) - h)
        inside = fill(d, .012)
        paper = paper * (1 + .16 * inside[..., None])
        paper *= 1 - (.22 * np.exp(-(np.maximum(d, 0) / .05) ** 2) * (1 - inside))[..., None]
    seam = np.abs((x + .11) % .53 - .265)
    edge = np.abs(seam - .265)
    lifted = np.clip(1 - edge / .012, 0, 1) * (cloud(x * 6, y, .5, 3, seed + 4) > .5)
    paper *= (1 - .42 * np.clip(1 - edge / .0022, 0, 1) - .16 * lifted)[..., None]
    # water that ran down from above
    run = cloud(x, y * .06, .10, 4, seed + 5) * .6 + cloud(x, y * .05, .035, 3, seed + 6) * .4
    reach = np.clip((y / high - .30) * 1.3 + (cloud(x, x * 0, .3, 3, seed + 7) - .5) * 1.5, 0, 1)
    stain = np.clip((run - .50) * 5, 0, 1) * reach
    paper = over(paper, rgb('6e5232'), .62 * stain)
    tide = cloud(x, y, .75, 4, seed + 8)
    for level in (.60, .66, .72):
        paper = over(paper, rgb('5d4327'), .34 * np.exp(-((tide - level) / .006) ** 2))
    paper = over(paper, rgb('8b6f47'), .34 * np.clip((tide - .58) * 8, 0, 1))
    mould = np.clip((cloud(x, y, .05, 4, seed + 9, .7) - .60) * 9, 0, 1) * np.clip((cloud(x, y, .6, 3, seed + 10) - .5) * 5, 0, 1)
    paper = over(paper, rgb('2c2a22'), .55 * mould)
    # plaster under it
    plaster = np.ones_like(paper) * rgb('a89c86')
    plaster *= (.72 + .5 * cloud(x, y, .22, 5, seed + 11))[..., None]
    plaster = over(plaster, rgb('6d5c45'), .5 * np.clip((cloud(x, y, .5, 4, seed + 12) - .5) * 4, 0, 1))
    crack = np.abs(cloud(x, y, .42, 4, seed + 13) - .5)
    plaster = over(plaster, rgb('3c332a'), .75 * np.clip(1 - crack / .0035, 0, 1))
    holds = bare(x, y)
    fray = holds + (cloud(x, y, .014, 3, seed + 14) - .5) * .030
    kept = fill(-fray, dot * 1.5)
    torn = np.clip(1 - np.abs(fray - .010) / .010, 0, 1) * (fray > 0)           # where it tore, its white back shows
    shadow = np.clip(1 - np.abs(holds + .012) / .014, 0, 1) * (1 - kept)
    out = plaster * (1 - (.55 * shadow)[..., None])
    out = out * (1 - kept[..., None]) + over(paper, rgb('d8cfb8'), .85 * torn) * kept[..., None]
    # soot and dust
    fire = np.clip(burnt(x, y) + (cloud(x, y, .35, 5, seed + 15, .65) - .5) * .9, 0, 1)
    scorch = np.clip((fire - .42) * 2.4, 0, 1)
    out = over(out, rgb('5a3a20'), .55 * np.clip((fire - .25) * 3, 0, 1) * (1 - scorch))
    out = over(out, rgb('17130f'), .90 * scorch ** 1.3)
    foot = np.clip(1 - y / .55, 0, 1) ** 1.6
    out = over(out, rgb('4b4033'), (.55 * foot * (.5 + cloud(x, y, .2, 4, seed + 16)))) * (1 - .30 * np.clip(1 - y / .10, 0, 1))[..., None]
    splash = np.clip((cloud(x, y, .018, 3, seed + 17) - .70) * 12, 0, 1)
    out = over(out, rgb('8a7d68'), .4 * splash)
    height = .0012 * kept + .0006 * (grain - .5) * .4 + .0016 * lifted * kept + .0030 * (cloud(x, y, .06, 4, seed + 18) - .5) * (1 - kept) - .003 * np.clip(1 - crack / .006, 0, 1) * (1 - kept)
    height += .0035 * np.clip((cloud(x, y, .11, 3, seed + 19) - .60) * 3, 0, 1) * kept * np.clip((tide - .45) * 4, 0, 1)
    return out, height


def rug(wide, deep, per_metre, seed=5):
    """A woven rug: a dark teal field with three great leaning ovals, thin crossing lines and small stars in a rust border."""
    x, y = field(wide, deep, per_metre)
    dot = 1.4 / per_metre
    wx, wy = x + (cloud(x, y, .02, 2, seed) - .5) * .004, y + (cloud(x, y, .02, 2, seed + 1) - .5) * .004
    cx, cy = wx - wide / 2, wy - deep / 2
    c = np.ones((*x.shape, 3)) * rgb('2f4b4c')
    for (px, py, rx, ry, turn, tone) in ((-.62, .10, .52, .34, .5, 'a5552d'), (.55, -.18, .62, .30, -.45, 'b98a3c'), (.10, .32, .34, .20, .15, 'c9bb93'), (-.25, -.48, .46, .16, -.1, '6c7f62')):
        d = oval(cx, cy, (px, py), (rx, ry), turn)
        c = over(c, rgb(tone), fill(d, dot))
        c = over(c, rgb('1d2626'), fill(np.abs(d + .030) - .006, dot))
    for (a, b) in (((-1.2, -.7), (.9, .65)), ((-1.1, .55), (1.2, -.35)), ((-.35, -.9), (.2, .9)), ((.35, .85), (1.05, -.8))):
        c = over(c, rgb('16191a'), .92 * fill(stroke(cx, cy, a, b, .0075), dot))
    for (px, py, r) in ((-.95, -.42, .13), (.98, .42, .15), (.02, -.10, .10), (-.30, .62, .08), (.62, .66, .08)):
        d = 9.
        for i in range(3):
            a = math.pi * i / 3 + .35
            d = np.minimum(d, stroke(cx - px, cy - py, (-math.cos(a) * r, -math.sin(a) * r), (math.cos(a) * r, math.sin(a) * r), .0065))
        c = over(c, rgb('d6c391'), fill(d, dot))
        c = over(c, rgb('a5552d'), fill(np.hypot(cx - px, cy - py) - r * .26, dot))
    rim = np.minimum(np.minimum(wx, wide - wx), np.minimum(wy, deep - wy))
    c = over(c, rgb('8e4526'), fill(rim - .13, dot))
    c = over(c, rgb('c9a65c'), fill(np.abs(rim - .13) - .008, dot))
    c = over(c, rgb('241a14'), fill(np.abs(rim - .045) - .010, dot))
    # the weave, then what lies on it
    knots = .5 + .5 * np.sin(x * 2 * np.pi / .0052) * np.sin(y * 2 * np.pi / .0060)
    rows = .5 + .5 * np.sin(y * 2 * np.pi / .0060 + (cloud(x, y, .05, 2, seed + 2) - .5) * 5)
    c = c * (.80 + .22 * knots + .10 * rows)[..., None] * (.82 + .36 * cloud(x, y * 6, .05, 3, seed + 3))[..., None]
    worn = np.clip((cloud(x, y, .5, 4, seed + 4) - .52) * 4, 0, 1) * np.exp(-((cx * .8) ** 2 + (cy + .3) ** 2) / .5)
    c = over(c, rgb('877a5e'), .5 * worn)
    dust = np.clip((cloud(x, y, .7, 5, seed + 5, .6) - .40) * 2.6, 0, 1)
    c = over(c, rgb('9c8b70'), .50 * dust * (.6 + .4 * knots))
    grit = np.clip((cloud(x, y, .006, 2, seed + 6) - .72) * 10, 0, 1) * (.3 + dust)
    c = over(c, rgb('beb199'), .6 * grit)
    damp = np.clip((cloud(x, y, .45, 4, seed + 7) - .60) * 7, 0, 1)
    c *= (1 - .45 * damp)[..., None]
    hole = np.hypot(cx - .78, cy + .52) + (cloud(x, y, .10, 4, seed + 8) - .5) * .22
    c = over(c, rgb('0e0b09'), np.clip((.27 - hole) / .10, 0, 1))
    c = over(c, rgb('4a2d17'), .7 * np.clip(1 - np.abs(hole - .30) / .06, 0, 1))
    height = .0016 * knots + .0010 * rows + .0008 * (dust - .5)
    return c, height


def desert_view(w=640, h=460):
    """A framed view: red hills, a road and a big evening sun, in flat colours."""
    x, y = np.meshgrid((np.arange(w) + .5) / w * 1.4, 1 - (np.arange(h) + .5) / h)
    dot = 1.4 / w
    c = np.ones((h, w, 3)) * rgb('e0b064')
    c = over(c, rgb('d98f4b'), np.clip((.75 - y) * 3, 0, 1))
    c = over(c, rgb('f0dca0'), fill(np.hypot(x - .95, y - .58) - .13, dot))
    for k, (tone, base, high_) in enumerate((('b0603c', .46, .16), ('84402e', .38, .13), ('553028', .27, .09))):
        ridge = base + high_ * (cloud(x + k * 3, x * 0, .34, 3, 40 + k) - .5) * 2
        c = over(c, rgb(tone), fill(y - ridge, dot))
    c = over(c, rgb('cda05f'), fill(y - .16 - .02 * np.sin(x * 5), dot))
    road = np.abs(x - .62 - (y - .1) * .5) - .16 * np.clip(.24 - y, 0, 1) / .24 - .004
    c = over(c, rgb('3f3a38'), fill(road, dot) * (y < .19))
    c = c * (.86 + .25 * cloud(x, y, .03, 3, 50))[..., None]
    return over(c, rgb('7d6b4c'), .35 * np.clip((cloud(x, y, .4, 4, 51) - .45) * 4, 0, 1))


def boat_view(w=460, h=600):
    """A framed view: a white boat with a tall sail on a green lake."""
    x, y = np.meshgrid((np.arange(w) + .5) / w * .77, 1 - (np.arange(h) + .5) / h)
    dot = .77 / w
    c = np.ones((h, w, 3)) * rgb('b9cbbd')
    c = over(c, rgb('e8dcb4'), .8 * fill(oval(x, y, (.2, .80), (.17, .035)), .02))
    c = over(c, rgb('e8dcb4'), .8 * fill(oval(x, y, (.56, .88), (.15, .028)), .02))
    ridge = .50 + .07 * np.sin(x * 9) + .03 * np.sin(x * 23 + 1)
    c = over(c, rgb('5c7a66'), fill(y - ridge, dot))
    c = over(c, rgb('3f6a68'), fill(y - .40, dot))
    for k in range(9):
        c = over(c, rgb('7fa39a'), .6 * fill(np.abs(y - .37 + k * .04 - .006 * np.sin(x * 30 + k)) - .003, dot) * (cloud(x + k, y, .16, 2, 60 + k) > .5))
    sail = np.maximum(np.maximum(-(x - .30), (x - .30) - (.88 - y) * .42), .38 - y)
    c = over(c, rgb('efe6cc'), fill(sail, dot))
    jib = np.maximum(np.maximum((x - .285), -(x - .285) - (.80 - y) * .30), .40 - y)
    c = over(c, rgb('b5512f'), fill(jib, dot))
    hull_ = np.maximum(np.maximum(y - .355, .285 - y), np.abs(x - .32) - .19 + (.355 - y) * .8)
    c = over(c, rgb('f2ead4'), fill(hull_, dot))
    c = over(c, rgb('7a2f24'), fill(np.maximum(hull_, np.abs(y - .335) - .008), dot))
    c = c * (.88 + .22 * cloud(x, y, .03, 3, 61))[..., None]
    return over(c, rgb('6b5a3c'), .5 * np.clip((cloud(x, y, .3, 4, 62) - .5) * 4, 0, 1))
