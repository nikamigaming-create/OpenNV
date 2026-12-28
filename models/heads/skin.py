"""The colour of living skin, worked out from where on the face a place is. Nothing here is a picture of anybody."""
from kit import *

def blend(a, b, t):
    t = np.clip(np.asarray(t, F), 0, 1)
    return a + (np.asarray(b, F) - a) * (t[:, None] if t.ndim else t)

def blob(P, c, r):
    return np.exp(-(nrm((P - V3(*c)) / V3(*r))) ** 2)

def mirrored(P): q = P.copy(); q[:, 0] = np.abs(q[:, 0]); return q

LIGHT = dict(pale=(.52, .32, .215), deep=(.40, .215, .135), red=(.46, .13, .085), warm=(.52, .33, .19), socket=(.24, .115, .085), lip=(.36, .125, .09), crease=(.17, .065, .04), beard=(.17, .135, .115), stubble=0., blotch=1., freckles=0., spots=0., flush=1., shine=.30, rough=.56, pores=1., dirt=0.)

def eye_place(P, h):
    """Every point as seen from the nearer eye, outwards positive."""
    return mirrored(P) - h.eye

def paint(s, h, **own):
    """Sets the masks the skin surface reads: col, stubble, wet, pore."""
    t = dict(LIGHT); t.update(own); P = h.straight(s.p); q = mirrored(P); x, y, z = P.T; ax = np.abs(x); cup = s.m['cup']
    big = fbm(P, 5.5, 21, 3); mid = fbm(P, 1.5, 22, 4); small = fbm(P, .38, 23, 3)
    c = blend(np.tile(V3(*t['deep']), (len(P), 1)), t['pale'], .55 + .55 * big + .35 * mid)
    front = smooth01(y, 2, 7)
    warm = np.maximum(blob(P, (0, 8, 6), (5.5, 5, 3.4)), .7 * blob(q, (2.6, 9, -6.5), (1.6, 3, 1.6)))
    c = blend(c, t['warm'], .45 * warm)
    nose = blob(P, (0, 10.6, h.tip_z), (1.7, 2.2, 1.35)); wings = blob(q, (1.4, 9.4, h.base_z + .7), (.9, 1.4, .9)); cheek = blob(q, (4.5, 6, -2.9), (2.3, 3., 1.9)); chin = blob(P, (0, 8.5, h.chin_z), (1.8, 2.5, 1.2)); ears = smooth01(ax, 6.9 * h.wide, 7.7 * h.wide) * (z < 3) * (z > -7) * (y < 2) * (y > -5)
    red = np.clip(.75 * nose + .55 * wings + .60 * cheek + .22 * chin + .55 * ears, 0, 1) * (.65 + .7 * np.clip(.5 + mid, 0, 1.2)) * t['flush']
    c = blend(c, t['red'], .72 * red); c = blend(c, t['warm'] * V3(1.05, 1., .72), .40 * blob(P, (0, 8, 5.5), (5, 5, 2.6)))
    e = eye_place(P, h); near = np.exp(-(np.maximum(nrm(e * V3(1, .8, 1.15)) - 1.35, 0) / .75) ** 2) * (y > 4)
    under = blob(e, (-.1, 1., -1.15), (1.7, 1.6, .75)); inner = blob(e, (-1.65, 1.1, .1), (.8, 1.4, 1.))
    c = blend(c, t['socket'], (.40 * near + .38 * under + .35 * inner) * t.get('shadow', 1.))
    c = blend(c, t['red'], .34 * t['blotch'] * np.clip(fbm(P, 2.2, 33, 4) + .08, 0, 1) * front); c = blend(c, V3(*t['deep']) * V3(.86, .92, .84), .42 * t['blotch'] * np.clip(fbm(P, 3.1, 34, 4) + .02, 0, 1) * front)     # blood and shade under the skin, never the same twice
    if t['stubble']:
        jaw = smooth01(-z, -h.base_z - .4 - .55 * smooth01(ax, 2.2, 6.4) * 3.2, -h.base_z + 1.0) * smooth01(z, -14.5, -12.) * smooth01(y, -2.6, .3)
        lipless = 1 - np.exp(-(np.maximum(np.maximum(z - h.lip_top(x), h.lip_bottom(x) - z), 0) / .18) ** 2) * (ax < h.mouth_w) * (y > 5)
        bare = 1 - .75 * blob(q, (3.4, 7., -5.3), (1.5, 3., 1.2)) - .45 * blob(P, (0, 9, h.mouth_z - 1.35), (2.2, 3, .35)) * 0
        beard = jaw * lipless * np.clip(bare, 0, 1) * (.75 + .5 * np.clip(.5 + mid, 0, 1)) * t['stubble']; c = blend(c, t['beard'], .55 * np.clip(beard, 0, 1)); s.m['stubble'] = np.clip(beard, 0, 1)
    else: s.m['stubble'] = np.zeros(len(P), F)
    c *= (1 + .16 * t['blotch'] * mid + .13 * t['blotch'] * small)[:, None]
    c = blend(c, t['red'], np.clip(fbm(P, .9, 31, 4) - .22, 0, 1) * .8 * t['blotch'] * front)
    if t['spots']:
        a, b, who = cells(P + .3 * np.stack([noise(P, .5, 5), noise(P, .5, 6), noise(P, .5, 7)], 1), 1.15, 41); size = .08 + .20 * ((who * 7.3) % 1); c = blend(c, V3(*t['deep']) * .42, smooth01(size - a, -.05, .05) * (who > 1 - .55 * t['spots']) * .75)
    if t['freckles']:
        a, b, who = cells(P, .34, 43); size = .035 + .055 * ((who * 5.7) % 1); c = blend(c, V3(*t['deep']) * .55, smooth01(size - a, -.02, .03) * (who > .45) * t['freckles'] * np.clip(blob(P, (0, 9, -2.5), (6, 6, 2.6)) + .25, 0, 1))
    if t['dirt']: c = blend(c, (.07, .045, .03), np.clip(fbm(P, 2.6, 51, 5) - .05, 0, 1) * 1.6 * t['dirt'])
    c = blend(c, t['crease'], .70 * np.clip(cup - .10, 0, 1)); c *= (1 + .16 * np.clip(-cup, 0, 1))[:, None]
    # lips, the wet rims of the lids, and what is inside the mouth
    lz = np.minimum(h.lip_top(x) - z, z - h.lip_bottom(x)); lip = smooth01(lz, -.06, .12) * smooth01(h.mouth_w * 1.0 - ax, 0, .35) * (y > 6.5)
    lines = fbm(P * V3(1, .25, .22), .13, 61, 2); c = blend(c, V3(*t['lip']), .82 * lip); c *= (1 + .30 * lip * lines)[:, None]
    bag = nrm((P - V3(0, 5.0, h.mouth_z - .15)) / V3(2.75, 3.62, 1.68)); inside = (bag < 1.) * (y < 9.0) * 1.
    c = blend(c, (.16, .035, .028), inside)
    u, l = h.slit(e[:, 0]); d = np.maximum(np.maximum(e[:, 2] - u, l - e[:, 2]), np.abs(e[:, 0]) - h.slit_w); rim = np.exp(-(np.maximum(d, 0) / .075) ** 2) * (y > 5) * (nrm(e) < 2.1); c = blend(c, (.44, .15, .105), .55 * rim)
    c = blend(c, (.02, .008, .006), (nrm(e) < h.eye_r + .06) * (e[:, 1] < .9) * 1.)
    if 'scalp' in t:                                                                                          # what is under the hair takes its colour
        ground = np.asarray(t['scalp'][0], F); c = blend(c, ground * min(1., .24 / float(ground.mean())), t['scalp'][1](s))
    if 'brow' in t:                                                                                            # the shadow of the brow hair on the skin
        line, thick, colour, much = t['brow']; line = h.brow_line(line); colour = np.asarray(colour, F); colour = colour * min(1., .13 / float(colour.mean())); much = max(much, .85) * (.92 + .25 * noise(P, .16, 78)); l = bez([(a, b, 0) for a, b in line], 30)[:, :2]; best = np.full(len(P), 9., F); al = np.zeros(len(P), F)
        for i, (a, b) in enumerate(zip(l, l[1:])): v = b - a; f = np.clip((np.stack([ax, z], 1) - a) @ v / max(v @ v, 1e-9), 0, 1); d = np.hypot(ax - a[0] - f * v[0], z - a[1] - f * v[1]); n = d < best; best[n] = d[n]; al[n] = (i + f[n]) / (len(l) - 1)
        c = blend(c, colour, much * smooth01(thick * .5 * np.interp(al, [0, .15, .55, 1], [.6, 1, .8, .2]) + .16 * noise(P, .22, 77) - best, -.24, .12) * (y > 4))
    if 'marks' in t: c = t['marks'](s, h, c)                                                                   # paint, tattoos, scars
    lumin = c.mean(1, keepdims=True); c = lumin + (c - lumin) * 1.12; c = c * .62 * (1 + .34 * fbm(P, 2.4, 81, 4) + .10 * smooth01(z, 2, 6) * front)[:, None]                  # darker, and never the same in two places
    grime = np.clip(1.5 * cup - .05, 0, 1) * t.get('grime', 1.); c = blend(c, V3(*t['crease']) * .42, .80 * grime)
    s.m['col'] = np.clip(c, .002, .95); s.m['wet'] = np.clip(.55 * lip + rim + inside, 0, 1); s.m['pore'] = np.clip(.35 + .9 * nose + .7 * wings + .8 * cheek * .8 + .35 * chin, 0, 1) * (1 - lip) * t['pores']; s.m['shine'] = np.clip(.95 * nose + .5 * wings + .85 * blob(P, (0, 9, 5), (3.8, 4, 2.4)) + .45 * cheek + .4 * chin + .9 * lip * (z < h.line(x)), 0, 1) * np.clip(.8 + .5 * mid, .3, 1.2)
    s.look = t

