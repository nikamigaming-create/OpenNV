"""Goodsprings bedside chart. All the paper, pencil and specimen art is drawn here.

Inject clinic_chart.xml and fill FCVaultChart/Driver/string with the name the
patient just gave. The record carries no saved player name or dated details.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from key_envelope import BLUE, HAND, RUST, level, mask, polished, wrist
from license_card import dds
from waybill import SIGN, SIZE, clear, field, mark, place, sheet


INK = (28, 73, 72)
RULE = (52, 103, 97, 162)
PENCIL = (57, 52, 49, 210)
RED = (169, 55, 31)
DRIVER = (195, 365, 1015)


def seal(ink):
    """A little sunrise cut into the base of the clinic's green cross."""
    d = ImageDraw.Draw(ink)
    for radius, weight in ((81, 6), (71, 2)):
        d.ellipse((145 - radius, 123 - radius, 145 + radius, 123 + radius), outline=INK, width=weight)
    d.rectangle((124, 66, 166, 160), INK)
    d.rectangle((91, 99, 199, 137), INK)
    d.pieslice((106, 119, 184, 191), 180, 360, (240, 219, 171))
    d.pieslice((113, 126, 177, 190), 180, 360, RED)
    for y, half in ((154, 46), (164, 35), (174, 23)):
        d.line((145 - half, y, 145 + half, y), INK, 6)


def diagram():
    """A printed examination outline, filled in with a soft pencil and red wax."""
    ink = clear((465, 405))
    d = ImageDraw.Draw(ink)
    rng = np.random.default_rng(287)
    for x in range(19, 458, 35):
        d.line((x, 12, x, 392), (63, 89, 70, 43), 1)
    for y in range(20, 392, 35):
        d.line((16, y, 444, y), (63, 89, 70, 43), 1)
    # A second, faint trace at the edges of each stroke.
    def trace(*points, weight=4):
        ghost = np.asarray(points) + rng.integers(-4, 5, (4, 2))
        wrist(d, ghost, (59, 57, 55, 104), 2)
        wrist(d, points, PENCIL, weight)

    trace((92, 164), (68, 127), (116, 28), (215, 24))
    trace((215, 24), (306, 15), (377, 67), (375, 146))
    trace((375, 146), (375, 204), (335, 229), (314, 259))
    trace((314, 259), (297, 300), (336, 340), (402, 360))
    trace((92, 164), (89, 178), (74, 193), (59, 209))
    trace((59, 209), (50, 223), (69, 221), (78, 224), weight=3)
    trace((78, 224), (84, 239), (65, 238), (78, 247), weight=3)
    trace((78, 247), (68, 257), (88, 255), (82, 269), weight=3)
    trace((82, 269), (71, 298), (99, 303), (124, 298))
    trace((124, 298), (172, 291), (201, 278), (228, 245), weight=3)
    trace((157, 291), (173, 352), (144, 359), (110, 379))
    # Ear, jaw and neck.
    trace((226, 189), (232, 151), (285, 156), (273, 191))
    trace((273, 191), (260, 224), (227, 242), (228, 210), weight=3)
    trace((239, 187), (235, 169), (271, 168), (258, 192), weight=2)
    trace((241, 187), (250, 194), (229, 198), (243, 212), weight=3)
    trace((255, 226), (248, 272), (223, 330), (191, 364), weight=2)
    trace((301, 257), (302, 293), (307, 319), (344, 345), weight=2)
    trace((172, 280), (192, 275), (221, 249), (225, 223), weight=2)
    # Eye and nose, left deliberately anonymous.
    trace((94, 152), (116, 142), (134, 141), (151, 156), weight=5)
    trace((103, 173), (118, 165), (124, 169), (137, 179), weight=3)
    trace((109, 174), (118, 182), (128, 178), (138, 179), weight=2)
    trace((86, 216), (93, 212), (111, 218), (102, 204), weight=3)
    trace((78, 246), (89, 247), (99, 245), (110, 247), weight=2)
    for x, y, count, dx, dy in ((139, 296, 11, 5, -2), (322, 241, 8, 5, -7),
                                 (245, 229, 6, 3, -2), (112, 157, 6, 4, -1)):
        for i in range(count):
            xx = x + i * dx
            yy = y + i * dy
            d.line((xx, yy, xx + 11, yy + rng.integers(7, 16)), (64, 56, 38, 136), 2)
    # No path through the head or diagnosis. Just the circled site.
    for dx, dy, start, end in ((0, 0, 37, 380), (5, -3, 133, 455), (-2, 5, 170, 280)):
        d.arc((113 + dx, 65 + dy, 192 + dx, 126 + dy), start, end, RED, 4)
    for pts in ([(136, 80), (150, 101), (157, 105), (167, 112)],
                [(171, 77), (168, 87), (146, 98), (130, 114)],
                [(41, 25), (56, 34), (91, 48), (112, 72)],
                [(90, 68), (119, 72), (119, 79), (105, 49)]):
        wrist(d, pts, RED, 6)
    return ink


