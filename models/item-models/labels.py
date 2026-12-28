"""Our own small drawings for plates and dials, made with the ordinary Python: white is the mark."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'work')
os.makedirs(W, exist_ok=True)
def font(size, bold=True):
    return ImageFont.truetype('C:/Windows/Fonts/' + ('bahnschrift.ttf'), size)
def new(w, h): i = Image.new('L', (w, h), 0); return i, ImageDraw.Draw(i)
def keep(i, name): np.save(os.path.join(W, name + '.npy'), np.asarray(i, np.float32) / 255); i.save(os.path.join(W, name + '.png'))
def mid(d, x, y, t, f): d.text((x, y), t, 255, f, anchor='mm')
# motor plate
i, d = new(900, 620)
d.rounded_rectangle((14, 14, 885, 605), 30, outline=255, width=6)
mid(d, 450, 80, 'ELECTRIC MOTOR', font(74))
d.line((40, 132, 860, 132), 255, 5)
rows = (('TYPE', 'M 14'), ('VOLTS', '110'), ('AMPS', '6.2'), ('R.P.M.', '1725'), ('H.P.', '1/3'), ('SER. NO.', '0089-4'))
for n, (a, b) in enumerate(rows):
    x, y = 48 + (n % 2) * 420, 160 + n // 2 * 118
    d.text((x, y), a, 255, font(32)); d.rectangle((x + 140, y - 4, x + 385, y + 78), outline=255, width=4); mid(d, x + 262, y + 38, b, font(54))
mid(d, 450, 545, 'OIL BEARINGS EVERY 500 HOURS', font(36))
keep(i, 'motor_plate')

# the card of the water chip: tracks (red), solder pads (green), white marks (blue); 60 dots a centimetre
from chip_plan import *
import random
K = 60
def card(name, wide, deep, pads, rounds, seed, marks):
    img = [Image.new('L', (int(wide * K), int(deep * K)), 0) for _ in range(3)]
    t, p, s = (ImageDraw.Draw(q) for q in img)
    at = lambda x, y: ((x + wide / 2) * K, (deep / 2 - y) * K)
    pick = random.Random(seed)
    def way(a, b, w):
        (x0, y0), (x1, y1) = a, b
        dx, dy = x1 - x0, y1 - y0
        k = min(abs(dx), abs(dy))
        mid = (x0 + (dx - k * (1 if dx > 0 else -1)), y0) if abs(dx) > abs(dy) else (x0, y0 + (dy - k * (1 if dy > 0 else -1)))
        t.line([at(*a), at(*mid), at(*b)], 255, int(w * K), joint='curve')
        for q in (a, mid, b): x, y = at(*q); r = w * K / 2; t.ellipse((x - r, y - r, x + r, y + r), 255)
    for (x, y), r in rounds:                                                   # rings of pins round each valve
        X, Y = at(x, y); q = (r + .35) * K
        t.ellipse((X - q, Y - q, X + q, Y + q), outline=255, width=int(.16 * K)); q = (r + .75) * K; s.ellipse((X - q, Y - q, X + q, Y + q), outline=255, width=4)
    # many more holes with tracks of their own, side by side like a comb
    extra = []
    while len(extra) < 95:
        q = (pick.uniform(-wide / 2 + .8, wide / 2 - .8), pick.uniform(-deep / 2 + 1.4, deep / 2 - .8)); q = (round(q[0] / .5) * .5, round(q[1] / .5) * .5)
        if all((q[0] - x) ** 2 + (q[1] - y) ** 2 > (r + .9) ** 2 for (x, y), r in rounds) and q not in extra: extra.append(q)
    for n in range(9):
        x, y, m, w, h = pick.uniform(-wide / 2 + 1, wide / 2 - 4), pick.uniform(-deep / 2 + 2, deep / 2 - 3), pick.randint(3, 6), pick.uniform(3, 7), pick.uniform(-5, 5)
        for k in range(m): way((x + k * .3, y), (x + w + k * .3, y + h - k * .3), .13)
    for q in extra: way(q, min((e for e in extra + pads if e != q), key=lambda e: (e[0] - q[0]) ** 2 + (e[1] - q[1]) ** 2 + pick.random() * 6), pick.choice((.10, .14)))
    for x, y in extra: X, Y = at(x, y); r = .15 * K; p.ellipse((X - r, Y - r, X + r, Y + r), 255)
    todo = list(pads) * 2
    pick.shuffle(todo)
    for a in todo:
        near = sorted(pads, key=lambda b: (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)[1:7]
        way(a, pick.choice(near), pick.choice((.12, .16, .22)))
    for n, x0 in enumerate(FINGERS if name == 'water_card' else ()):
        for i in range(9):
            x = x0 + .25 + i * .52
            way((x, -deep / 2 + .1), (x, -deep / 2 + .9 + .12 * ((i * 5) % 9)), .22)
            b = min(pads, key=lambda q: abs(q[0] - x) + abs(q[1] + deep / 2 - 2) * .6 + pick.random() * 2)
            way((x, -deep / 2 + .9 + .12 * ((i * 5) % 9)), b, .12)
    # a hatched ground along the edges
    for i in range(-40, 80):
        x = i * .5 * K; t.line((x, 0, x + 1.2 * K, 1.2 * K), 255, 5)
    t.rectangle((0, 0, img[0].width - 1, int(.32 * K)), 255)
    for x, y in pads:
        X, Y = at(x, y); r = .22 * K; p.ellipse((X - r, Y - r, X + r, Y + r), 255); r = .06 * K
    f = font(26)
    for x, y, words in marks:
        X, Y = at(x, y); s.text((X, Y), words, 255, f, anchor='mm')
    a = np.stack([np.asarray(q, np.float32) / 255 for q in img], -1)
    np.save(os.path.join(W, name + '.npy'), a)
    Image.fromarray((a * 255).astype(np.uint8)).save(os.path.join(W, name + '.png'))
pads = [q for r in RESISTORS for q in r]
for (x, y), turn in DISCS:
    import math
    c, q = math.cos(math.radians(turn)), math.sin(math.radians(turn)); pads += [(x + .28 * c, y + .28 * q), (x - .28 * c, y - .28 * q)]
for (x, y), turn in MICAS:
    c, q = math.cos(math.radians(turn)), math.sin(math.radians(turn)); pads += [(x + c, y + q), (x - c, y - q)]
marks = [(a[0] * .5 + b[0] * .5 + (0 if a[1] == b[1] else .0), max(a[1], b[1]) + .42, 'R%d' % (n + 1)) for n, (a, b) in enumerate(RESISTORS)]
marks += [(x, y - .75, 'C%d' % (n + 1)) for n, ((x, y), _) in enumerate(DISCS + MICAS)] + [(x, y - 2.75, 'V%d' % (n + 1)) for n, (x, y) in enumerate(VALVES.values())]
card('water_card', WIDE, DEEP, pads, [(q, 2.1 if k == 'big' else 1.4) for k, q in VALVES.items()], 5, marks)
# the badge: a drop in a ring, and words
i, d = new(1000, 340)
d.rounded_rectangle((10, 10, 989, 329), 34, outline=255, width=7)
d.ellipse((50, 50, 290, 290), outline=255, width=12)
d.pieslice((108, 130, 232, 254), 0, 360, 255); d.polygon(((170, 78), (222, 164), (118, 164)), 255)
d.text((330, 52), 'WATER CONTROL', 255, font(78)); d.text((330, 150), 'RECYCLING UNIT  MODEL 5', 255, font(42)); d.line((330, 218, 950, 218), 255, 4); d.text((330, 236), 'DO NOT OPEN UNDER LOAD', 255, font(40))
keep(i, 'water_badge')
