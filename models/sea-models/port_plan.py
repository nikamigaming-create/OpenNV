"""What the docking port's painter and its builder share: which plates lie where, and how the pictures are divided. Metres; x across,
y up, the middle of the port at 0, 0."""
import numpy as np

WIDE, HIGH = 9.1022, 6.                                                       # the piece of the ship's side
PLATE_DOTS = 225                                                              # dots a metre on the first picture, 2048 wide
RING_IN, RING_OUT, FOOT = 1.075, 1.33, 1.56                                   # the port: the hole of the ring, its rim, and its foot on the plating
KEYHOLE_DEEP = 1.25
RINGWALL, RAM = 6.0, 6.9                                                      # on the first picture, below the plates: where the port's outer wall and the ram begin
STRIPED = 2.6                                                                 # metres of the ram that carry warning stripes
RAM_R, RAM_LONG = .55, 7.
HEAD = .80                                                                    # how long the head is that goes into the keyhole
FACE_AT, RIM_AT = .34, .52                                                    # how far the disc and the ring stand out of the plating
SHEET = 5.12                                                                  # the second picture, 400 dots a metre; its fields: left, top, wide, high
FACE = (0., 0., 2.2, 2.2)                                                     # the disc
IRON = (2.25, 0., 2.87, 2.2)                                                  # bare iron of many small parts
RING = (0., 2.25, 5.12, .60)                                                  # half the way round the ring, across it from the hole to the rim
WALLS = (0., 2.90, 5.12, .66)                                                 # the walls of the keyhole
CLAW = (0., 3.60, 5.12, 1.5)                                                  # the flanks of the ram's head


def course_plan(seed=7):
    """Plates of very different sizes, set like the stones of a wall: left, bottom, wide, high, how far each stands out."""
    pick, plates, y = np.random.default_rng(seed), [], -HIGH / 2
    for high in (.62, 1.18, .74, .98, .56, 1.06, .86):
        x = -WIDE / 2
        while x < WIDE / 2 - .01:
            wide = pick.uniform(.7, 2.3)
            if WIDE / 2 - x - wide < .5:
                wide = WIDE / 2 - x
            if high > .9 and pick.random() < .4:
                cut = high * pick.uniform(.35, .65)
                plates += [(x, y, wide, cut), (x, y + cut, wide, high - cut)]
            else:
                plates.append((x, y, wide, high))
            x += wide
        y += high
    return [(*p, pick.uniform(.0, .055)) for p in plates]


def stud_plan(plates, seed=9):
    """Rivets: along the edges of the plates and in blocks of rows on them."""
    pick, out = np.random.default_rng(seed), []
    for i, (x, y, w, h, _) in enumerate(plates):
        if pick.random() < .75:
            out += [(x + t, y + h - .07, i) for t in np.arange(.08, w - .04, .13)]
        if pick.random() < .45:
            out += [(x + .07, y + t, i) for t in np.arange(.08, h - .12, .13)]
        for _ in range(int(w * h * 2.1 + pick.random() * 1.2)):
            cols, rows = pick.integers(3, 7), pick.integers(2, 4)
            if cols * .115 < w - .3 and rows * .16 < h - .28:
                a, b = x + pick.uniform(.14, w - cols * .115 - .06), y + pick.uniform(.10, h - rows * .16 - .12)
                out += [(a + p * .115, b + q * .16, i) for p in range(cols) for q in range(rows) if pick.random() < .94]
    kept = []
    for q in out:
        if np.hypot(q[0], q[1]) > FOOT + .16 and all((q[0] - k[0]) ** 2 + (q[1] - k[1]) ** 2 > .0072 for k in kept):
            kept.append(q)
    return kept


def keyhole(theta):
    """How far the keyhole reaches in a direction: three arms with blunt, slightly crooked ends and hollow flanks between them."""
    loop = keyhole_loop()
    out = np.empty_like(np.atleast_1d(theta), float)
    a, b = loop, np.roll(loop, -1, 0)
    for i, t in enumerate(np.atleast_1d(theta)):
        way = np.array([np.cos(t), np.sin(t)])
        e = b - a
        whole = way[0] * e[:, 1] - way[1] * e[:, 0]
        r = (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(np.abs(whole) < 1e-12, 1e-12, whole)
        u = (a[:, 0] * way[1] - a[:, 1] * way[0]) / np.where(np.abs(whole) < 1e-12, 1e-12, whole)
        hit = (r > 0) & (u > -1e-9) & (u < 1 + 1e-9)
        out[i] = r[hit].min()
    return out


def keyhole_loop(grow=0.):
    """The outline of the keyhole, counter-clockwise."""
    points = []
    for k in range(3):
        turn = np.radians(90 + 120 * k)
        c, s = np.cos(turn), np.sin(turn)
        arm = [(.93, -.150), (.955, .110), (.86, .200), (.60, .225), (.42, .285), (.325, .40)]                                # out along the arm, and to its left
        for u, v in arm:
            points.append((u * c - v * s, u * s + v * c))
    p = np.array(points)
    return p * (1 + grow / np.linalg.norm(p, axis=1, keepdims=True)) if grow else p