def record():
    ink = clear((1812, 826))
    d = ImageDraw.Draw(ink)
    d.rectangle((34, 25, 1776, 803), outline=RULE, width=2)
    for x in (1145, 1152):
        d.line((x, 26, x, 802), RULE, 2)
    seal(ink)
    mark(ink, (269, 48, 822, 36), 'GOODSPRINGS   /   CLINIC', colour=RUST, spacing=34)
    mark(ink, (265, 105, 830, 94), 'PATIENT RECORD', SIGN, INK, spacing=7)
    for y, weight in ((219, 5), (229, 2), (368, 4), (376, 2)):
        d.line((37, y, 1145, y), INK, weight)
    mark(ink, (73, 245, 119, 24), 'NAME', colour=RUST, spacing=20)
    d.line((219, 257, 1100, 257), RULE, 2)
    mark(ink, (74, 413, 303, 28), 'ON ARRIVAL', colour=RUST, spacing=18)
    d.line((402, 427, 641, 427), RULE, 2)
    for y in (565, 678, 746):
        d.line((66, y, 647, y), RULE, 2)
    writing = clear((613, 240))
    mark(writing, (9, 4, 574, 84), 'Brought in from', HAND, BLUE, slant=.09)
    mark(writing, (12, 112, 511, 93), 'the cemetery.', HAND, BLUE, slant=.1)
    wrist(ImageDraw.Draw(writing), [(181, 204), (237, 195), (432, 200), (510, 214)], BLUE, 4)
    ink.alpha_composite(writing.rotate(1.9, Image.Resampling.BICUBIC, expand=True), (73, 457))
    ink.alpha_composite(diagram(), (661, 384))
    return sheet(ink, (250, 232, 191), 901)


def gauze():
    """Three plies of square weave. Let the green packing show through small gaps."""
    size = (526, 509)
    rng = np.random.default_rng(432)
    y, x = np.ogrid[:size[1], :size[0]]
    fuzz = field(rng, size, 1)
    wash = field(rng, size, 33)
    u = x + 3.6 * np.sin(y / 72) + 2.7 * wash
    v = y + 4.7 * np.sin(x / 101) - 1.5 * wash
    side = np.minimum(u - 24, size[0] - 26 - u)
    end = np.minimum(v - 24, size[1] - 26 - v)
    edge = np.minimum(side, end)
    # Dark where threads cross, bright along the rolled cotton borders.
    across = np.sin(np.pi * v / 8.3) ** 2
    down = np.sin(np.pi * u / 8.8) ** 2
    alternate = np.cos(np.pi * u / 8.8) * np.cos(np.pi * v / 8.3)
    weave = np.maximum(across, down) + alternate * (across - down) * .5
    hem = 16 * np.exp(-((edge - 12) / 8) ** 2) - 27 * np.exp(-((edge - 26) / 5) ** 2)
    ridge = np.abs(u * .18 + v - 364)
    fold = 15 * np.exp(-ridge / 8) - 13 * np.exp(-np.abs(ridge - 15) / 8)
    brightness = 203 + 48 * weave + hem + fold + 12 * fuzz + 10 * wash
    rgb = brightness[:, :, None] * np.array([1.04, 1., .91])
    cloth = Image.fromarray(np.clip(rgb, 0, 255).astype('u1')).convert('RGBA')
    alpha = (215 + 84 * weave) * np.clip(edge + 3 * fuzz + 1, 0, 1)
    cloth.putalpha(Image.fromarray(np.clip(alpha, 0, 255).astype('u1')))
    d = ImageDraw.Draw(cloth)
    for _ in range(190):
        x0 = rng.integers(28, 495)
        y0 = rng.integers(28, 480)
        bright = rng.integers(190, 246)
        tint = (int(bright) + 9, int(bright), int(bright) - 20, 223)
        length = rng.integers(5, 23)
        if rng.random() > .5:
            y0 = 24 if rng.random() < .5 else 485
            sign = -1 if y0 == 24 else 1
            pts = [(x0, y0 - 8 * sign), (x0, y0), (x0 + 5, y0 + 4 * sign), (x0 + 10, y0 + length * sign)]
        else:
            x0 = 24 if rng.random() < .5 else 500
            sign = -1 if x0 == 24 else 1
            pts = [(x0 - 8 * sign, y0), (x0, y0), (x0 + 4 * sign, y0 + 5), (x0 + length * sign, y0 + 8)]
        wrist(d, pts, tint, 1)
    return cloth


