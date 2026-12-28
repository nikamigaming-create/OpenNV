"""The two signs as finished models. Dead parts are lit by the room; living ones shine by themselves; one letter fails for ever."""
import numpy as np
from build import *
import pictures
M = 70.
def failing(seconds=11.):
    """Neon that will not stay on: while it is out it hides inside the cabinet (the same kind of keys the trucks drive on)."""
    out = [(0, 0), (1.9, 1), (2.0, 0), (2.06, 1), (2.22, 0), (4.6, 1), (4.66, 0), (4.72, 1), (4.80, 0), (4.86, 1), (6.4, 0), (6.45, 1), (6.55, 0), (8.9, 1), (9.02, 0), (9.08, 1), (9.7, 0), (seconds, 0)]; t, on = [], []
    for i, (a, off) in enumerate(out):
        if i: t.append(a - .004); on.append(out[i - 1][1])
        t.append(a); on.append(off)
    return np.maximum(np.array(t), 0), np.array(on, float)
def strokes(t, v):
    """Which connected piece each point belongs to. Points in the same place count as one, also where the picture has a seam."""
    same = np.unique(v.round(4), axis=0, return_inverse=True)[1].reshape(-1); f = same[t]; low = np.arange(same.max() + 1)
    while True:
        new = low.copy(); least = low[f].min(1)
        for k in range(3): np.minimum.at(new, f[:, k], least)
        if (new == low).all(): return np.unique(low[same], return_inverse=True)[1].reshape(-1)
        low = new[new]
def tube(line, r, seg=8):
    """A bent glass tube through close points."""
    d = np.gradient(line, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; u = np.array((0, 1., 0)) - d * d[:, 1:2]; u /= np.linalg.norm(u, axis=1)[:, None]; w = np.cross(d, u); a = np.arange(seg) * 2 * np.pi / seg
    n = u[:, None] * np.cos(a)[None, :, None] + w[:, None] * np.sin(a)[None, :, None]; k = len(line); i, j = np.meshgrid(np.arange(k - 1), np.arange(seg), indexing='ij'); p, q = i * seg + j, i * seg + (j + 1) % seg
    return (line[:, None] + n * r).reshape(-1, 3), n.reshape(-1, 3), np.concatenate([np.stack([p, q, q + seg], -1).reshape(-1, 3), np.stack([p, q + seg, p + seg], -1).reshape(-1, 3)])
def neon(rows, t, lamp):
    """The hand-written line again, readable across the room: a tube that is nearly white in the middle, and its red light close behind it. Also gives what is left of the old lamps."""
    from neon import script
    v = rows[:, :3] / M; part = strokes(t, v); size = np.bincount(part); long_ = np.array([np.ptp(v[part == k], axis=0)[[0, 2]].max() for k in range(len(size))]); old = long_[part] > .09
    lines, _ = script('by Filthy Casuals'); every_ = np.vstack(lines); lo, hi = every_.min(0), every_.max(0); a, b = v[old].min(0) + .0125, v[old].max(0) - .0125; middle = v[old][:, 1].mean(); out = []
    for r, back, colour in ((.017, -.020, (1., .74, .62)), (.031, .012, (1., .07, .02))):
        vs, ns, ts, n = [], [], [], 0
        for line in lines:
            line = np.c_[a[0] + (line[:, 0] - lo[0]) / (hi[0] - lo[0]) * (b[0] - a[0]), np.full(len(line), middle + back), a[2] + (line[:, 1] - lo[1]) / (hi[1] - lo[1]) * (b[2] - a[2])]; x, y, z = tube(line, r); vs.append(x); ns.append(y); ts.append(z + n); n += len(x)
        vs = np.vstack(vs) * M; out.append(lamp(np.c_[vs, np.vstack(ns), np.zeros((n, 2))], np.vstack(ts), colour=np.tile(colour, (n, 1))))
    keep = ~old[t[:, 0]]; print('neon', len(lines), 'strokes; old points', int(old.sum()), 'of', len(old), 'from', a.round(2), 'to', b.round(2)); return out, t[keep]
def write_(what, d, lit, lamp, baked, write, S):
    ART = HERE / 'mod/textures' / FOLDER; lamps = [k[:-2] for k in d.files if k.endswith('|t') and k[:-2] in ('glow', 'fail', 'fail2')]
    import sys
    if 'pictures' in sys.argv:
        size = baked((what,))
        for g in lamps: a = np.load(HERE / f'out/bake/{g}_{what}_d.npy'); size += pictures.colour(a, ART / f'{what}_{g}_d.dds')
        print('pictures', size >> 20, 'MB', flush=True)
    from __main__ import metals; dark = metals(d, what)[2]
    if what == 'plates':                                                    # one picture for all four, each a model of its own
        rows, t = d['plates|v'], d['plates|t']; which = np.rint((rows[:, 2][t].mean(1) / M - .2) / .62).astype(int)
        for k, name in enumerate(('Kennel', 'Crew', 'Garage', 'Workshop')): m = lit(rows, t, 'plates', only=which == k, dark=dark); m.v = m.v - (0, 0, k * .62 * M); write('Plate' + name, [Piece([m])], [S(-.90, -.09, 0, .90, 0, .40)])
        return
    parts = [Piece([lit(d[what + '|v'], d[what + '|t'], what, dark=dark)])]
    for g in lamps:
        m = lamp(d[g + '|v'], d[g + '|t'], f'{what}_{g}_d')
        if what == 'sign' and g == 'glow':
            tubes, left = neon(d[g + '|v'], d[g + '|t'], lamp); use, back_ = np.unique(left, return_inverse=True); parts.append(Piece([lamp(d[g + '|v'][use], back_.reshape(-1, 3), f'{what}_{g}_d'), *tubes], bright=True)); continue
        if g == 'glow': parts.append(Piece([m], bright=True)); continue
        t, off = failing(); t = t if g == 'fail' else t; way = np.zeros((len(t), 3)); way[:, 1] = off * (1 if g == 'fail' else -1) * .16 * M; parts.append(Piece([m], bright=True, path=(t, way, np.tile((1., 0, 0, 0), (len(t), 1)))))
    if what == 'sign': write('Sign', parts, [S(-2.15, -.45, -.05, 2.15, 0, 1.80)])
    else: write('RoadSign', parts, [S(-1.05, -.70, 0, 1.05, .70, .35), S(-.68, -.5, .35, .68, .5, .58), S(-.2, -.2, .55, .2, .2, 10.2), S(-1.35, -1.05, 0, -.30, -.55, .95), S(-1.7, -.28, 4.3, 1.55, .28, 6.15), S(-2.8, -.28, 6.35, 2.85, .28, 9.1)])
