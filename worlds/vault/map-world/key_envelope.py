"""The Goodsprings property envelope, with original paper, key and enamel art.

The Route field is blank until the clinic supplies the driver's account.
The whole overlay is a single two-to-one image and one native text tile.
"""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from license_card import dds
from waybill import SIZE, TYPE, clear, field, mark, place, sheet


BLUE = (27, 51, 123)
RUST = (147, 52, 28)
BROWN = (71, 45, 30)
BRASS = (201, 153, 75)
TEAL = (27, 117, 116)
CREAM = (255, 235, 185)
STEEL = (157, 169, 168)
ROUTE = (199, 782, 1650)
HAND = 'segoeprb.ttf'


def wrist(draw, points, colour=BLUE, weight=6):
    """Join cubic strokes without sharp corners."""
    t = np.linspace(0, 1, 44)[:, None]
    a, b, c, d = np.asarray(points)
    path = (1-t)**3 * a + 3 * t * (1-t)**2 * b + 3 * t**2 * (1-t) * c + t**3 * d
    draw.line([tuple(p) for p in path], colour, weight, joint='curve')


def duffel(note):
    """The doctor's sketch on the back of the receipt."""
    draw = ImageDraw.Draw(note)
    for pts, weight in (
        ([(608, 249), (658, 275), (686, 266), (723, 213)], 6),
        ([(690, 221), (722, 206), (728, 195), (721, 241)], 5),
        ([(737, 220), (732, 141), (753, 131), (839, 141)], 6),
        ([(839, 141), (867, 144), (883, 165), (879, 219)], 5),
        ([(734, 216), (768, 229), (826, 226), (884, 217)], 6),
        ([(777, 144), (776, 102), (820, 89), (819, 142)], 6),
        ([(787, 139), (781, 113), (818, 95), (829, 144)], 4),
        ([(754, 153), (792, 149), (829, 149), (858, 160)], 3),
        ([(844, 143), (825, 159), (839, 197), (841, 224)], 4),
        ([(837, 155), (872, 149), (878, 175), (875, 213)], 3),
        ([(735, 237), (751, 233), (817, 235), (876, 229)], 3),
    ):
        wrist(draw, pts, weight=weight)
    for x in (767, 810):
        draw.line([(x, 146), (x - 3, 218), (x + 6, 216), (x + 7, 142)], BLUE, 3)
    draw.rectangle((784, 172, 798, 184), outline=BLUE, width=3)


def reminder():
    ink = clear((923, 328))
    draw = ImageDraw.Draw(ink)
    for y in (125, 245):
        draw.line((27, y, 895, y), (56, 99, 112, 93), 2)
    mark(ink, (50, 40, 735, 91), 'Keys in the duffel', HAND, BLUE, slant=.10)
    mark(ink, (52, 159, 611, 89), 'by the front door.', HAND, BLUE, slant=.12)
    wrist(draw, [(284, 263), (346, 251), (567, 250), (588, 260)], weight=5)
    wrist(draw, [(345, 273), (400, 262), (482, 274), (556, 264)], weight=3)
    duffel(ink)
    return sheet(ink, (244, 232, 195), 982)


def docket():
    ink = clear((1788, 208))
    draw = ImageDraw.Draw(ink)
    draw.rounded_rectangle((13, 12, 1774, 195), 9, outline=RUST, width=3)
    mark(ink, (47, 27, 377, 24), 'FOUND WITH YOU', colour=RUST, spacing=25)
    draw.line((455, 40, 1738, 40), RUST, 2)
    return sheet(ink, (254, 234, 187), 124)


def property_file():
    """Kraft stock, a gummed seam and the double fold of the wallet flap."""
    ink = clear((1860, 877))
    draw = ImageDraw.Draw(ink)
    draw.line((53, 29, 53, 822), (115, 63, 21, 98), 2)
    for i in range(9, 834, 15):
        draw.line((30, i, 30, i + 6), (246, 194, 111), 3)
    for x, colour in ((0, (72, 36, 12, 84)), (4, (252, 225, 152, 198))):
        draw.line([(1798+x, 3), (1667+x, 136), (1667+x, 738), (1804+x, 875)], colour, 4)
        draw.line((65, 8+x, 1324, 872+x), colour, 2)
    mark(ink, (91, 48, 489, 28), 'GOODSPRINGS   /   CLINIC', colour=BROWN, spacing=23)
    mark(ink, (640, 44, 286, 32), 'No.  048317', TYPE, RUST)
    draw.line((87, 93, 929, 93), BROWN, 4)
    mark(ink, (88, 109, 840, 102), 'PATIENT PROPERTY', 'impact.ttf', BROWN, spacing=8)
    draw.line((87, 225, 929, 225), BROWN, 4)
    draw.line((87, 235, 929, 235), BROWN, 2)
    return sheet(ink, (207, 157, 94), 83)


