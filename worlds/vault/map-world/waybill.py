"""Fleet 77 carbon copy for the first Goodsprings run.

made(out) writes the menu and its one translucent sheet into a new mod.
Set FCVaultWaybill/Driver/string from the signed license after injection.
The print is generated here, without a scan, a retail texture or a name.
"""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from license_card import dds


SIZE = (2048, 1024)
FORM = (1296, 822)
TAG = (682, 838)
NAVY = (37, 37, 50)
INDIGO = (45, 49, 70)
RUST = (130, 60, 40)
RED = (152, 44, 30)
CREAM = (232, 218, 182)
INK = (32, 42, 87)
SERIAL = '048317'
DATE = '12 OCT 2281'
TYPE = 'courbd.ttf'
SIGN = 'FRADMCN.TTF'
BRAND = 'FRAHV.TTF'
LABEL = 'framd.ttf'
SCRIPT = ('MISTRAL.TTF', 'BRUSHSCI.TTF')


def clear(size):
    return Image.new('RGBA', size)


def mark(sheet, box, words, face=LABEL, colour=RUST, *, spacing=0, slant=0):
    """Press one line into its box. Printers' type fills the box. A typewriter
    and a pen keep their own shape, and every struck key lands differently."""
    x, y, w, h = box
    typed = face == TYPE
    strike = np.random.default_rng(sum(map(ord, words)))
    font = ImageFont.truetype(face, 128)
    advance = [font.getlength(ch) + spacing for ch in words]
    plate = Image.new('L', (int(sum(advance)) + 80, 200))
    pen = ImageDraw.Draw(plate)
    u = 32
    for i, ch in enumerate(words):
        shift = int(strike.integers(-3, 4)) if typed else 0
        pen.text((u, 6 + shift), ch, int(strike.integers(178, 256)) if typed else 255, font=font,
                 stroke_width=2 if typed else 1 if face in SCRIPT else 0)
        u += advance[i]
    plate = plate.crop(plate.getbbox())
    if slant:
        dx = round(slant * plate.height)
        plate = plate.transform((plate.width + dx, plate.height), Image.Transform.AFFINE,
                                (1, slant, -dx, 0, 1, 0), Image.Resampling.BICUBIC)
    if typed or face in SCRIPT:
        w = min(w, round(h * plate.width / plate.height))
    plate = plate.resize((w, h), Image.Resampling.LANCZOS)
    sheet.paste(colour, (x, y, x + w, y + h), plate)


