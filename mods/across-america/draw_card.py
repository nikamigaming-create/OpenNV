"""Print the blank Across America license as driver.png.

Two inks on buff card, the way a pre-war job printer would run it: every shape
is flat red or flat green, tone comes from dots, and the red plate sits a hair
off the green one. license_card.py fixes where the photo, name, seven scores
and issue line go, so those boxes must not move.

    python mods/across-america/draw_card.py
"""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont


SIZE = (1536, 1024)
FINE = 3                      # drawn three times larger, then reduced
STOCK = (226, 209, 170)
GREEN = (30, 66, 57)
RED = (158, 44, 30)
MISPRINT = (3, -2)            # red plate against green, in finished pixels
HEAVY, CONDENSED, SLAB = 'FRAHV.TTF', 'FRADMCN.TTF', 'ROCKEB.TTF'
SCENE = (478, 377, 1496, 662)
CELLS = (482, 632, 776, 919, 1062, 1204, 1348, 1494)


class Plate:
    """One ink. ink() prints and bare() cuts back to whatever lies beneath."""

    def __init__(self):
        self.image = Image.new('L', (SIZE[0] * FINE, SIZE[1] * FINE))
        self.pen = ImageDraw.Draw(self.image)

    @staticmethod
    def up(points):
        return [(x * FINE, y * FINE) for x, y in points]

    def shape(self, points, tone=255):
        self.pen.polygon(self.up(points), tone)

    def line(self, points, weight, tone=255):
        self.pen.line(self.up(points), tone, round(weight * FINE), joint='curve')

    def disc(self, x, y, radius, tone=255):
        self.pen.ellipse([v * FINE for v in (x - radius, y - radius, x + radius, y + radius)], tone)

    def box(self, x0, y0, x1, y1, radius=0, tone=255, weight=0):
        frame = [v * FINE for v in (x0, y0, x1, y1)]
        if weight:
            self.pen.rounded_rectangle(frame, radius * FINE, outline=tone, width=round(weight * FINE))
        else:
            self.pen.rounded_rectangle(frame, radius * FINE, fill=tone)

    def words(self, box, text, face, tone=255, slant=0., spacing=0):
        """Set a line of type and squeeze it to the width the form allows."""
        font = ImageFont.truetype(face, 260)
        steps = [font.getlength(letter) + spacing for letter in text]
        strip = Image.new('L', (int(sum(steps)) + 500, 420))
        pen, x = ImageDraw.Draw(strip), 60
        for letter, step in zip(text, steps):
            pen.text((x, 30), letter, 255, font=font)
            x += step
        strip = strip.transform(strip.size, Image.Transform.AFFINE, (1, slant, -slant * 330, 0, 1, 0),
                                Image.Resampling.BICUBIC)
        x0, y0, x1, y1 = (v * FINE for v in box)
        strip = strip.crop(strip.getbbox()).resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        self.image.paste(tone, (x0, y0, x1, y1), strip)


def curve(*knots):
    """A smooth outline through (start, bend, bend, end) runs, or straight corners."""
    path = []
    for run in knots:
        if len(run) == 2 and not hasattr(run[0], '__len__'):
            path.append(run)
            continue
        a, b, c, d = np.array(run, float)
        t = np.linspace(0, 1, 28)[:, None]
        path += [tuple(p) for p in (1-t)**3*a + 3*t*(1-t)**2*b + 3*t*t*(1-t)*c + t**3*d]
    return path


def dots(plate, box, tone):
    """Halftone: tone(x, y) from 0 to 1 sets how fat each dot is."""
    pitch, turn = 6.4, pi / 4
    x0, y0, x1, y1 = box
    reach = int((x1 - x0 + y1 - y0) / pitch) + 2
    for i in range(-reach, reach):
        for j in range(-reach, reach):
            x = x0 + pitch * (i * cos(turn) - j * sin(turn))
            y = y0 + pitch * (i * sin(turn) + j * cos(turn))
            if x0 <= x <= x1 and y0 <= y <= y1 and (weight := tone(x, y)) > .04:
                plate.disc(x, y, pitch * .56 * weight ** .5)