def string_tie():
    """The red paper discs and crossed waxed cord of the envelope closure."""
    tie = clear((394, 188))
    draw = ImageDraw.Draw(tie)
    for x in (78, 316):
        for radius, colour in ((64, (99, 43, 21)), (61, (194, 78, 42)), (57, (151, 48, 20)),
                               (52, (171, 59, 27)), (24, (84, 43, 24)), (22, (235, 180, 93)),
                               (18, (179, 108, 43)), (14, (250, 218, 154)), (10, (69, 43, 23))):
            draw.ellipse((x - radius, 85 - radius, x + radius, 85 + radius), colour)
        draw.arc((x - 57, 27, x + 57, 142), 184, 286, (235, 126, 66), 3)
    for off, colour, weight in ((4, (78, 43, 25), 8), (1, (201, 153, 90), 8),
                                (-1, (245, 221, 159), 5), (-2, (248, 238, 206), 2)):
        for sign in (-1, 1):
            draw.line([(87, 85 + 40 * sign + off), (309, 85 - 40 * sign + off)], colour, weight)
        draw.arc((39, 45 + off, 119, 125 + off), 78, 282, colour, weight)
        draw.arc((273, 45 + off, 354, 125 + off), 260, 101, colour, weight)
        wrist(draw, [(287, 62 + off), (226, 114 + off), (225, 178 + off), (125, 163 + off)],
              colour, weight)
    return tie


def cover(scene):
    place(scene, property_file(), (1024, 509), 0, 7)
    place(scene, string_tie(), (1710, 546), -4, 5)
    place(scene, reminder(), (626, 510), 3.4, 4)
    # A translucent piece of yellowed paper tape across the note.
    tape = clear((304, 65))
    draw = ImageDraw.Draw(tape)
    notches = [(5 if t % 8 else 0, t) for t in range(64, -1, -4)]
    draw.polygon(notches + [(303 - x, 64 - y) for x, y in notches], (218, 173, 89, 135))
    draw.line((8, 3, 298, 2), (255, 242, 194, 135), 3)
    draw.line((11, 61, 297, 62), (107, 70, 25, 110), 2)
    scene.alpha_composite(tape.rotate(-6, Image.Resampling.BICUBIC, expand=True), (462, 300))
    place(scene, docket(), (1024, 823), 0, 2)


def mask(size):
    return Image.new('L', size)


def level(region, radius=0):
    if radius:
        region = region.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(region, dtype=np.float32) / 255


def scratches(size, rng):
    """A few deep cuts and many small parallel scuffs from the lock."""
    w, h = size
    scratches = mask(size)
    pen = ImageDraw.Draw(scratches)
    for _ in range(w * 2):
        x = rng.integers(0, w)
        y = rng.integers(0, h)
        span = int(3 + 10 * rng.exponential())
        dy = int(span * rng.normal(0, .5))
        pen.line((x, y, x + span, y + dy), int(rng.integers(44, 196)))
    return level(scratches, .45)


def polished(profile, colours, edge, metal):
    """Light the actual bevels, grooves, split ring and raised enamel."""
    dy, dx = np.gradient(profile)
    length = np.sqrt(1 + dx * dx + dy * dy)
    diffuse = np.clip((.49 + .41 * dx + .72 * dy) / length, -.35, 1)
    rx = -2 * dx / (length * length)
    ry = -2 * dy / (length * length)
    # Reflect a bright window and a strip of the darker tabletop in the key.
    bright = np.exp(-((ry + .28 * rx + .59) / .16) ** 2)
    dark = np.exp(-((ry - .32 * rx - .38) / .21) ** 2)
    rim = np.exp(-((rx + .22 * ry + .74) / .16) ** 2)
    tone = .57 + .67 * diffuse + metal * (.52 * bright - .29 * dark)
    shine = (92 * bright + 75 * rim) * (.3 + .7 * metal)
    pixels = np.clip(colours * tone[:, :, None] + shine[:, :, None], 0, 255)
    image = Image.fromarray(pixels.astype('u1')).convert('RGBA')
    image.putalpha(edge)
    return image


