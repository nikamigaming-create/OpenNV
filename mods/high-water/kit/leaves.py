"""Pictures of what grows: sprays, moss, blades and floating leaves, drawn leaf by leaf, with holes between them.

Each is a square picture for flat cards. Its fourth channel says where there is a leaf.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .painting import save

SIZE, FINER = 1024, 2                     # pixels across, and how much larger it is drawn


class Card:
    """A picture on which x runs from left to right and y from the bottom to the top, both 0 to 1."""

    def __init__(self, ground, seed):
        self.many, self.chance = SIZE * FINER, np.random.default_rng(seed)
        self.tone, self.mask = Image.new('RGB', (self.many,) * 2, self.shade(ground)), Image.new('L', (self.many,) * 2)
        self.pens = ImageDraw.Draw(self.tone), ImageDraw.Draw(self.mask)

    @staticmethod
    def shade(colour): return tuple(int(255 * np.clip(c, 0, 1)) for c in colour)

    def leaf(self, line, wide, colour, rib=0.):
        """A leaf along a line, thickest a third of the way and ending in a point. ``rib``: how much lighter its middle is."""
        line = np.asarray(line, float)
        along = np.linspace(0, 1, len(line))
        way = np.gradient(line, axis=0)
        side = np.c_[-way[:, 1], way[:, 0]] / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
        half = (wide / 2 * np.clip(np.minimum(along * 6 + .35, (1 - along) * 1.6), 0, 1))[:, None]
        self.patch(np.r_[line + side * half, (line - side * half)[::-1]], colour)
        if rib: self.patch(np.r_[line + side * half * .22, (line - side * half * .22)[::-1]], np.asarray(colour) * (1 + rib))

    def patch(self, corners, colour):
        spots = [(x * self.many, (1 - y) * self.many) for x, y in corners]
        self.pens[0].polygon(spots, fill=self.shade(colour)), self.pens[1].polygon(spots, fill=255)

    def done(self):
        """Colour runs out under the holes, so that no dark edge shows from far away."""
        small = lambda image: image.resize((SIZE,) * 2, Image.BOX)
        tone, mask = np.float32(small(self.tone)), np.float32(small(self.mask)) / 255
        known, total = mask.copy(), tone * mask[..., None]
        for reach in (3, 9, 27, 81):
            blur = lambda a: np.float32(Image.fromarray(np.uint8(np.clip(a, 0, 255))).filter(ImageFilter.GaussianBlur(reach)))
            near, spread = blur(known * 255) / 255, np.dstack([blur(total[..., k]) for k in range(3)])
            fill = (known < .02) & (near > .004)
            total[fill], known[fill] = (spread[fill] / near[fill][:, None]), 1.
        rest = known < .02
        total[rest], known[rest] = tone[rest], 1.
        return np.dstack([np.uint8(np.clip(total / known[..., None], 0, 255)), np.uint8(mask * 255)])


def bent(start, way, long, bend, steps=9):
    """A line that turns a little on its way. Angles in degrees, 90 is up."""
    angle = np.radians(way + bend * np.linspace(0, 1, steps))
    return np.asarray(start) + np.r_[[(0, 0)], np.cumsum(np.c_[np.cos(angle), np.sin(angle)][:-1] * long / (steps - 1), 0)]


def mixed(a, b, t): return np.asarray(a) * (1 - t) + np.asarray(b) * t


def needles():
    """A spray of cypress: a twig with feathers on both sides. Some have turned to rust."""
    card, green, rust, wood = Card((.16, .20, .09), 5), (.17, .25, .09), (.36, .19, .07), (.13, .10, .07)
    def feather(start, way, long, old):
        spine = bent(start, way, long, card.chance.uniform(-22, 22))
        for k in range(1, 9):
            for side in (-1, 1):
                for part in np.linspace(0, .9, 3):
                    at = spine[k - 1] + (spine[k] - spine[k - 1]) * part
                    colour = mixed(green, rust, np.clip(old + card.chance.normal(0, .12), 0, 1)) * card.chance.uniform(.7, 1.35)
                    card.leaf(bent(at, way + side * card.chance.uniform(42, 66), .042 * (1 - .06 * k) * card.chance.uniform(.8, 1.15), -side * 12, 4), .0065, colour)
        card.leaf(spine, .005, np.asarray(wood) * 1.3)
    main = bent((.5, 0), 90, .86, card.chance.uniform(-14, 14), 15)
    for k in range(1, 15):
        for side in (-1, 1):
            long = .40 * np.sin(np.pi * (k + 1.5) / 16.5) * card.chance.uniform(.75, 1.1)
            twig = bent(main[k], 90 + side * card.chance.uniform(38, 62), long, side * card.chance.uniform(-30, 8))
            for n in (1, 2, 4, 6, 8):
                for turn in (-1, 1): feather(twig[n], 90 + side * 50 + turn * card.chance.uniform(20, 45), .13 * card.chance.uniform(.7, 1.1), card.chance.beta(.6, 1.7))
            card.leaf(twig, .008, wood)
    card.leaf(main, .014, wood)
    return card.done()


def beard():
    """Spanish moss: threads that hang down in tangled tufts, each tuft ending at another height."""
    card, pale, dark = Card((.25, .27, .21), 6), (.42, .45, .36), (.15, .17, .13)
    for tuft in range(34):
        x, long = card.chance.uniform(.05, .95), card.chance.beta(1.6, 1.9) * .92 + .06
        for thread in range(26):
            line = bent((x + card.chance.normal(0, .024), 1 - card.chance.uniform(0, .04)), -90 + card.chance.normal(0, 5), long * card.chance.uniform(.45, 1.), 0, 26)
            line[:, 0] += np.cumsum(card.chance.normal(0, .0028, 26)) + .006 * np.sin(np.linspace(0, card.chance.uniform(6, 22), 26) + card.chance.uniform(0, 6))
            line[:, 0] = x + (line[:, 0] - x) * np.linspace(1.15, .45, 26)
            card.leaf(np.clip(line, .004, .999), .0042, mixed(dark, pale, card.chance.uniform(0, 1)))
            for k in range(2, 25, 2): card.leaf(bent(np.clip(line[k], .01, .99), -90 + card.chance.choice((-1, 1)) * card.chance.uniform(20, 70), .016, 30, 4), .0028, mixed(dark, pale, card.chance.uniform(.2, 1)))
    return card.done()


def blades():
    """Sawgrass: stiff blades with a light rib. The old ones are straw, and some are broken."""
    card, green, straw, brown = Card((.20, .22, .10), 7), (.20, .27, .10), (.50, .42, .22), (.25, .17, .09)
    for n in range(120):
        old = card.chance.beta(.55, 1.2) * (1 - n / 190)
        x, long = np.clip(card.chance.normal(.5, .17), .06, .94), card.chance.uniform(.45, .97) * (1 - .25 * old)
        lean = (x - .5) * 55 + card.chance.normal(0, 7)
        line = bent((x, 0), 90 - lean * .5, long, -lean * card.chance.uniform(.4, 1.3), 18)
        if card.chance.random() < .22:                                     # broken: the end hangs
            at = card.chance.integers(9, 15)
            line[at:] = line[at] + (line[at:] - line[at]) @ np.array(((.5, -.87), (.87, .5)) if lean > 0 else ((.5, .87), (-.87, .5)))
        colour = mixed(mixed(green, straw, old), brown, card.chance.beta(.4, 3)) * card.chance.uniform(.65, 1.2)
        card.leaf(np.clip(line, .003, .997), .0135 * card.chance.uniform(.6, 1.1), colour, .28)
    return card.done()


def pads():
    """Four quarters: three lily leaves from above, and a white flower that has gone brown."""
    card = Card((.12, .17, .07), 8)
    for number, (x, y) in enumerate(((.25, .25), (.75, .25), (.25, .75))):
        angle = np.radians(np.linspace(16, 344, 90) + 80 * number)
        rim = .232 * (1 + .025 * np.sin(angle * 7 + number) + .018 * card.chance.normal(0, 1, 90))
        colour = ((.13, .20, .07), (.19, .21, .08), (.23, .14, .07))[number]
        middle, edge = np.array((x, y)), np.c_[np.cos(angle), np.sin(angle)]
        for size, light in ((1, .8), (.965, 1.), (.55, 1.08), (.25, 1.2)): card.patch(np.r_[[middle], middle + edge * rim[:, None] * size], np.array(colour) * light)
        for k in range(3, 88, 6): card.leaf(np.linspace(middle, middle + edge[k] * rim[k] * .93, 5), .006, np.array(colour) * 1.4)
        for _ in range(9 + 9 * number):                                    # eaten by something
            spot, r = middle + edge[card.chance.integers(90)] * card.chance.uniform(.05, .2), card.chance.uniform(.004, .013)
            card.patch(spot + r * np.c_[np.cos(np.linspace(0, 6, 9)), np.sin(np.linspace(0, 6, 9))], (.16, .10, .05))
    for ring, (many, long, colour) in enumerate(((13, .21, (.50, .42, .33)), (11, .16, (.66, .58, .48)), (8, .10, (.74, .66, .52)))):
        for k in range(many): card.leaf(bent((.75, .75), 360 * k / many + 14 * ring + card.chance.normal(0, 4), long, 8), .062 - .012 * ring, np.array(colour) * card.chance.uniform(.8, 1.1), .12)
    card.patch(np.array((.75, .75)) + .028 * np.c_[np.cos(np.linspace(0, 6, 14)), np.sin(np.linspace(0, 6, 14))], (.62, .40, .08))
    return card.done()


def weed():
    """Duckweed: thousands of green lentils that drift together."""
    card = Card((.20, .27, .08), 9)
    middles = card.chance.uniform(.15, .85, (14, 2))
    for _ in range(15000):
        spot = middles[card.chance.integers(14)] + card.chance.normal(0, .085, 2)
        if not (.012 < spot[0] < .988 and .012 < spot[1] < .988): continue
        for turn in card.chance.uniform(0, 360, card.chance.integers(1, 4)):
            card.leaf(bent(spot, turn, .0075 * card.chance.uniform(.7, 1.2), 0, 5), .0062, np.array((.24, .34, .09)) * card.chance.uniform(.6, 1.35))
    return card.done()


def litter():
    """What lies on the ground under cypresses: rust-coloured needles, sticks and leaves."""
    card = Card((.17, .11, .06), 10)
    for _ in range(2600):
        spot = card.chance.normal(.5, .17, 2)
        if not (.05 < spot[0] < .95 and .05 < spot[1] < .95): continue
        card.leaf(bent(spot, card.chance.uniform(0, 360), card.chance.uniform(.02, .05), card.chance.uniform(-50, 50), 6), card.chance.uniform(.002, .011), mixed((.33, .18, .08), (.13, .09, .05), card.chance.random()) * card.chance.uniform(.7, 1.4))
    return card.done()


def fern():
    """One leaf of a swamp fern: a rib with a narrow leaflet on each side of every joint."""
    card = Card((.12, .17, .06), 11)
    rib = bent((.5, 0), 90, .97, 7, 40)
    for k in range(3, 39):
        long = .27 * np.sin(np.pi * (k / 39) ** .72) ** .8 + .012
        for side in (-1, 1):
            if card.chance.random() < .04: continue                        # something has eaten it
            old = card.chance.beta(.5, 2.4)
            colour = mixed((.14, .23, .07), (.36, .24, .09), old) * card.chance.uniform(.75, 1.25)
            card.leaf(bent(rib[k], 90 + side * card.chance.normal(68 - .5 * k, 4), long * card.chance.uniform(.85, 1.08), -side * card.chance.uniform(5, 24), 8), .030 * (1 - .012 * k), colour, .25)
    card.leaf(rib, .010, (.20, .17, .08))
    return card.done()


LEAVES = {'fern': fern, 'needles': needles, 'beard': beard, 'blades': blades, 'pads': pads, 'weed': weed, 'litter': litter}


def drawn(name): return LEAVES[name]()


if __name__ == '__main__':                 # python -m kit.leaves <folder for the pictures> [a sheet with all of them]
    from concurrent.futures import ProcessPoolExecutor
    out = Path(sys.argv[1])
    with ProcessPoolExecutor(len(LEAVES)) as hands: made = dict(zip(LEAVES, hands.map(drawn, LEAVES)))
    for name, picture in made.items(): save(out / f'{name}.dds', picture)
    if len(sys.argv) > 2:
        sheet = Image.new('RGB', (1200, 800), (90, 110, 130))
        for n, picture in enumerate(made.values()):
            whole = Image.fromarray(picture).resize((400, 400), Image.LANCZOS)
            sheet.paste(whole, (n % 3 * 400, n // 3 * 400), whole)
        sheet.save(sys.argv[2], quality=88)