def field(rng, size, step):
    """Different scales of tooth, clouding and ink loss."""
    w, h = size
    grid = rng.integers(0, 256, (h // step + 1, w // step + 1), dtype=np.uint8)
    texture = Image.fromarray(grid).resize(size, Image.Resampling.BICUBIC)
    return np.asarray(texture, dtype=np.float32) / 127.5 - 1


def sheet(ink, shade, seed, *, torn=False, feed=False):
    """Paper that has been folded, sat on and left in a glove box.

    The indigo sheet shows through actual feed holes."""
    rng = np.random.default_rng(seed)
    w, h = ink.size
    y, x = (axis.astype(np.float32) for axis in np.ogrid[:h, :w])
    grit = field(rng, ink.size, 1)
    tooth = field(rng, ink.size, 3)
    cloud = field(rng, ink.size, 35)
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    tint = 9 * grit + 8 * tooth + 5 * cloud + 6 * field(rng, ink.size, 145)
    # Brown at the edges, crumpled all over, one cup ring and a few damp spots.
    blot = field(rng, ink.size, 13)
    tint -= (46 + 20 * cloud) * np.exp(-np.maximum(0, edge + 9 * blot) / 25)
    swell = field(rng, ink.size, 74) + .45 * field(rng, ink.size, 27)
    tint += np.clip(150 * (np.roll(swell, 3, 0) - swell + .7 * (np.roll(swell, 3, 1) - swell)), -11, 9)
    ring = np.abs(np.hypot(x - w * rng.uniform(.12, .9), y - h * rng.uniform(.75, 1.05)) - 88 + 2 * blot)
    tint -= 21 * np.exp(-ring / 4) * np.clip(.65 + .6 * cloud, 0, 1)
    tint -= 26 * np.clip(blot + cloud - .95, 0, 1)
    wear = 238 + 18 * grit + 13 * cloud - 92 * (grit + tooth > 1.61)
    wear -= 159 * (grit - cloud > 1.66) + 120 * (blot - .5 * cloud + .3 * tooth > 1.12)
    for crease in (x - w * .57 + .019 * y, y - h * .69 - .016 * x):
        ridge = np.exp(-np.abs(crease - tooth) / 1.6)
        tint -= 18 * np.exp(-np.abs(crease + 5) / 7)
        tint += 32 * ridge
        wear -= 57 * ridge
    if torn:
        ring = np.hypot(x - w + 43, y - h - 81) - 199 + 3 * cloud
        tint -= 26 * np.exp(-np.abs(ring) / 8)
        tint -= 6 * (ring < 0)
    yellow = np.array((1., 1.15, 1.32), dtype=np.float32)
    paper = np.array(shade, dtype=np.float32) + tint[:, :, None] * yellow
    stock = Image.fromarray(np.clip(paper, 0, 255).astype('u1')).convert('RGBA')
    loss = Image.fromarray(np.clip(wear, 0, 255).astype('u1'))
    ink.putalpha(ImageChops.multiply(ink.getchannel('A'), loss))
    stock.alpha_composite(ink)

    mask = Image.new('L', ink.size)
    cut = ImageDraw.Draw(mask)
    top = [(i, rng.integers(0, 4)) for i in range(3, w, 5)]
    base = [(i, h - rng.integers(1, 5)) for i in range(w - 3, 1, -4)]
    right = [(w - rng.integers(1, 4), j) for j in range(3, h, 4)]
    left = []
    for j in range(h - 2, 0, -3):
        fibre = rng.integers(0, 4)
        if torn:
            fibre += int(9 + 5 * cos(j / 33) + 4 * sin(j / 7)) + rng.integers(0, 7)
            if j % 24 < 6:
                fibre += 6
        left.append((fibre, j))
    cut.polygon(top + right + base + left, 255)
    if feed:
        for cy in range(48, h - 22, 73):
            cut.ellipse((20, cy - 10, 40, cy + 10), 0)
    if torn:
        cut.polygon([(w - 76, 0), (w, 0), (w, 74)], 0)
        cut.polygon([(w - 41, h), (w, h - 39), (w, h)], 0)
    else:
        cut.polygon([(0, h - 23), (0, h), (27, h)], 0)
    stock.putalpha(mask)
    return stock


def wings(ink, x, y):
    """A ribbed tyre and two banks of swept speed lines."""
    pen = ImageDraw.Draw(ink)
    for sign in (-1, 1):
        for i, length in enumerate((79, 64, 51)):
            dy = y + 10 + 17 * i
            pen.polygon([(x + sign * 22, dy), (x + sign * length, dy),
                         (x + sign * (length - 10), dy + 11), (x + sign * 22, dy + 11)], RED)
    pen.ellipse((x - 28, y, x + 23, y + 73), RED)
    for off in (0, 5, 10):
        box = (x - 27 + off, y + 3, x + 9 + off, y + 70)
        pen.arc(box, 111, 262, CREAM, 2)
    pen.ellipse((x - 12, y + 10, x + 20, y + 63), CREAM)
    pen.ellipse((x - 9, y + 16, x + 14, y + 58), RED)
    pen.ellipse((x - 5, y + 29, x + 6, y + 46), CREAM)


def approval(ink):
    """The dispatcher's pencil check and shorthand, separate from the driver."""
    pen = ImageDraw.Draw(ink)
    for pts, width in (
        ([(789, 714), (807, 739), (852, 675)], 5),
        ([(861, 736), (881, 701), (913, 676), (926, 679), (887, 736), (904, 721),
          (952, 677), (969, 676), (898, 752), (964, 720), (995, 706), (974, 729),
          (1036, 709), (1012, 725), (1060, 716)], 4),
        ([(858, 720), (1108, 696), (1057, 704)], 2),
        ([(925, 753), (1116, 727), (1072, 736)], 3),
    ):
        pen.line([(x, 694 + (y - 675) * .74) for x, y in pts], INK, width, joint='curve')


def manifest():
    ink = clear(FORM)
    pen = ImageDraw.Draw(ink)
    for y in range(2, FORM[1], 12):
        pen.line((61, y, 61, y + 6), RUST, 2)
    wings(ink, 168, 44)
    mark(ink, (267, 40, 636, 74), 'ACROSS AMERICA', BRAND, RED, slant=.24)
    pen.rectangle((92, 134, 906, 177), fill=INDIGO)
    mark(ink, (129, 144, 745, 23), 'DISPATCH MANIFEST', LABEL, CREAM, spacing=46)
    pen.rounded_rectangle((932, 39, 1158, 178), 12, outline=RED, width=5)
    mark(ink, (965, 54, 153, 22), 'FLEET', LABEL, RED, spacing=30)
    mark(ink, (979, 85, 121, 75), '77', BRAND, RED, slant=.18)

    # Printer's rules and the two separately struck numbers.
    for y in (199, 287, 435, 586, 647, 762):
        pen.line((90, y, 1198, y), RUST, 3 if y in (199, 287) else 2)
    for x in (90, 384, 822, 1158):
        pen.line((x, 199, x, 287), RUST, 2)
    for box, label in (((111, 211, 135, 16), 'WAYBILL'), ((410, 211, 119, 16), 'ISSUED'),
                       ((849, 211, 114, 16), 'RETAIN')):
        mark(ink, box, label, spacing=16)
    mark(ink, (111, 241, 211, 33), SERIAL, TYPE, RED)
    mark(ink, (410, 241, 385, 33), DATE, TYPE, NAVY)
    mark(ink, (850, 240, 280, 29), "DRIVER'S COPY", SIGN, NAVY, spacing=5)

    pen.rectangle((91, 311, 196, 412), fill=RED)
    mark(ink, (105, 330, 70, 62), '01', SIGN, CREAM)
    mark(ink, (228, 309, 204, 21), 'FREIGHT', spacing=24)
    mark(ink, (225, 352, 909, 60), 'ONE POOL TABLE', TYPE, NAVY)
    mark(ink, (228, 457, 281, 21), 'DESTINATION', spacing=18)
    mark(ink, (225, 500, 850, 60), 'GOODSPRINGS', TYPE, NAVY)
    pen.line([(143, 447), (143, 531), (177, 531)], RED, 7)
    pen.polygon([(173, 515), (195, 531), (173, 547)], RED)
    mark(ink, (225, 603, 989, 27), 'SLATE (3)   FELT (1)   BALLS (16)', TYPE, INDIGO)
    mark(ink, (109, 663, 284, 19), "DRIVER'S SIGNATURE", spacing=14)
    pen.line((749, 647, 749, 762), RUST, 2)
    mark(ink, (772, 663, 213, 19), 'RELEASED BY', spacing=14)
    approval(ink)
    mark(ink, (102, 781, 298, 15), 'A.A. FORM  19 - C', spacing=20)
    mark(ink, (742, 781, 383, 15), 'WESTERN FREIGHT OFFICE', spacing=17)
    # A pulled staple left two burrs above the header.
    for x in (92, 147):
        pen.ellipse((x - 9, 14, x + 9, 29), fill=(162, 67, 25, 64))
        pen.line([(x - 11, 30), (x, 24), (x + 11, 18)], CREAM, 2)
        pen.ellipse((x - 4, 17, x + 4, 25), fill=(92, 64, 41))
        pen.line([(x - 6, 25), (x, 21), (x + 8, 19)], NAVY, 3)
    return sheet(ink, (226, 212, 179), 77, feed=True)


def transfer():
    ink = clear(TAG)
    pen = ImageDraw.Draw(ink)
    pen.rectangle((61, 50, 198, 163), fill=INDIGO)
    mark(ink, (81, 72, 99, 70), '02', SIGN, CREAM)
    mark(ink, (226, 65, 167, 29), 'TRANSFER', SIGN, RUST, spacing=7)
    mark(ink, (225, 111, 260, 32), SERIAL + ' B', TYPE, NAVY)
    for y, width in ((193, 5), (204, 2), (414, 3), (423, 1), (545, 2)):
        pen.line((59, y, 636, y), RUST, width)

    mark(ink, (68, 233, 221, 19), 'ASSIGNED TO', spacing=18)
    mark(ink, (67, 273, 564, 110), 'COURIER SIX', SIGN, NAVY, spacing=2)
    mark(ink, (69, 447, 191, 18), 'CONTENTS', spacing=18)
    mark(ink, (66, 483, 570, 33), 'ONE SEALED PARCEL', TYPE, NAVY)
    stamp = clear((557, 116))
    rim = ImageDraw.Draw(stamp)
    rim.rounded_rectangle((3, 2, 553, 112), radius=10, outline=RED, width=7)
    rim.rounded_rectangle((14, 13, 542, 101), radius=6, outline=RED, width=2)
    mark(stamp, (32, 26, 494, 64), 'HAND DELIVERY', SIGN, RED, spacing=3)
    ink.alpha_composite(stamp.rotate(8, Image.Resampling.BICUBIC, expand=True), (66, 552))
    for x in range(55, 650, 15):
        pen.line((x, 748, x + 8, 748), RUST, 2)
    mark(ink, (75, 769, 403, 22), 'SIGNATURE REQUIRED', spacing=17)
    mark(ink, (527, 767, 101, 24), '77 B', TYPE, INDIGO)
    # Reinforcement on the upper clipped corner.
    for r, colour in ((49, RUST), (45, (199, 134, 78)), (26, CREAM), (22, (71, 49, 40))):
        pen.ellipse((553 - r, 103 - r, 553 + r, 103 + r), fill=colour)
    paper = sheet(ink, (208, 183, 137), 781, torn=True)
    ImageDraw.Draw(paper).ellipse((534, 84, 572, 122), fill=0)
    return paper


def place(scene, obj, centre, degrees=0, lift=3):
    """The contact shadow extends under the actual ragged edge."""
    obj = obj.rotate(degrees, Image.Resampling.BICUBIC, expand=True)
    x = round(centre[0] - obj.width / 2)
    y = round(centre[1] - obj.height / 2)
    shadow = clear(scene.size)
    shadow.paste((20, 12, 8, 177), (x + lift, y + lift * 2, x + obj.width + lift,
                                    y + obj.height + lift * 2), obj.getchannel('A'))
    scene.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(lift * 1.3)))
    scene.alpha_composite(obj, (x, y))