def enamel(edge, face, typeface, hole, seed, channel=None):
    """Build the metal relief from the stamp, inlay, lettering and keyway."""
    rng = np.random.default_rng(seed)
    eye = mask(edge.size)
    bearing = mask(edge.size)
    x, y = hole
    ImageDraw.Draw(eye).ellipse((x - 13, y - 13, x + 13, y + 13), 255)
    ImageDraw.Draw(bearing).ellipse((x - 23, y - 23, x + 23, y + 23), 255)
    ImageDraw.Draw(edge).ellipse((x - 13, y - 13, x + 13, y + 13), 0)
    cut = scratches(edge.size, rng)
    grit = field(rng, edge.size, 1)
    chips = field(rng, edge.size, 4)
    stains = field(rng, edge.size, 29)
    cloud = field(rng, edge.size, 72)
    yy, xx = np.ogrid[:edge.height, :edge.width]
    safe = level(face, 8)
    flake = (chips + .25 * grit + .2 * stains + (1 - safe) * 1.5) > 1.27
    glaze = level(face) * (1 - level(bearing)) * (1 - flake)
    lettering = level(typeface) * glaze
    height = 11 * level(edge, 6) + 5 * level(edge, 2) + 3 * level(face, 5)
    height += 6 * level(bearing, 3) - 12 * level(eye, 3) + 2 * level(typeface, 1.7)
    height += .7 * cloud + .26 * stains + .07 * chips + .026 * grit - .43 * cut
    height -= flake * level(face) * .85
    # A broad reflection breaks up the patina without hiding the numbers.
    band = np.sin(xx * .032 + yy * .012 + cloud * .34)
    rough = 1 + .06 * chips + .08 * grit + .12 * stains + .18 * cloud - .3 * cut
    brass = np.array(BRASS) * (rough + .19 * band)[:, :, None]
    if channel is not None:
        height -= 7 * level(channel, 3)
        brass *= 1 - .46 * level(channel)[:, :, None]
    pigment = np.array(TEAL) * (1 + .08 * chips + .05 * grit + .13 * cloud + .12 * band)[:, :, None]
    colour = brass + (pigment - brass) * glaze[:, :, None]
    colour += (np.array(CREAM) - colour) * lettering[:, :, None]
    relief = polished(height, colour, edge, 1 - .82 * glaze)
    # The edge is solid brass. Lay the top over the dark exposed thickness.
    result = clear(edge.size)
    for dy, shade in ((10, (73, 42, 12)), (7, (141, 88, 32)), (3, (97, 55, 21))):
        result.paste(shade, (3, dy, edge.width + 3, edge.height + dy), edge)
    result.alpha_composite(relief)
    return result


def ignition():
    """Rounded rectangular bow and four cuts match the Fleet 77 key model."""
    size = (746, 318)
    edge, face, channel = (mask(size) for _ in range(3))
    die = ImageDraw.Draw(edge)
    die.rounded_rectangle((30, 34, 338, 278), 68, fill=255)
    die.polygon([(264, 105), (666, 105), (681, 132), (665, 174), (264, 174)], 255)
    for start, drop in ((355, 29), (440, 54), (503, 33), (596, 48)):
        die.polygon([(start - 10, 167), (start, 172 + drop), (start + 28, 172 + drop),
                     (start + 48, 168)], 255)
    die.rectangle((323, 90, 353, 191), 255)
    ImageDraw.Draw(channel).rounded_rectangle((353, 124, 686, 139), 6, fill=255)
    ImageDraw.Draw(face).rounded_rectangle((48, 52, 320, 260), 51, fill=255)
    label = clear(size)
    mark(label, (132, 92, 143, 124), '77', 'impact.ttf', CREAM, slant=.08)
    return enamel(edge, face, label.getchannel('A'), (84, 156), 2277, channel)


