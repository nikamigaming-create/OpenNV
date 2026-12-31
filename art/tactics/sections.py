"""Things so large that Fallout Tactics painted them in sections. We build each one whole and cut it along the same lines."""
import math

from mathutils import Vector, noise

from scenery import model
from shapes import Shape

FAR = 999
_wholes = {}


def whole(build, *given):
    """The finished thing, built once for all of its sections, with the shade that its other sections throw on each."""
    if (build, given) not in _wholes:
        shape = Shape(sum(map(ord, build.__name__)))
        build(shape, *given)
        shape.sky = shape.open_sky()
        _wholes[build, given] = shape
    return _wholes[build, given]


def section(s, build, given, low, high):
    """What lies in one box of the whole thing. It stands on the middle of the floor of that box."""
    entire = whole(build, *given)
    s.points, s.faces, s.sky = list(entire.points), list(entire.faces), list(entire.sky)
    s.cut(low, high)
    s.foot = tuple((a + b) / 2 for a, b in zip(low[:2], high[:2])) + (low[2],)


def lengthwise(build, given, wide, cuts, axis=1):
    """Registers the sections of something long: the name of each with where it starts and ends."""
    for name, start, end in cuts:
        # Only the ends that meet another section are cut. Buffers and rails reach over the others.
        first, last = min(cut[1] for cut in cuts), max(cut[2] for cut in cuts)

        def make(s, start=start, end=end):
            low, high = [-FAR] * 3, [FAR] * 3
            low[axis], high[axis] = start if start > first else -FAR, end if end < last else FAR
            section(s, build, given, low, high)
            foot = [wide / 2] * 2
            foot[axis] = (start + end) / 2
            s.foot = (*foot, 0)
        model((name,))(make)


def ragged(size, share, seed):
    """A rule for blotches of about this size with a broken edge: above 0 inside them. A larger share leaves fewer."""
    away = Vector((seed * 7.3, seed * 3.1, seed))
    return lambda p: noise.noise(p / size + away) * .75 + noise.noise(p / size * 3.1 + away) * .35 + noise.noise(p / size * 8 + away) * .12 - share


def _split(corners, rule):
    """The parts of a face below and above 0 of a rule, and the line where they meet. A corner is a place with its spot on the picture."""
    values = [rule(p) for p, _ in corners]
    if min(values) >= 0 or max(values) < 0:
        return (corners, [], []) if max(values) < 0 else ([], corners, [])
    below, above, line = [], [], []
    for at, (p, uv) in enumerate(corners):
        after = (at + 1) % len(corners)
        (below if values[at] < 0 else above).append((p, uv))
        if (values[at] < 0) != (values[after] < 0):
            q, other = corners[after]
            t = values[at] / (values[at] - values[after])
            cut = (p.lerp(q, t), tuple(a + (b - a) * t for a, b in zip(uv, other)))
            below.append(cut)
            above.append(cut)
            line.append(cut[0])
    return below, above, line


PATCH = .7


def _finely(corners, rules):
    """The face in small squares when a rule runs through it, or its blotches would have straight edges. Otherwise the face itself."""
    (a, b, c, d) = corners
    many = [max(1, round(max((q[0] - p[0]).length for p, q in pair) / PATCH)) for pair in (((a, b), (d, c)), ((a, d), (b, c)))]
    if max(many) == 1:
        return [corners]

    def at(i, j):
        u, v = i / many[0], j / many[1]
        return (a[0].lerp(b[0], u).lerp(d[0].lerp(c[0], u), v),
                tuple((ka + (kb - ka) * u) * (1 - v) + (kd + (kc - kd) * u) * v for ka, kb, kc, kd in zip(a[1], b[1], c[1], d[1])))
    grid = [[at(i, j) for i in range(many[0] + 1)] for j in range(many[1] + 1)]
    if all(len({rule(p) < 0 for row in grid for p, _ in row}) == 1 for rule in rules):
        return [corners]
    return [[grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]] for j in range(many[1]) for i in range(many[0])]


def _looks_in(rings):
    """Whether the skin over these outlines would face its own inside."""
    out = 0
    for one, two in zip(rings, rings[1:]):
        middle = (sum(one, Vector()) + sum(two, Vector())) / (len(one) * 2)
        for p, a in enumerate(one):
            b = one[(p + 1) % len(one)]
            out += (b - a).cross(two[p] - a).dot((a + b) / 2 - middle)
    return out < 0