def fragment(outline, creases, seed):
    """A torn edge, a flattened top and deep folds catching the light."""
    rng = np.random.default_rng(seed)
    size = (max(x for x, _ in outline) + 9, max(y for _, y in outline) + 9)
    edge = mask(size)
    ImageDraw.Draw(edge).polygon(outline, 255)
    ridge = mask(size)
    die = ImageDraw.Draw(ridge)
    for path in creases:
        die.line(path, 255, 5, joint='curve')
    stain = field(rng, size, 11)
    grit = field(rng, size, 1)
    pit = field(rng, size, 3)
    height = 9 * level(edge, 2.2) + 21 * level(edge, 8) + 10 * level(edge, 21)
    height -= 3 * level(ridge, 1.1) + 6 * level(ridge, 5)
    height += 3.6 * stain + .45 * pit + .068 * grit
    colour = np.array([105, 109, 117]) + (31 * stain + 13 * grit + 19 * pit)[:, :, None]
    colour -= 24 * level(ridge, 1.6)[:, :, None]
    return polished(height, colour, edge, 1)


def findings():
    cloth = gauze()
    # Each outline belongs to one crushed piece, never a whole cartridge.
    broad = fragment(
        [(9, 58), (16, 28), (33, 32), (36, 13), (46, 7), (62, 18), (77, 12),
         (92, 18), (110, 15), (126, 24), (144, 48), (138, 74), (123, 93),
         (108, 98), (96, 88), (74, 106), (55, 99), (49, 88), (31, 93),
         (23, 79), (25, 63)],
        [[(36, 12), (40, 38), (65, 47), (80, 68), (85, 97)],
         [(63, 43), (85, 34), (110, 39), (135, 70)],
         [(109, 89), (98, 67), (111, 58), (116, 39)],
         [(23, 60), (50, 61), (68, 73), (55, 92)]], 34)
    strip = fragment(
        [(7, 16), (52, 19), (76, 10), (93, 13), (125, 7), (115, 18), (99, 22),
         (86, 33), (48, 39), (35, 33), (22, 33)],
        [[(23, 21), (53, 29), (84, 23), (111, 16)]], 178)
    sliver = fragment(
        [(7, 8), (27, 15), (43, 13), (69, 40), (58, 45), (38, 29), (21, 28)],
        [[(24, 15), (41, 24), (58, 32)]], 372)
    chip = fragment([(10, 9), (29, 7), (36, 21), (23, 33), (7, 25)], [], 231)
    place(cloth, broad, (209, 207), 26, 6)
    place(cloth, strip, (312, 305), -27, 4)
    place(cloth, sliver, (351, 175), 64, 4)
    place(cloth, chip, (165, 297), 15, 3)
    for x, y, radius in ((213, 312, 6), (286, 198, 4), (245, 271, 3), (329, 221, 7),
                         (195, 324, 3), (163, 331, 2), (137, 271, 5), (306, 367, 5)):
        cut = chip.resize((2 * radius, 2 * radius), Image.Resampling.LANCZOS)
        place(cloth, cut, (x, y), x % 90, 1)
    return cloth