def tag():
    size = (334, 424)
    edge, face = mask(size), mask(size)
    outline = ((167, 6), (214, 21), (306, 125), (306, 292), (217, 382),
               (167, 397), (117, 382), (28, 292), (28, 125), (120, 21))
    for plate, scale in ((edge, 1), (face, .904)):
        ImageDraw.Draw(plate).polygon([(167 + (x - 167) * scale, 202 + (y - 202) * scale)
                                       for x, y in outline], 255)
    edge = edge.filter(ImageFilter.GaussianBlur(8)).point(lambda v: 255 if v >= 127 else 0)
    face = face.filter(ImageFilter.GaussianBlur(6)).point(lambda v: 255 if v >= 127 else 0)
    label = clear(size)
    mark(label, (97, 101, 140, 27), 'FLEET', colour=CREAM, spacing=14)
    mark(label, (76, 159, 181, 127), '77', 'impact.ttf', CREAM, slant=.12)
    draw = ImageDraw.Draw(label)
    draw.line((77, 142, 257, 142), CREAM, 4)
    draw.line((99, 305, 235, 305), CREAM, 4)
    draw.line((123, 317, 211, 317), CREAM, 3)
    return enamel(edge, face, label.getchannel('A'), (167, 44), 933)


def ring(front):
    """Split the steel ring at the two eyelets to thread it through the brass."""
    yy, xx = np.ogrid[-108:109, -116:117]
    radial = (np.hypot(xx / 91, yy / 80) - 1) * 85
    upper = (yy < 0) | ((xx < 0) & (yy < 46))
    if front:
        path = upper
    else:
        path = ~upper
    height = np.sqrt(np.maximum(0, 8 ** 2 - radial ** 2))
    height += 3 * np.cos(xx / 22) + 2 * np.sin(yy / 17)
    colour = np.array(STEEL) * (1 + .28 * np.cos(xx / 9) - .08 * np.sin(yy / 17))[:, :, None]
    alpha = np.clip(8.5 - np.abs(radial), 0, 1) * path
    return polished(height, colour, Image.fromarray((alpha * 255).astype('u1')), 1)


def hang(scene, piece, pivot, target, degrees):
    angle = degrees * pi / 180
    x = piece.width / 2 - pivot[0]
    y = piece.height / 2 - pivot[1]
    centre = (target[0] + x * cos(angle) + y * sin(angle),
              target[1] - x * sin(angle) + y * cos(angle))
    place(scene, piece, centre, degrees, 9)


def paper():
    scene = clear(SIZE)
    cover(scene)
    place(scene, ring(False), (1230, 236), 0, 5)
    hang(scene, ignition(), (84, 156), (1321, 236), -17)
    hang(scene, tag(), (167, 44), (1155, 282), 20)
    place(scene, ring(True), (1230, 236), 0, 3)
    return scene


def panel():
    def offset(trait, pixels):
        return (f'<{trait}><copy src="parent()" trait="width"/>'
                f'<mult>{pixels / SIZE[0]:.8f}</mult></{trait}>')

    x, y, width = ROUTE
    return f"""<rect name="FCVaultEnvelope">
    <locus>&true;</locus><depth>38</depth>
    <width><copy src="screen()" trait="width"/><mult>0.525</mult></width>
    <height><copy src="me()" trait="width"/><mult>0.5</mult></height>
    <x><copy src="screen()" trait="width"/><mult>0.023</mult></x>
    <y><copy src="screen()" trait="height"/><sub src="me()" trait="height"/><div>2</div></y>
    <image name="Paper"><filename>FCVault\\key_envelope.dds</filename><zoom>-1</zoom>
        <x>0</x><y>0</y><depth>1</depth><alpha>255</alpha><systemcolor>0</systemcolor>
        <red>255</red><green>255</green><blue>255</blue>
        {offset('width', 2048)}{offset('height', 1024)}
    </image>
    <text name="Route"><depth>5</depth><font>1</font>
        {offset('x', x)}{offset('y', y)}{offset('wrapwidth', width)}
        <red>27</red><green>51</green><blue>123</blue><systemcolor>0</systemcolor>
        <string></string>
    </text>
</rect>
"""


def made(out):
    """Write a single original DDS stock and its native menu into a new stage."""
    out = Path(out)
    texture = out / 'textures/FCVault/key_envelope.dds'
    prefab = out / 'menus/prefabs/FCVault/key_envelope.xml'
    if texture.exists() or prefab.exists():
        raise FileExistsError('Property envelope already present')
    data = dds(*SIZE, paper().tobytes('raw', 'BGRA'))
    for path, blob in ((texture, data), (prefab, panel().encode('ascii'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as dest:
            dest.write(blob)