def caught_thread():
    """Braided check tape wound through a bent steel clip, viewed up close."""
    tile = clear((266, 246))
    pen = ImageDraw.Draw(tile)
    # Two arcs of wire, burnished along the top-left edge.
    def bend(path):
        for dy, weight, shade in ((2, 16, (65, 41, 25)), (0, 14, (72, 77, 78)), (-1, 10, (153, 149, 126)),
                                  (-2, 5, (251, 240, 198)), (-4, 2, (205, 207, 193))):
            pen.line([(x, y + dy) for x, y in path], shade, weight, joint='curve')

    def arc(x, y, radius, start):
        angles = np.linspace(start, start + pi, 32)
        return [(x + radius * cos(t), y + radius * sin(t)) for t in angles]

    bend([(145, 91), (145, 43), *arc(118, 43, 27, pi)[::-1], (91, 125)])
    # Follow a shallow S to keep the checks on the cloth as it twists.
    def ribbon(u, v):
        return (31 + u + 3 * sin(u * .07),
                142 - u * .32 + 11 * sin(u * .039) + v * (.9 + .18 * cos(u * .062)))

    rng = np.random.default_rng(617)
    for column in range(17):
        for row in range(3):
            a, b = 11 * column, 11 * (row - 1.5)
            pts = [ribbon(a + i, b + j) for i, j in ((0, 0), (11, 0), (11, 11), (0, 11))]
            shade = (35, 32, 32) if (column + row) % 2 else (226, 214, 188)
            pen.polygon(pts, shade)
    for edge in (-16, 16):
        pen.line([ribbon(u, edge) for u in range(187)], (48, 38, 29), 2)
    for u in range(0, 187, 3):
        pen.line([ribbon(u, -16), ribbon(u - 1, 16)], (136, 118, 95), 1)
    for end, sign in ((0, -1), (187, 1)):
        for v in range(-15, 17, 2):
            span = rng.integers(9, 25)
            p = ribbon(end + sign * span, v + rng.integers(-6, 7))
            pen.line([ribbon(end, v), ribbon(end + sign * 7, v), p],
                     (25, 24, 26) if v > 4 or v < -6 else CREAM, 2)
    bend([(91, 90), (91, 162), *arc(111, 162, 20, 0)[::-1], (131, 57)])
    return tile