def tape():
    size = (211, 74)
    rng = np.random.default_rng(33)
    y, x = np.ogrid[:size[1], :size[0]]
    ridges = 9 * np.sin(y / 1.7) + 11 * field(rng, size, 1)
    warm = np.array([220, 184, 116]) + ridges[:, :, None]
    strip = Image.fromarray(np.clip(warm, 0, 255).astype('u1')).convert('RGBA')
    edge = np.minimum(x, size[0] - x) - np.abs(4 - (y % 8))
    strip.putalpha(Image.fromarray(np.where(edge < 1, 0, 162).astype('u1')))
    d = ImageDraw.Draw(strip)
    d.line((5, 2, 205, 2), (253, 234, 189, 205), 3)
    d.line((5, 71, 205, 71), (111, 78, 51, 158), 3)
    return strip


def packet():
    package = clear((580, 708))
    d = ImageDraw.Draw(package)
    d.rectangle((17, 16, 562, 691), outline=(224, 229, 192), width=2)
    d.line((17, 538, 563, 538), (228, 230, 194), 3)
    package = sheet(package, (83, 125, 113), 612)
    place(package, findings(), (290, 277), 2.8, 5)
    for centre in ((86, 90), (497, 454)):
        piece = tape().rotate(43, Image.Resampling.BICUBIC, expand=True)
        package.alpha_composite(piece, (centre[0] - piece.width // 2, centre[1] - piece.height // 2))
    slip = clear((538, 127))
    d = ImageDraw.Draw(slip)
    d.line((18, 104, 512, 104), RULE, 2)
    mark(slip, (101, 23, 408, 72), 'Lead removed', HAND, BLUE, slant=.11)
    d.rectangle((25, 34, 78, 87), outline=RUST, width=4)
    wrist(d, [(31, 54), (39, 72), (45, 78), (49, 79)], BLUE, 7)
    wrist(d, [(49, 79), (61, 58), (80, 32), (94, 18)], BLUE, 7)
    place(package, sheet(slip, (252, 236, 196), 780), (287, 610), 1.2, 3)
    return package


def paper():
    scene = clear(SIZE)
    folder = clear((1878, 880))
    d = ImageDraw.Draw(folder)
    d.rectangle((17, 14, 1858, 865), outline=(155, 102, 47), width=3)
    place(scene, sheet(folder, (204, 147, 80), 913), (1024, 507), -1.1, 6)
    place(scene, record(), (1024, 505), 0, 3)
    place(scene, packet(), (1576, 507), -4.2, 7)
    return scene


def panel():
    def fraction(trait, pixels):
        return (f'<{trait}><copy src="parent()" trait="width"/>'
                f'<mult>{pixels / SIZE[0]:.8f}</mult></{trait}>')

    x, y, width = DRIVER
    return f"""<rect name="FCVaultChart">
    <locus>&true;</locus><depth>38</depth>
    <width><copy src="screen()" trait="width"/><mult>0.525</mult></width>
    <height><copy src="me()" trait="width"/><mult>0.5</mult></height>
    <x><copy src="screen()" trait="width"/><mult>0.023</mult></x>
    <y><copy src="screen()" trait="height"/><sub src="me()" trait="height"/><div>2</div></y>
    <image name="Paper"><filename>FCVault\\clinic_chart.dds</filename><zoom>-1</zoom>
        <x>0</x><y>0</y><depth>1</depth><alpha>255</alpha><systemcolor>0</systemcolor>
        <red>255</red><green>255</green><blue>255</blue>
        {fraction('width', 2048)}{fraction('height', 1024)}
    </image>
    <text name="Driver"><depth>5</depth><font>1</font>
        {fraction('x', x)}{fraction('y', y)}{fraction('wrapwidth', width)}
        <red>27</red><green>51</green><blue>123</blue><systemcolor>0</systemcolor>
        <string></string>
    </text>
</rect>
"""


def made(out):
    out = Path(out)
    texture = out / 'textures/FCVault/clinic_chart.dds'
    prefab = out / 'menus/prefabs/FCVault/clinic_chart.xml'
    if texture.exists() or prefab.exists():
        raise FileExistsError('Clinic chart already present')
    data = dds(*SIZE, paper().tobytes('raw', 'BGRA'))
    for path, blob in ((texture, data), (prefab, panel().encode('ascii'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as dest:
            dest.write(blob)
