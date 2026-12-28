"""The plate on the hero's left shoulder. It hangs from the strap of film_walk_gear.py, so it has none of its own.

    blender -b -P film_shoulder_pad.py

Origin on top of the shoulder, the arm at +X, the wearer looking along -Y here (+Z in the game).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desert_kit import *


def pad():
    plate = metal('pad_steel', srgb('8d8c86'), srgb('4a3222'), .42, 2.2, .75); felt = plain('felt', (srgb('4b3c2a'), srgb('2a2016')), .95, grain=300, relief=.001); brass = metal('brass', srgb('a8874c'), srgb('4a3a22'), .32, .7, .6); low, high = [], []
    A, C, D = .116, .098, .092
    def form(u, w, off=0., fine=False):
        """u runs from the neck (-1) to the arm (1), w from the front (-1) to the back (1)."""
        phi = np.radians(28 + 72 * u - 6 * u * w ** 2); psi = np.radians(74 * w * (1 - .16 * np.maximum(u, 0) ** 3 - .24 * np.maximum(-u, 0) ** 2)); flare = .012 * np.maximum(u - .72, 0) / .28; n = np.stack([np.sin(phi) * np.cos(psi), np.sin(psi), np.cos(phi) * np.cos(psi)], 1); p = n * np.array([A, C, D]) - np.array([0, 0, D]); p[:, 0] += flare
        d = .0036 * np.exp(-((u - .66) / .035) ** 2) + .0030 * np.exp(-((np.abs(w) - .80) / .05) ** 2) * (u < .6) + .0055 * np.exp(-(w / .075) ** 2) * step(-.75, -.6, u) * step(.58, .45, u) - .0036 * np.exp(-(((u - .15) / .16) ** 2 + ((w + .42) / .15) ** 2)) - .0026 * np.exp(-(((u + .3) / .12) ** 2 + ((w - .45) / .2) ** 2))
        if fine: d = d + .0006 * noise(p * 60, 3) - .0011 * np.clip(noise(p * 95, 6) - .45, 0, 1) - .0010 * np.exp(-((w - .55 * u - .2) / .008) ** 2) * (np.abs(u - .1) < .32) - .0008 * np.exp(-((w + .9 * u + .1) / .006) ** 2) * (np.abs(u + .1) < .2)
        return p + n * (d + off)[:, None]
    def skin(nu, nw, off, mat, fine, flip=False):
        u, w = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(-1, 1, nw), indexing='ij'); v = form(u.ravel(), w.ravel(), off, fine); f = grid_faces(nu, nw); out_ = np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 3]] - v[f[0, 0]]) @ (v[f[0, 0]] - np.array([0, 0, -D])); f = f[:, ::-1] if (out_ < 0) != flip else f; return Part(v, f, mat)
    low += [skin(29, 25, 0., plate, False), skin(9, 9, -.0042, felt, False, True)]; high += [skin(290, 250, 0., plate, True), low[1]]
    k = np.linspace(-1, 1, 15)[:-1]; o = np.ones(14); ring = form(np.r_[k, o, -k, -o], np.r_[-o, k, o, -k], -.0012); edge = tube(np.r_[ring, ring[:1]], .0031, 6, plate, caps=False); low.append(edge); high.append(edge)
    def rivet(u, w, k=1.): a = form(np.array([u]), np.array([w]))[0]; b = form(np.array([u]), np.array([w]), .01)[0]; n = b - a; n /= length(n); e = np.cross(n, (.3, .9, .2)); e /= length(e); q = lathe([(.0052, -.0008), (.0048, .0012), (.0030, .0024), (.001, .0028)], 9, brass).move(a, np.stack([e, np.cross(n, e), n], 1), k); low.append(q); high.append(q)
    for u, w in ((-.60, -.89), (-.28, -.88), (-.08, -.88), (-.60, .89), (-.28, .88), (-.08, .88), (.80, -.45), (.80, 0), (.80, .45)): rivet(u, w)
    return low, high


bpy.ops.wm.read_factory_settings(use_empty=True); low, high = pad(); high = spread(low, high); o, fine = together('shoulder_pad', low), together('high', high)
unwrap(o, 62, .004); bake(o, 'shoulder_pad', 1024, [fine], .0056, two_sided=True, apart=True); export('film_shoulder_pad', [o], 92)