def surface(name, t):
    m = Mat(name); col = m.attr('col', True); stub = m.attr('stubble'); wet = m.attr('wet'); pore = m.attr('pore'); shine = m.attr('shine')
    fine = m.noise(.11, 4, .62); mid = m.noise(.45, 5, .65); dots = m.cell(.062); hole = m.ramp(dots, .008, .026, 1, 0)
    c = m.mix(m.ramp(fine, .30, .70), m.mix(1., col, (.80, .76, .73), 'MULTIPLY'), m.mix(1., col, (1.16, 1.15, 1.13), 'MULTIPLY'))
    c = m.mix(m.mul(m.ramp(mid, .56, .72), .16), c, t['red']); c = m.mix(m.mul(hole, m.mul(pore, .55)), c, t['crease'])
    hairs = m.ramp(m.cell(.075), .012, .030, 1, 0); c = m.mix(m.mul(hairs, m.mul(stub, .85)), c, tuple(v * .30 for v in t['beard']))
    c = m.mix(m.ramp(m.ao(1.2), .1, .75, .55, 0), c, t['crease'])
    r = m.add(t['rough'], m.mul(m.math('SUBTRACT', mid, .5), .28)); r = m.math('SUBTRACT', r, m.mul(shine, t['shine'])); r = m.math('SUBTRACT', r, m.mul(wet, .22)); r = m.add(r, m.mul(stub, .08))
    n = m.bump(m.cell(.17, 'DISTANCE_TO_EDGE'), .0075); n = m.bump(fine, .010, n); n = m.bump(m.mul(hole, m.add(.3, pore)), -.016, n); n = m.bump(m.mul(hairs, stub), .012, n)
    m.done(c, r, 0., n); return m.m