def paper():
    scene = clear(SIZE)
    # The blue leaf under both parts ties their numbers together.
    carbon = sheet(clear((1855, 840)), (54, 60, 99), 81)
    place(scene, carbon, (1000, 524), -1.7, 7)
    place(scene, manifest(), (699, 495), 1.25, 4)
    place(scene, transfer(), (1610, 509), -4.2, 7)
    place(scene, caught_thread(), (1840, 186), -16, 3)
    return scene


def panel():
    def fraction(trait, units):
        return (f'<{trait}><copy src="parent()" trait="width"/>'
                f'<mult>{units / SIZE[0]:.8f}</mult></{trait}>')

    # All distances follow root width, including the empty name slot.
    return f"""<rect name="FCVaultWaybill">
    <locus>&true;</locus><depth>38</depth>
    <width><copy src="screen()" trait="width"/><mult>0.525</mult></width>
    <height><copy src="me()" trait="width"/><mult>0.5</mult></height>
    <x><copy src="screen()" trait="width"/><mult>0.023</mult></x>
    <y><copy src="screen()" trait="height"/><sub src="me()" trait="height"/><div>2</div></y>
    <image name="Paper"><filename>FCVault\\waybill.dds</filename><zoom>-1</zoom>
        <x>0</x><y>0</y><depth>1</depth><alpha>255</alpha><systemcolor>0</systemcolor>
        <red>255</red><green>255</green><blue>255</blue>
        {fraction('width', 2048)}{fraction('height', 1024)}
    </image>
    <text name="Driver"><depth>5</depth><font>2</font>
        {fraction('x', 175)}{fraction('y', 783)}
        <red>32</red><green>42</green><blue>87</blue><systemcolor>0</systemcolor>
        <string></string>
    </text>
    <text name="Thread"><depth>5</depth><font>1</font>
        {fraction('x', 170)}{fraction('y', 1040)}
        <red>250</red><green>207</green><blue>132</blue><systemcolor>0</systemcolor>
        <string></string>
    </text>
</rect>
"""


def made(out):
    out = Path(out)
    texture = out / 'textures/FCVault/waybill.dds'
    prefab = out / 'menus/prefabs/FCVault/waybill.xml'
    if texture.exists() or prefab.exists():
        raise FileExistsError('Waybill already present')
    data = dds(*SIZE, paper().tobytes('raw', 'BGRA'))
    for path, blob in ((texture, data), (prefab, panel().encode('ascii'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as dest:
            dest.write(blob)