def loft(s, rings, stuff, smooth=True, caps=True, gone=None, stain=None, edge=None, inward=False):
    """A skin over outlines that follow each other. The stuff is one name or a rule: which ring, which point of it. No stuff leaves a hole.

    Gone is a rule that leaves ragged holes where it is above 0. A stain is another stuff with such a rule. An edge is how thick the
    skin shows at its holes, and of what stuff. It looks outward, whichever way round the outlines run, for its shade is what it looks at."""
    rings = [[Vector(p) for p in ring] for ring in rings]
    turned_over = _looks_in(rings) != inward

    def face(corners, name, uv, smooth):
        s.face(corners[::-1] if turned_over else corners, name, uv[::-1] if turned_over else uv, smooth)
    firsts, sides, run = [s.add(ring) for ring in rings], len(rings[0]), 0
    middles = [sum(ring, Vector()) / sides for ring in rings]
    # Parts of a face share their corners, or its roundness would break along every stain.
    shared = {tuple(round(v, 4) for v in p): first + at for first, ring in zip(firsts, rings) for at, p in enumerate(ring)}

    def corner(p):
        key = tuple(round(v, 4) for v in p)
        if key not in shared:
            shared[key] = s.add([p])
        return shared[key]
    for r, (one, two) in enumerate(zip(rings, rings[1:])):
        far, round_ = sum((b - a).length for a, b in zip(one, two)) / sides * .25, 0
        for p in range(sides):
            q = (p + 1) % sides
            wide = max((one[q] - one[p]).length, (two[q] - two[p]).length) * .25
            made = stuff(r, p) if callable(stuff) else stuff
            uv = [(run, round_), (run, round_ + wide), (run + far, round_ + wide), (run + far, round_)]
            round_ += wide
            if not made:
                continue
            whole = list(zip((one[p], one[q], two[q], two[p]), uv))
            squares = _finely(whole, [rule for rule in (gone, stain and stain[1]) if rule])
            parts = [(square, made) for square in squares]
            if gone:
                parts = []
                for square in squares:
                    left, _, line = _split(square, gone)
                    parts.append((left, made))
                    if edge and len(line) == 2:
                        thick, name = edge
                        rim = line + [c + (middles[r] - c).normalized() * thick for c in reversed(line)]
                        first = s.add(rim)
                        s.face([first, first + 1, first + 2, first + 3], name)
                        s.face([first + 3, first + 2, first + 1, first], name)
            if stain:
                name, rule = stain
                parts = [half for part, own in parts if part for clean, foul, _ in [_split(part, rule)] for half in ((clean, own), (foul, name))]
            for part, own in parts:
                if part is whole:
                    face((firsts[r] + p, firsts[r] + q, firsts[r + 1] + q, firsts[r + 1] + p), own, uv, smooth)
                elif len(part) > 2:
                    face([corner(c) for c, _ in part], own, [spot for _, spot in part], smooth)
        run += far
    if caps:
        for ring, order in ((0, range(sides)[::-1]), (-1, range(sides))):
            face([firsts[ring] + p for p in order], stuff(len(rings) - 2 if ring else 0, 0) if callable(stuff) else stuff, [(rings[ring][p].x * .25, rings[ring][p].z * .25) for p in order], False)


def lined(s, rings, stuff, lining, thick=.25, caps=False, gone=None, stain=None):
    """The same skin with a lining, for what is seen from inside through its holes."""
    loft(s, rings, stuff, True, caps, gone, stain)
    inner = []
    for ring in rings:
        ring = [Vector(p) for p in ring]
        middle = sum(ring, Vector()) / len(ring)
        inner.append([p + (middle - p).normalized() * thick for p in reversed(ring)])
    many = len(rings[0])
    loft(s, inner, lambda r, p: lining if (stuff(r, (many - 2 - p) % many) if callable(stuff) else stuff) else None, True, False, gone, inward=True)


def rag(s, grid, stuff, gone, thick=.08):
    """A torn sheet over a grid of points, seen from both sides."""
    grid = [[Vector(p) for p in row] for row in grid]
    for r in range(len(grid) - 1):
        for c in range(len(grid[0]) - 1):
            corners = [grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]]
            out = (corners[1] - corners[0]).cross(corners[3] - corners[0]).normalized() * thick / 2
            uv = [(p.y * .25, (p.x + p.z) * .25) for p in corners]
            left, _, _ = _split(list(zip(corners, uv)), gone)
            if len(left) > 2:
                for way in (1, -1):
                    first = s.add(p + out * way for p, _ in left)
                    order = range(len(left)) if way > 0 else reversed(range(len(left)))
                    s.face([first + i for i in order], stuff, [spot for _, spot in (left if way > 0 else left[::-1])])


def oval(y, middle, half, high, sides=20, square=1.0, start=0.0):
    """An upright outline at this place along Y, seen from the front. Square below 1 makes it boxier."""
    out = []
    for at in range(sides):
        angle = start + math.tau * at / sides
        across, up = math.cos(angle), math.sin(angle)
        out.append((middle[0] + math.copysign(abs(across) ** square, across) * half, y, middle[1] + math.copysign(abs(up) ** square, up) * high))
    return out


def pierced(s, corner, along, up, long, high, thick, holes, stuff):
    """A plate with real openings: each is where it starts and ends along and up."""
    corner, along, up = Vector(corner), Vector(along), Vector(up)
    out = along.cross(up)
    across = sorted({0, long, *(h[0] for h in holes), *(h[1] for h in holes)})
    for start, end in zip(across, across[1:]):
        middle = (start + end) / 2
        cuts = sorted((h[2], h[3]) for h in holes if h[0] < middle < h[1])
        at = 0
        for low, top in (*cuts, (high, high)):
            if low > at:
                size = along * (end - start) + up * (low - at) + out * thick
                s.box(corner + along * middle + up * (at + low) / 2, [abs(v) for v in size], stuff)
            at = max(at, top)


def recast(s, place):
    """Puts every point somewhere else: lays a thing on its side, sinks or bends it. The rule must not mirror it."""
    s.points = [Vector(place(p)) for p in s.points]