def scenery(green, red):
    """Low sun, two buttes and an empty road."""
    x0, y0, x1, y1 = SCENE
    sun = (566, 588)
    for ray in range(0, 26, 2):
        a, b = (pi + pi * (ray + k) / 25 for k in (0, 1))
        red.shape([sun, (sun[0] + 1200 * cos(a), sun[1] + 1200 * sin(a)),
                   (sun[0] + 1200 * cos(b), sun[1] + 1200 * sin(b))])
    rays = red.image.copy()
    red.image.paste(0, (0, 0) + red.image.size)
    dots(red, (x0, y0, x1, 590), lambda x, y: .16 + .3 * max(0, 1 - np.hypot(x - sun[0], y - sun[1]) / 760))
    red.image.paste(ImageChops.multiply(red.image, rays))
    red.disc(*sun, 66)
    # Buttes: flat faces in green, the lit shelf left bare.
    for left, top, span in ((452, 552, 74), (1356, 480, 150)):
        foot = (top + 592) / 2 + 6
        body = [(left - 40, 592), (left, foot + 10), (left + span * .09, foot), (left + span * .12, top + 6),
                (left + span * .2, top), (left + span * .52, top + 3), (left + span * .56, top + 9),
                (left + span * .78, top + 7), (left + span * .82, foot), (left + span * .93, foot + 10),
                (left + span + 46, 592)]
        green.shape(body)
        red.shape(body, 0)
        for k, x in enumerate(np.linspace(left + span * .2, left + span * .74, max(3, span // 26))):
            green.line([(x, top + 13 + 4 * (k % 2)), (x + 2, foot - 5 * (k % 3))], 2.2, 0)
        green.line([(left + 4, foot + 15), (left + span * .4, foot + 9), (left + span * .9, foot + 16)], 2.2, 0)
    green.box(x0, 590, x1, 594)
    red.box(x0, 594, x1, y1, tone=0)
    dots(green, (x0, 596, x1, 622), lambda x, y: .2)
    green.box(x0, 622, x1, y1)
    for x in range(500, 1496, 118):
        green.shape([(x, 648), (x + 62, 648), (x + 56, 653), (x - 8, 653)], 0)
    for x, tall in ((502, 26), (1466, 34), (1446, 19)):
        for lean in (-.6, -.3, 0, .3, .6):
            green.line([(x, 622), (x + lean * tall, 622 - tall * cos(lean))], 3)


def truck(green, red):
    """Plate 77 side on: round pre-war nose, flat red cab and a box behind it."""
    def solid(plate, other, points):
        other.shape(points, 0)
        plate.shape(points)

    # Trailer, its frame and the shade under it.
    trailer = curve(((890, 582), (890, 582), (890, 440), (890, 440)), ((890, 440), (890, 412), (902, 402), (928, 402)),
                    ((928, 402), (928, 402), (1382, 402), (1382, 402)), ((1382, 402), (1394, 402), (1398, 408), (1398, 418)),
                    (1398, 582))
    solid(red, green, trailer)
    green.line(trailer + trailer[:1], 4)
    for y in (424, 431, 545, 552):
        red.line([(904, y), (1394, y)], 2.6, 0)
    red.words((938, 451, 1352, 498), 'ACROSS AMERICA', HEAVY, 0, slant=.22)
    red.words((1010, 509, 1282, 531), 'THE LONG HAUL', CONDENSED, 0, spacing=70)
    green.box(850, 582, 1400, 594)
    red.box(850, 582, 1400, 594, tone=0)
    green.box(1128, 594, 1136, 624)
    # Cab and bonnet.
    cab = curve((646, 590), ((646, 590), (638, 556), (636, 524), (648, 504)), ((648, 504), (668, 485), (720, 481), (764, 479)),
                ((764, 479), (770, 470), (782, 446), (798, 436)), ((798, 436), (820, 424), (858, 424), (872, 436)),
                ((872, 436), (882, 446), (884, 470), (884, 500)), (884, 590))
    solid(red, green, cab)
    green.line(cab + cab[:1], 4.5)
    glass = curve((778, 482), ((778, 482), (786, 464), (792, 454), (804, 448)), (826, 446), (826, 482))
    side = curve((835, 446), ((835, 446), (858, 445), (868, 452), (870, 482)), (835, 482))
    for pane in (glass, side):
        red.shape(pane, 0)
        green.shape(pane)
    for pane in ([(792, 477), (806, 453), (814, 452), (800, 477)], [(842, 477), (849, 452), (855, 452), (848, 477)]):
        green.shape(pane, 0)
    green.line([(830, 487), (830, 582)], 3)
    green.line([(840, 508), (858, 508)], 4)
    for y in (498, 506, 514):
        red.line([(680, y), (762, y - 3)], 2.6, 0)
    # Chrome: grille, stack, lamps and bumper are bare card inside a green line.
    grille = curve((640, 584), ((640, 584), (632, 550), (632, 520), (648, 504)), ((648, 504), (664, 520), (667, 556), (664, 584)))
    red.shape(grille, 0)
    green.shape(grille)
    for x in (642, 649, 656):
        green.line([(x, 520), (x, 580)], 2.8, 0)
    green.box(886, 380, 899, 580, 3)
    red.box(886, 380, 899, 580, 3, tone=0)
    green.box(889, 386, 893, 576, tone=0)
    green.shape([(886, 382), (899, 382), (910, 368), (902, 366)])
    for x in (812, 832, 852):
        green.box(x - 5, 419, x + 5, 427, 3)
    # Teardrop wings over the wheels and a running board between them.
    for wing in (curve((624, 600), ((624, 600), (622, 552), (664, 530), (706, 532)), ((706, 532), (752, 535), (768, 574), (794, 594)),
                       (884, 594), (884, 606), (782, 606)),
                 curve((898, 596), ((898, 596), (900, 560), (936, 556), (974, 556)), ((974, 556), (1012, 556), (1050, 562), (1052, 596))),
                 curve((1232, 596), ((1232, 596), (1234, 562), (1270, 558), (1308, 558)), ((1308, 558), (1346, 558), (1382, 564), (1384, 596)))):
        solid(green, red, wing)
    green.line(curve(((640, 574), (650, 552), (678, 542), (708, 543))), 3, 0)
    green.disc(648, 548, 15)
    green.disc(648, 548, 11, 0)
    red.disc(648, 548, 12, 0)
    red.box(612, 592, 660, 610, 5, 0)
    green.box(612, 592, 660, 610, 5)
    green.box(616, 596, 656, 601, 2, 0)
    for x in (712, 938, 1012, 1270, 1346):
        red.disc(x, 600, 37, 0)
        green.disc(x, 600, 38, 0)
        green.disc(x, 600, 35)
        green.disc(x, 600, 21, 0)
        red.disc(x, 600, 18)
        red.disc(x, 600, 7, 0)
        for spoke in range(6):
            red.disc(x + 12 * cos(spoke * pi / 3), 600 + 12 * sin(spoke * pi / 3), 2.6, 0)


def badge(green, red):
    """The winged tyre from the company's doors."""
    x, y = 1366, 920
    for side in (-1, 1):
        for step, (length, high) in enumerate(((122, 13), (102, 13), (80, 13))):
            top = y - 33 + 19 * step
            red.shape([(x + side * 30, top), (x + side * length, top), (x + side * (length - 15), top + high),
                       (x + side * 30, top + high)])
    for radius, plate, tone in ((55, green, 0), (55, red, 0), (50, green, 255), (30, green, 0), (26, red, 255)):
        plate.disc(x, y, radius, tone)
    for k in range(20):
        a = k * pi / 10
        green.line([(x + 41 * cos(a), y + 41 * sin(a)), (x + 51 * cos(a), y + 51 * sin(a))], 3.4, 0)
    red.words((x - 17, y - 13, x + 17, y + 14), '77', HEAVY, 0, slant=.18)


def form(green, red):
    """Rules, boxes and the wording of the card."""
    green.box(20, 20, 1516, 1004, 38, weight=6)
    green.box(31, 31, 1505, 993, 30, weight=2)
    green.words((262, 57, 1286, 163), 'ACROSS AMERICA', HEAVY, slant=.24)
    green.words((256, 52, 1280, 158), 'ACROSS AMERICA', HEAVY, 0, slant=.24)
    red.words((256, 52, 1280, 158), 'ACROSS AMERICA', HEAVY, slant=.24)
    for k in range(3):
        y = 78 + 25 * k
        red.shape([(86 - 13 * k, y), (232 - 5 * k, y), (227 - 5 * k, y + 13), (81 - 13 * k, y + 13)])
        red.shape([(1313 - 5 * k, y), (1468 - 13 * k, y), (1463 - 13 * k, y + 13), (1308 - 5 * k, y + 13)])
    green.box(44, 182, 1492, 257, 10)
    green.words((190, 199, 1346, 241), "COMMERCIAL DRIVER\u2019S LICENSE", CONDENSED, 0, spacing=62)
    green.box(480, 287, 1222, 365, 8, weight=4)
    red.box(1242, 286, 1494, 365, 8)
    red.words((1268, 303, 1468, 349), 'CLASS A', HEAVY, 0, slant=.2)
    green.box(45, 304, 464, 862, 14, weight=4)
    green.box(480, 673, 1495, 858, 8, weight=4)
    green.box(480, 673, 1495, 731, 8)
    for x in CELLS[1:-1]:
        green.line([(x, 731), (x, 858)], 3)
        green.line([(x, 677), (x, 731)], 2.4, 0)
    for letter, x0, x1 in zip('SPECIAL', CELLS, CELLS[1:]):
        middle, half = (x0 + x1) // 2, 6 if letter == 'I' else 15
        green.words((middle - half, 684, middle + half, 721), letter, SLAB, 0)
    for k in range(3):
        red.shape([(66 - 9 * k, 902 + 24 * k), (252 - 9 * k, 902 + 24 * k), (243 - 9 * k, 915 + 24 * k), (57 - 9 * k, 915 + 24 * k)])
    green.box(285, 948, 1213, 952)
    green.words((286, 961, 742, 977), 'LICENSE DOES NOT EXPIRE.  DRIVERS DO.', CONDENSED, spacing=30)
    green.words((1000, 961, 1212, 977), 'A.A. FORM  7 - C', CONDENSED, spacing=30)


def noise(rng, step):
    w, h = SIZE
    grid = rng.integers(0, 256, (h // step + 2, w // step + 2), dtype=np.uint8)
    return np.asarray(Image.fromarray(grid).resize(SIZE, Image.Resampling.BICUBIC), np.float32) / 127.5 - 1


def wear(green, red):
    """Lay both inks on the card, then give it years in a hip pocket."""
    rng = np.random.default_rng(77)
    w, h = SIZE
    y, x = np.mgrid[:h, :w].astype(np.float32)
    fine, tooth, blot, cloud = (noise(rng, step) for step in (1, 3, 11, 90))
    edge = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y))
    corner = np.hypot(np.minimum(x, w - x), np.minimum(y, h - y))
    # Where the surface has rubbed through: edges, corners, one hard crease, scratches.
    rubbed = Image.new('L', SIZE)
    pen = ImageDraw.Draw(rubbed)
    for _ in range(46):
        a, b = rng.uniform(0, w), rng.uniform(0, h)
        turn, reach = rng.normal(.5, .5), rng.uniform(12, 130)
        pen.line([(a, b), (a + reach * cos(turn), b + reach * sin(turn))], int(rng.integers(50, 190)), 1)
    crease = np.abs(x - 1190 - .42 * (y - 200) + 5 * blot) * (y < 420)
    scuff = np.asarray(rubbed, np.float32) / 255
    scuff += np.clip(1.5 - edge / 13 + .7 * blot + .5 * tooth, 0, 1) + np.clip(1.2 - corner / 62 + .8 * blot, 0, 1)
    scuff += ((fine + tooth + .5 * blot) > 1.72) * .85 + ((blot + cloud * .6 + .3 * tooth) > 1.05) * .55
    scuff += np.clip(1 - crease / 2.1, 0, 1) * (y < 420) * (y > 0)
    keep = np.clip(.93 + .05 * fine - scuff, 0, 1)

    grime = 9 * fine + 6 * tooth + 7 * cloud - 40 * np.exp(-edge / 26) - 22 * np.exp(-corner / 90)
    ring = np.abs(np.hypot(x - 1010, (y - 905) * 1.03) - 96 + 2 * blot)
    grime -= 15 * np.exp(-ring / 3.5) * (.6 + .5 * cloud)
    grime -= 14 * np.clip(blot + cloud - .75, 0, 1)
    page = np.array(STOCK, np.float32) + grime[..., None] * np.array((.95, 1.05, 1.2), np.float32)
    page += (np.clip(scuff, 0, 1) * 15)[..., None]
    for plate, colour, shift in ((red, RED, MISPRINT), (green, GREEN, (0, 0))):
        press = plate.image.resize(SIZE, Image.Resampling.LANCZOS)
        press = ImageChops.offset(press, *shift).filter(ImageFilter.GaussianBlur(.45))
        cover = np.asarray(press, np.float32)[..., None] / 255 * keep[..., None]
        # The ink lies thinner where the card is rough.
        ink = np.array(colour, np.float32) + (8 * tooth + 6 * cloud + 5 * fine)[..., None]
        page = page * (1 - cover) + ink * cover
    return Image.fromarray(np.clip(page, 0, 255).astype(np.uint8))


def card():
    green, red = Plate(), Plate()
    scenery(green, red)
    truck(green, red)
    trim = Image.new('L', green.image.size)
    ImageDraw.Draw(trim).rectangle([v * FINE for v in SCENE], 255)
    for plate in (green, red):
        plate.image.paste(ImageChops.multiply(plate.image, trim))
    form(green, red)
    badge(green, red)
    return wear(green, red)


if __name__ == '__main__':
    card().save(Path(__file__).with_name('driver.png'), optimize=True)
