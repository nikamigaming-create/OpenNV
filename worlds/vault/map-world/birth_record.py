"""A Capital registrar's paper chart and a separately applied layer of ink.

Choose birth_record.xml or rewarming.xml before opening the menu. Both
expose FCVaultRecord. Copy the signed name into Driver/string and the
seven points into Score0/string ... Score6/string, then reveal Ink/alpha.
The mod's printed stock contains no player identity data.
"""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from license_card import dds
from waybill import SIZE, TYPE, clear, field, mark, place, sheet


BIRTH = 'birth_record'
COLD = 'rewarming'
INK_SIZE = (1024, 512)
STOCK = (114, 68, 1924, 956)
STRIP = (430, 568)
PEN = (34, 54, 123)
RUBBER = (172, 45, 28)
CREAM = (250, 239, 206)
SERIF = 'georgiab.ttf'
HAND = 'segoeprb.ttf'
DRIVER = (265, 356)
SCORES = tuple((296 + 166 * index, 572) for index in range(7))


def registration(ink, dye):
    """A small three-span bridge with the morning sun over the middle arch."""
    draw = ImageDraw.Draw(ink)
    x, y = 314, 183
    for radius, width in ((81, 4), (72, 2), (67, 1)):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=dye, width=width)
    for i in range(-10, 11):
        a = i * .14
        size = 59 if i % 2 == 0 else 45
        draw.line([(x + distance * sin(a), y - distance * cos(a)) for distance in (28, size)],
                  dye, 3)
    draw.pieslice((x - 22, y - 22, x + 22, y + 22), 180, 360, dye)
    draw.line((x - 63, y + 2, x + 63, y + 2), dye, 5)
    for delta in (-38, 0, 38):
        draw.arc((x + delta - 19, y + 5, x + delta + 19, y + 43), 180, 360, dye, 7)
    for row, length in enumerate((49, 41, 29, 14)):
        yy = y + 30 + row * 8
        draw.line([(x + u, yy + 2 * sin((u + 7 * row) * .18))
                   for u in range(-length, length)], dye, 3)


def letterhead(cold, dye):
    ink = clear(SIZE)
    draw = ImageDraw.Draw(ink)
    registration(ink, dye)
    title = 'REWARMING RECORD' if cold else 'RECORD OF BIRTH'
    issue = 'WARD    /    C - 08' if cold else 'WARD    /    B - 14'
    kind = 'COLD BED' if cold else 'SURROGATE'
    mark(ink, (433, 119, 731, 26), 'CAPITAL   /   CIVIL INFIRMARY', colour=dye, spacing=42)
    draw.line((433, 157, 1398, 157), dye, 2)
    mark(ink, (428, 173, 972, 75), title, SERIF, dye)
    draw.rounded_rectangle((1447, 111, 1850, 252), 9, outline=dye, width=4)
    draw.rounded_rectangle((1447, 111, 1850, 165), 8, fill=dye)
    draw.rectangle((1447, 140, 1850, 162), dye)
    mark(ink, (1509, 125, 275, 25), issue, TYPE, CREAM)
    mark(ink, (1484, 186, 327, 43), kind, colour=dye, spacing=6)

    # Keep the writing surface horizontal, including the native text tiles.
    draw.line((238, 283, 1400, 283), dye, 5)
    draw.line((238, 291, 1400, 291), dye, 1)
    draw.line((1013, 284, 1013, 443), dye, 2)
    mark(ink, (243, 308, 447, 25), 'NAME ON DRIVER\'S LICENSE', colour=dye, spacing=12)
    mark(ink, (1048, 308, 255, 25), 'FLEET NUMBER', colour=dye, spacing=14)
    draw.line((238, 444, 1400, 444), dye, 3)
    draw.rectangle((238, 472, 1400, 655), outline=dye, width=3)
    draw.rectangle((238, 472, 1400, 548), fill=dye)
    for i, letter in enumerate('SPECIAL'):
        x = 238 + 166 * i
        if i:
            draw.line((x, 474, x, 546), CREAM, 2)
            draw.line((x, 548, x, 655), dye, 2)
        mark(ink, (x + 64, 490, 39, 41), letter, SERIF, CREAM)

    draw.rectangle((240, 683, 286, 729), outline=dye, width=3)
    mark(ink, (306, 694, 641, 24), 'ALL SEVEN VALUES COPIED FROM CARD', colour=dye, spacing=9)
    draw.line((238, 863, 1400, 863), dye, 2)
    draw.line((984, 677, 984, 863), dye, 2)
    mark(ink, (1014, 690, 353, 23), 'ATTENDING REGISTRAR', colour=dye, spacing=9)
    mark(ink, (240, 887, 684, 18), 'RETAIN ORIGINAL   /   SEND COPY TO WARD', colour=dye, spacing=12)
    mark(ink, (1019, 882, 374, 26), 'ENTRY  08-0084' if cold else 'ENTRY  14-0084', TYPE, RUBBER)

    # One faded ruling for the ring binder and a one-line file index.
    draw.line((196, 91, 196, 924), RUBBER, 2)
    index = clear((322, 21))
    mark(index, (0, 0, 322, 20), 'CAPITAL    /    ADMISSIONS', colour=dye, spacing=16)
    ink.alpha_composite(index.transpose(Image.Transpose.ROTATE_90), (144, 352))
    return ink.crop(STOCK)


