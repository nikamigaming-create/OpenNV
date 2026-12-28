"""Painted steel and boxes with soft edges, as the water room has them."""
from desert_kit import *


def enamel(name, tone, worn=1., grime=.5):
    """Paint on steel: knocked off at the edges, rust creeping under it."""
    def build(t):
        mid = t.noise(38, 6, .68); big = t.noise(5, 4); fine = t.noise(300, 3); rim = t.rims(.007); edge = t.step(rim + (mid - .5) * .45 * worn, .035, .11); spot = t.step(mid * .8 + big * .2, .590, .615); gone = (edge + spot).clamp(); rust = t.step(gone * .6 + mid * .4 + rim * .8, .34, .72); dirt = (t.step(big, .44, .68) * .55 + t.step(fine * .5 + mid * .5, .50, .62) * .35) * grime
        c = t.mix(tone, tuple(k * .72 for k in tone), t.step(big, .35, .7)); c = t.mix(c, srgb('5b3219'), rust * .55); c = t.mix(c, t.mix(srgb('4a4743'), srgb('5e3319'), t.step(fine, .40, .62)), gone); c = t.mix(c, srgb('1d1710'), dirt * .8); t.done(t.times(c, .85 + fine * .3), (.44 + gone * .22 + dirt * .25 + (mid - .5) * .2).clamp(), gone * .55, mid * .0005 + fine * .00012 - gone * .0005)
    return surface(name, build)


def rboxed(size, mat, edge=.006):
    x, y, z = np.array(size) / 2; e = min(edge, min(size) * .3); v = [(sx * (x - (k != 0) * e), sy * (y - (k != 1) * e), sz * (z - (k != 2) * e)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1) for k in range(3)]; import bmesh; b = bmesh.new(); [b.verts.new(p) for p in v]; bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.dissolve_limit(b, angle_limit=.01, verts=b.verts, edges=b.edges); b.verts.ensure_lookup_table(); b.verts.index_update(); p = Part([tuple(w.co) for w in b.verts], [[w.index for w in f.verts] for f in b.faces], mat); b.free(); p.smooth = False; return p
