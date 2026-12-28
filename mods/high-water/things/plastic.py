"""The plastic flamingo on the hotel's roof: blown in two halves long ago, faded on its sunny side, on two wire legs.

It looks along +Y and stands at z = 0. Metres.
"""
import numpy as np

from kit.building import Build, lattice

# The outline in the middle of the bird, from the tip of the tail over the back into the neck and down to the bill:
# (y, z, half height, half width) at each place.
BODY = np.array([(-.345, .600, .006, .010), (-.315, .606, .022, .024), (-.25, .612, .046, .042), (-.16, .612, .074, .066), (-.06, .606, .092, .084), (.03, .604, .090, .080), (.10, .618, .070, .058),
                 (.150, .652, .048, .036), (.176, .706, .031, .024), (.174, .770, .023, .019), (.146, .828, .020, .0165), (.126, .884, .0185, .0155), (.140, .936, .019, .016), (.180, .968, .024, .020),
                 (.224, .966, .027, .022), (.256, .946, .021, .017)])
BILL = np.array([(.250, .949, .0195, .0165), (.284, .926, .0165, .0135), (.304, .896, .0125, .0105), (.308, .868, .0055, .005)])
AROUND = 88


def spline(rows, near=.011, fine=.0055):
    """More places between the given ones, on a smooth way (Catmull-Rom): close together where the wing is pressed in."""
    p = np.vstack([2 * rows[0] - rows[1], rows, 2 * rows[-1] - rows[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        times = max(3, round(np.hypot(*(c - b)[:2]) / (fine if -.27 < b[0] < .09 and b[1] < .63 else near)))
        for t in np.arange(times) / times: out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array([*out, rows[-1]])


def moulded(b, material, rows, relief=None, ends=(True, True)):
    """A hollow piece of plastic along a line, higher than wide, with the ridge where its halves were welded together."""
    rows = spline(rows)
    way = np.gradient(rows[:, :2], axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    angle = np.linspace(0, 2 * np.pi, AROUND + 1)
    seam = np.exp(-(np.abs(np.sin(angle)) / .07) ** 2) * .0016                       # above and below, where sin is 0
    up = np.stack([np.zeros(len(rows)), -way[:, 1], way[:, 0]], 1)
    x = (rows[:, 3:4] + seam) * np.sin(angle)
    grid = np.stack([x, np.zeros_like(x), np.zeros_like(x)], -1) + np.r_['-1,2', np.zeros((len(rows), 1)), rows[:, :2]][:, None] + up[:, None] * ((rows[:, 2:3] + seam) * np.cos(angle))[..., None]
    if relief is not None: grid += relief(rows, grid, angle)
    n = np.cross(np.gradient(grid, axis=0), np.gradient(grid, axis=1))
    n[:, 0] = n[:, -1] = n[:, 0] + n[:, -1]
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    out = grid - grid[:, :-1].mean(1, keepdims=True)
    faces = lattice(*grid.shape[:2])
    if (n * out).sum() < 0: n = -n
    else: faces = faces[:, ::-1]
    p = grid.reshape(-1, 3)
    if ((np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]])) * n.reshape(-1, 3)[faces[:, 0]]).sum() < 0: faces = faces[:, ::-1]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rows[:, :2], axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(angle[None] / (2 * np.pi) * .5, along[:, None]), -1) / .5
    b.points(material, p, n.reshape(-1, 3), uv.reshape(-1, 2), faces, (.72 + .28 * np.clip(n[..., 2] + .8, 0, 1)).reshape(-1))
    for end, inner, wanted in zip((0, -1), (1, -2), ends):                           # the lids look away from the bird
        ring = grid[end, :-1]
        away = np.cross(ring[AROUND // 4] - ring[0], ring[AROUND // 2] - ring[0]) @ (ring.mean(0) - grid[inner, :-1].mean(0))
        if wanted: b.faces(material, ring if away > 0 else ring[::-1], .9)


def feathers(rows, grid, angle):
    """The wing that is pressed into each side: a raised edge and three rows of scallops."""
    y, z, side = grid[..., 1], grid[..., 2], np.abs(np.sin(angle))
    along, down = (.075 - y) / .33, (.655 - z) / .105
    points = .13 * np.abs(np.sin((along * 6.5 + .5 * down) * np.pi)) ** .6                # each feather ends in a round point
    room = np.minimum(np.minimum(along, 1 - along) * .33, np.minimum(down + .1, .92 + points - .62 * along - down) * .105)
    inside = np.clip(room / .009, 0, 1)
    ribs = np.abs(np.sin((along * 6.5 + .5 * down) * np.pi)) ** .35 * np.clip((down - .25) * 5, 0, 1)
    height = inside * (.0095 + .0060 * ribs) * side * (np.abs(grid[..., 0]) > .02)
    return np.stack([np.sign(grid[..., 0]) * height, np.zeros_like(height), np.zeros_like(height)], -1)


def flamingo():
    b = Build(7)
    moulded(b, 'plastic', BODY, feathers)
    moulded(b, 'yolk', BILL[:3], ends=(True, False)), moulded(b, 'rubber', np.vstack([BILL[1] * (1, 1, 0, 0) + (.012, -.018, .0148, .0123), BILL[2:]]))
    for s in (-1, 1):                                                                  # eyes were stamped on, a little crooked
        at = np.array((s * .0205, .216, .975 + .002 * s))
        b.turned('cream', [(.0085, 0), (.0075, .002), (0, .0026)], at, np.array([[0, 0, s], [0, 1, 0], [-s, 0, 0]], float), 14)
        b.turned('rubber', [(.0045, .0022), (.0035, .0036), (0, .004)], at + (0, .001, 0), np.array([[0, 0, s], [0, 1, 0], [-s, 0, 0]], float), 12)
        lean = .012 * s
        b.rod('rust', [(s * .032, -.03, .56), (s * .034 + lean, -.026, .30), (s * .036 + lean, -.03, .0)], .0042, 8)
    b.turned('concrete', [(0, 0), (.13, 0), (.13, .035), (.115, .05), (0, .052)], sides=22)                                  # somebody has poured it a foot
    return b