def backing(scene, cold, dye):
    """A worn cloth file, tabbed at the outside edge."""
    cover = clear((1888, 923))
    draw = ImageDraw.Draw(cover)
    draw.rounded_rectangle((0, 0, 1887, 922), 24, fill=tuple(c * 3 // 4 for c in dye))
    draw.rounded_rectangle((11, 11, 1876, 911), 16, outline=(118, 148, 122), width=2)
    for x in (22, 144):
        draw.line((x, 12, x, 908), (18, 36, 38), 4)
        draw.line((x + 3, 12, x + 3, 908), (98, 119, 101), 2)
    for y in range(18, 909, 12):
        draw.line((40, y, 40, y + 6), (157, 165, 143), 2)
    place(scene, cover, (1007, 507), -1.25, 6)

    tab = clear((138, 241))
    pen = ImageDraw.Draw(tab)
    pen.rounded_rectangle((0, 0, 137, 240), 21, fill=(206, 146, 61), outline=(129, 71, 25), width=4)
    pen.rounded_rectangle((7, 7, 129, 232), 16, outline=(251, 207, 129), width=2)
    number = clear((150, 37))
    mark(number, (0, 0, 150, 37), 'C - 08' if cold else 'B - 14', TYPE, (76, 47, 30))
    tab.alpha_composite(number.transpose(Image.Transpose.ROTATE_270), (81, 45))
    place(scene, tab, (1920, 370), 0, 4)


def hardware(scene):
    """Two nickel fasteners with rolled eyelets and dark cloth shadows."""
    draw = ImageDraw.Draw(scene)
    for y in (242, 784):
        for r, colour in ((25, (92, 63, 43)), (22, (243, 225, 178)), (19, (166, 151, 121)),
                          (14, (76, 69, 55)), (11, (23, 27, 26))):
            draw.ellipse((154 - r, y - r, 154 + r, y + r), fill=colour)
        arc = [(75 + u, y - 8 * sin(pi * u / 78)) for u in range(79)]
        for off, width, colour in ((7, 19, (62, 47, 29)), (2, 20, (62, 63, 52)),
                                   (1, 16, (160, 159, 140)), (-3, 7, (242, 240, 206)),
                                   (-7, 2, (132, 133, 122))):
            draw.line([(x, yy + off) for x, yy in arc], colour, width, joint='curve')
        draw.line((75, y - 8, 75, y + 11), (55, 54, 40), 3)


def chart(cold, dye):
    ink = clear(STRIP)
    draw = ImageDraw.Draw(ink)
    faded = (*dye, 76)
    for i in range(25, 410, 19):
        draw.line((i, 89, i, 435), faded, 1)
    for j in range(89, 436, 19):
        draw.line((25, j, 405, j), faded, 1)
    draw.rectangle((25, 89, 405, 435), outline=dye, width=2)
    for x in range(29, 406, 13):
        draw.line((x, 455, x + 6, 455), dye, 2)
    mark(ink, (82, 40, 270, 29), 'PULSE TRACE' if cold else 'SOLE PRINTS', colour=dye, spacing=10)
    mark(ink, (124, 508, 189, 20), 'WARD SEAL', colour=(*dye, 68), spacing=18)
    # A small bent staple at the top of the slip.
    for offset, colour, width in ((2, (110, 73, 39), 8), (0, (117, 113, 91), 6),
                                  (-2, (236, 232, 198), 2)):
        draw.line((172, 18 + offset, 253, 16 + offset), colour, width)
    for x in (171, 254):
        draw.ellipse((x - 4, 15, x + 4, 22), (52, 38, 29))
    return sheet(ink, (224, 230, 210) if cold else (233, 233, 198), 71)


def paper(kind):
    cold = kind == COLD
    dye = (27, 71, 99) if cold else (24, 82, 74)
    scene = clear(SIZE)
    backing(scene, cold, dye)
    print_layer = letterhead(cold, dye)
    page = sheet(print_layer, (242, 231, 200), 107)
    place(scene, page, (1019, 512), 0, 4)
    hardware(scene)
    place(scene, chart(cold, dye), (1653, 583), -3.5, 5)
    return scene


def sole(seed):
    """A tiny ink impression with separate toes, a dry arch and curved skin ridges."""
    size = (145, 270)
    x, y = np.meshgrid(np.arange(size[0]), np.arange(size[1]))
    rng = np.random.default_rng(seed)
    tooth = field(rng, size, 2)
    age = field(rng, size, 16)
    edge = field(rng, size, 31)
    ball = ((x - 68) / 57) ** 2 + ((y - 92) / 45) ** 2
    heel = ((x - 65) / 38) ** 2 + ((y - 216) / 43) ** 2
    outer = ((x - 46) / 27) ** 2 + ((y - 154) / 80) ** 2
    arch = ((x - 75) / 40) ** 2 + ((y - 150) / 72) ** 2
    contact = np.minimum(np.minimum(ball, heel), np.minimum(outer, arch + .9))
    for cx, cy, width, high in ((16, 58, 8, 10), (33, 43, 9, 12), (54, 32, 10, 13),
                                (78, 25, 12, 14), (110, 25, 16, 19)):
        contact = np.minimum(contact, ((x - cx) / width) ** 2 + ((y - cy) / high) ** 2)
    grain = .1 * tooth + .13 * age + .15 * edge
    ridge = np.sin(1.86 * np.hypot(x - 77, (y - 93) * .82) + .9 * age)
    pressure = np.clip(.75 + .28 * age + .18 * ridge + .22 * tooth, .15, 1)
    pressure *= np.clip((1 - contact + grain) * 4, 0, 1)
    pressure *= np.clip(.3 + abs(y - 116 - 14 * np.sin(x / 26)) / 5, .3, 1)
    impression = Image.new('RGBA', size, (30, 59, 75, 255))
    impression.putalpha(Image.fromarray((pressure * 244).astype('u1')))
    return impression


def readings(cold):
    slip = clear(STRIP)
    if cold:
        # The stylus was still running as the tag was torn off.
        draw = ImageDraw.Draw(slip)
        wave = [(0, 0), (15, 0), (24, -8), (33, 0), (46, 2), (50, 16),
                (55, -82), (62, 26), (71, -2), (82, -3), (94, -21), (108, 0), (119, 0)]
        t, voltage = zip(*wave)
        for row, start in enumerate((194, 361)):
            points = []
            for dx in range(375):
                beat = (dx + row * 39) % (118 - row * 6)
                offset = np.interp(beat, t, voltage) * (.42 + row * .69)
                points.append((28 + dx, start + offset + 3 * sin(dx * .05) + sin(dx * .8)))
            draw.line(points, (115, 40, 36), 4, joint='curve')
        mark(slip, (59, 108, 159, 22), 'On arrival', HAND, PEN)
        mark(slip, (57, 231, 191, 25), 'After thaw', HAND, PEN)
    else:
        for right in (0, 1):
            foot = sole(87 + right)
            if right:
                foot = foot.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            turn = -8 if right else 6
            impression = foot.rotate(turn, Image.Resampling.BICUBIC, expand=True)
            x = 127 + right * 177 - impression.width // 2
            y = 257 + right * 10 - impression.height // 2
            slip.alpha_composite(impression, (x, y))
    return slip


def sign(ink):
    """Check a box, initial the register and add a single long flourish."""
    draw = ImageDraw.Draw(ink)
    draw.line([(248, 699), (261, 718), (297, 667)], PEN, 8, joint='curve')
    draw.line([(263, 719), (292, 680)], PEN, 3)
    # The registrar signs on behalf of the driver.
    strokes = (
        ((1020, 781), (1029, 747), (1190, 718), (1165, 755)),
        ((1165, 755), (1154, 773), (1142, 772), (1095, 786)),
        ((1095, 786), (1240, 759), (1066, 870), (1037, 820)),
        ((1037, 820), (1013, 797), (1191, 693), (1127, 764)),
        ((1127, 764), (1097, 794), (1090, 813), (1078, 839)),
        ((1160, 814), (1199, 780), (1202, 780), (1181, 813)),
        ((1181, 813), (1232, 765), (1221, 796), (1207, 808)),
        ((1207, 808), (1248, 791), (1284, 666), (1245, 761)),
        ((1245, 761), (1194, 869), (1251, 802), (1274, 782)),
        ((1274, 782), (1247, 826), (1293, 780), (1296, 779)),
        ((1296, 779), (1279, 813), (1318, 772), (1363, 782)),
        ((1363, 782), (1363, 792), (1059, 855), (1113, 840)),
    )
    for i, points in enumerate(strokes):
        a, b, c, d = np.asarray(points)
        t = np.linspace(0, 1, 30)[:, None]
        line = (1 - t)**3 * a + 3 * t * (1 - t)**2 * b + 3 * (1 - t) * t**2 * c + t**3 * d
        draw.line([tuple(p) for p in line], PEN, (5, 4, 6, 3)[i % 4], joint='curve')


def seal(cold):
    seal = clear((432, 114))
    draw = ImageDraw.Draw(seal)
    draw.rounded_rectangle((4, 4, 427, 109), 12, outline=RUBBER, width=8)
    draw.rounded_rectangle((16, 15, 415, 98), 5, outline=RUBBER, width=3)
    mark(seal, (40, 30, 352, 54), 'REWARMED' if cold else 'REGISTERED', 'impact.ttf', RUBBER, spacing=10)
    return seal.rotate(7, Image.Resampling.BICUBIC, expand=True)


def writing(kind):
    cold = kind == COLD
    ink = clear(SIZE)
    sign(ink)
    mark(ink, (1083, 355, 184, 65), 'No. 77', HAND, PEN, slant=.15)
    note = 'Awake. Knows the name.' if cold else 'Entered for the surrogate.'
    mark(ink, (258, 770, 688, 66), note, HAND, PEN, slant=.11)
    slip = readings(cold).rotate(-3.5, Image.Resampling.BICUBIC, expand=True)
    ink.alpha_composite(slip, (1653 - slip.width // 2, 583 - slip.height // 2))
    stamp = seal(cold)
    ink.alpha_composite(stamp, (1641 - stamp.width // 2, 810 - stamp.height // 2))

    # The nib catches in the paper and the old rubber stamp loses whole flecks.
    ink = ink.resize(INK_SIZE, Image.Resampling.LANCZOS)
    rng = np.random.default_rng(1077)
    grain = field(rng, INK_SIZE, 1)
    cloud = field(rng, INK_SIZE, 5)
    wear = 233 + 36 * grain + 24 * cloud - 164 * (grain + cloud > 1.34)
    opacity = Image.fromarray(np.clip(wear, 0, 255).astype('u1'))
    ink.putalpha(ImageChops.multiply(ink.getchannel('A'), opacity))
    return ink


def panel(kind):
    def offset(trait, pixels):
        return (f'<{trait}><copy src="parent()" trait="width"/>'
                f'<mult>{pixels / SIZE[0]:.8f}</mult></{trait}>')

    def image(name, depth, alpha, suffix):
        return (f'    <image name="{name}"><filename>FCVault\\{kind}{suffix}.dds</filename>'
                f'<x>0</x><y>0</y><zoom>-1</zoom><depth>{depth}</depth><alpha>{alpha}</alpha>'
                '<systemcolor>0</systemcolor><red>255</red><green>255</green><blue>255</blue>'
                f'{offset("width", 2048)}{offset("height", 1024)}</image>\n')

    def text(name, at, font):
        return (f'    <text name="{name}"><depth>5</depth><font>{font}</font>'
                f'{offset("x", at[0])}{offset("y", at[1])}'
                f'<red>{PEN[0]}</red><green>{PEN[1]}</green><blue>{PEN[2]}</blue>'
                '<systemcolor>0</systemcolor><string></string></text>\n')

    xml = """<rect name="FCVaultRecord">
    <locus>&true;</locus><depth>38</depth>
    <width><copy src="screen()" trait="width"/><mult>0.525</mult></width>
    <height><copy src="me()" trait="width"/><mult>0.5</mult></height>
    <x><copy src="screen()" trait="width"/><mult>0.023</mult></x>
    <y><copy src="screen()" trait="height"/><sub src="me()" trait="height"/><div>2</div></y>
"""
    xml += image('Paper', 1, 255, '')
    xml += image('Ink', 2, 0, '_ink')
    xml += text('Driver', DRIVER, 1)
    for i, at in enumerate(SCORES):
        xml += text(f'Score{i}', at, 2)
    return xml + '</rect>\n'


def made(out):
    """Write only the two native menu prefabs and their original DDS sheets."""
    out = Path(out)
    images = out / 'textures/FCVault'
    menus = out / 'menus/prefabs/FCVault'
    tasks = [(images / f'{kind}{suffix}.dds', draw, kind)
             for kind in (BIRTH, COLD) for suffix, draw in (('', paper), ('_ink', writing))]
    tasks.extend((menus / f'{kind}.xml', panel, kind) for kind in (BIRTH, COLD))
    for path, _, _ in tasks:
        if path.exists():
            raise FileExistsError(path)
    for path, draw, kind in tasks:
        result = draw(kind)
        if isinstance(result, Image.Image):
            blob = dds(*result.size, result.tobytes('raw', 'BGRA'))
        else:
            blob = result.encode('ascii')
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as dest:
            dest.write(blob)
