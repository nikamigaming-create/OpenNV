"""What people wrote up on the road: notices from before the war, and names painted by hand since.

Both use signs of New Vegas with their own rust and holes. The Hoover Dam's plate carries the printed notices. Camp Guardian's
sign carries the names of houses: a green road sign that somebody painted over with a brush. The game keeps its models; only the
paint is changed, on the player's PC (see boards.py).
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .boards import CREAM, HOUSE, PLATE, SIDE, face, paint as road_paint, picture, records, SHEETS
from .records import SELF

FOLDER = 'FCTheLongHaul'
BRUSH = 'C:/Windows/Fonts/segoeprb.ttf'                 # handwriting that comes with Windows
PRINTS, FRONTS, HOUSES, MARKS, PAINT = SELF + 0x1600, SELF + 0x1400, SELF + 0x16a0, SELF + 0x1720, 0x40       # 0x1700 to 0x1707 is living ground

# Printed notices: each line with its share of the plate's height. The order 1, 3, 2 is how the night board is set.
NOTICES = {
    1: (('Dunn & Vela night board', .15), ('1   3   2', .36), ('ground   line   dynamo', .15)),
    2: (('Kingman', .24), ('Motor Court', .24), ('room 6', .2)),
    3: (('night service', .16), ('23.10  Kingman      west', .15), ('02.24  Relay Mesa   hold', .15), ('05.15  Amarillo     east', .15)),
    4: (('Avery', .24), ('cold store', .24), ('leave a bowl', .15)),
    5: (('Parish Post', .22), ('forwarding office', .18), ('night mail goes out at dawn', .12)),
    6: (('ferry intake', .2), ('4 ft', .44)),
    7: (('Flint Rescue', .3), ('nobody left below', .17)),
    8: (('county', .2), ('motor records', .24), ('passengers: file by name', .13)),
    9: (('west', .42), ('Kingman', .22)),
    10: (('east', .42), ('River', .22)),
}
# Names over the eight working doors, from before the war: small line, name, last line.
TRADES = (('light and power', 'Dunn & Vela', ''), ('Kingman', 'Motor Court', 'office'), ('Albuquerque', 'Night Office', 'tickets'), ("Avery's", 'Cold Store', 'use cellar door'),
          ('Parish', 'Sorting Room', 'mail in back'), ('intake', 'Relief Station', ''), ('Flint', 'Mine Rescue', 'first aid'), ('county', 'Motor Records', 'public entrance'))
# Who lives behind a cellar door now, by the room behind it.
LIVES = {'kitchen': ('Dispatch', 'coffee all night'), 'pantry': ("Avery's", 'mind the steps'), 'farm': ('Brick Farm', 'ring twice'), 'board': ('Westcott', 'rooms. no credit'),
         'lamps': ('Lamp oil', 'bring a bottle'), 'coal': ('House 17', 'night shift asleep'), 'game': ('Drivers', 'cards, hot meals')}

# The arrow and the word that hang on that plate: their place on it (x and z), and where the sheet has their picture. The arrow's lies on its side.
OVER = (((-12, 14, -1, 5), (.3, .742, .926, 1.), False), ((-8, 8, -10, -2), (.805, .993, .742, .997), True))

CUT = 'ABDOPQR04689'                                     # letters with an inside: a stencil needs a bridge there


def stencil(plate, seed):
    """The clean plate with a notice sprayed through a stencil."""
    base = picture(SHEETS[PLATE] + '.dds')
    left, top, right, bottom = (int(SIDE * part) for part in (.085, .085, .915, .485))
    mask = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(mask)
    gap = .07
    y = top + (bottom - top) * (1 - sum(share for _, share in plate) - gap * (len(plate) - 1)) / 2
    for words, share in plate:
        high = (bottom - top) * share
        size = int(high * 1.35)
        while face(size).getlength(words.upper()) > right - left:
            size -= 2
        font, words = face(size), words.upper()
        x = left if '  ' in words and words[0].isdigit() and words[1] != ' ' else (left + right - font.getlength(words)) / 2
        low, tall = font.getbbox('H')[1::2]
        rise = y + (high - tall + low) / 2 - low
        for c in words:
            wide = font.getlength(c)
            draw.text((x, rise), c, fill=255, font=font)
            if c in CUT:
                middle, bridge = x + wide / 2, max(2, size * .035)
                draw.rectangle((middle - bridge, rise + low - 2, middle + bridge, rise + tall + 2), fill=0)
            x += wide
        y += high + (bottom - top) * gap
    return base, sprayed(base, mask, (24, 23, 22), seed, soft=1.6)


def sprayed(base, mask, tone, seed, soft):
    ink = cv2.GaussianBlur(np.asarray(mask, 'f4') / 255, (0, 0), soft)
    grey = base.astype('f4').mean(2)
    rust = np.clip((base[..., 0].astype('f4') - base[..., 2] - 26) / 40, 0, 1)
    rough = grey - cv2.GaussianBlur(grey, (0, 0), 14)
    rng = np.random.default_rng(seed)
    flakes = cv2.resize(rng.standard_normal((SIDE // 7, SIDE // 7)).astype('f4'), (SIDE, SIDE), interpolation=cv2.INTER_CUBIC)
    kept = np.clip(.93 - .75 * rust - .03 * np.maximum(-rough, 0) - .8 * np.clip(flakes * 1.6 - 1.5, 0, 1), .06, .93)
    alpha = (ink * kept)[..., None]
    return base * (1 - alpha) + np.array(tone, 'f4') * np.clip(1 + rough / 120, .8, 1.15)[..., None] * alpha


def notice(lines, seed):
    _, done = stencil(lines, seed)
    # Two small pictures of that model hang on the plate, an arrow and a word. They get the bit of plate behind them, so nobody sees them.
    for (x0, x1, z0, z1), (u0, u1, v0, v1), lies in OVER:
        a, b, c, d = (round(SIDE * part) for part in ((x0 + 25) / 50, (x1 + 25) / 50, (15 - z1) / 30 * .564, (15 - z0) / 30 * .564))
        e, f, g, h = (round(SIDE * part) for part in (u0, u1, v0, v1))
        behind = done[c:d, a:b]
        if lies:
            behind = behind[::-1].transpose(1, 0, 2)
        done[g:h, e:f] = cv2.resize(behind, (f - e, h - g), interpolation=cv2.INTER_AREA)
    return Image.fromarray(np.clip(done, 0, 255).astype('u1'))


def cleared():
    """Camp Guardian's sign without a word on it."""
    base = picture(SHEETS[HOUSE] + '.dds')
    left, top, right, bottom = 60, 50, 895, 465
    part = base[top:bottom, left:right]
    grey = part.astype('f4').min(2)
    pale = grey - cv2.medianBlur(grey.clip(0, 255).astype('u1'), 91).astype('f4')
    mask = cv2.dilate((pale > 13).astype('u1') * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    smooth = cv2.inpaint(part, mask, 7, cv2.INPAINT_TELEA).astype('f4')
    grain = part.astype('f4') - cv2.GaussianBlur(part, (0, 0), 7)
    clean = (mask == 0)
    rng = np.random.default_rng(5)
    rows, cols = np.nonzero(~clean)
    good = np.argwhere(clean)
    # Grain from anywhere on the clean paint, in patches, so that no smooth stain shows where the letters were.
    for y in range(0, part.shape[0], 24):
        for x in range(0, part.shape[1], 24):
            here = np.s_[y:y + 24, x:x + 24]
            if clean[here].all():
                continue
            for _ in range(60):
                v, u = good[rng.integers(len(good))]
                patch = clean[v:v + 24, u:u + 24]
                if patch.shape == (24, 24) and patch.all():
                    break
            else:
                continue
            size = clean[here].shape
            grain[here] = np.where(clean[here][..., None], grain[here], grain[v:v + size[0], u:u + size[1]])
    soft = cv2.GaussianBlur(smooth, (0, 0), 7)
    base[top:bottom, left:right] = np.where(clean[..., None], part, np.clip(soft + grain, 0, 255)).astype('u1')
    return base


def house(words, seed):
    """A name and a line, painted with a brush that carried too much paint."""
    base, rng = cleared(), np.random.default_rng(seed)
    mask = Image.new('L', (SIDE, SIDE))
    for line, middle, most in zip(words, (170, 350), (170, 104), strict=True):
        size = most
        while (font := ImageFont.truetype(BRUSH, size)).getlength(line) > 730:
            size -= 2
        strip = Image.new('L', (SIDE, 2 * most + 40))
        ImageDraw.Draw(strip).text(((900 - font.getlength(line)) / 2 + rng.uniform(-25, 25), most + 20), line, fill=255, font=font, anchor='lm')
        strip = strip.rotate(rng.uniform(-3.2, 2.4), resample=Image.Resampling.BICUBIC, center=(450, most + 20))
        mask.paste(255, (0, middle - most - 20), strip)
    letters = np.asarray(mask) > 128
    draw = ImageDraw.Draw(mask)
    under = np.argwhere(letters[:-1] & ~letters[1:])
    for y, x in under[rng.choice(len(under), min(len(under), 17), replace=False)]:
        long = int(rng.exponential(17)) + 5
        draw.line((x, y - 2, x, min(y + long, 470)), fill=230, width=int(rng.integers(2, 5)))
    return Image.fromarray(np.clip(sprayed(base, mask, (206, 204, 192), seed, soft=.9), 0, 255).astype('u1'))


def catalog():
    """(number, name, kind, how its paint is made)"""
    for n in NOTICES:
        yield PRINTS + n, f'print{n:02d}', PLATE, lambda n=n: notice(NOTICES[n], 900 + n)
    for n, (small, name, last) in enumerate(TRADES, 1):
        yield FRONTS + n, f'front{n}', CREAM, lambda n=n, row=(small, name, last, None): road_paint(CREAM, (row,), 520 + n)
    for n, (room, words) in enumerate(LIVES.items()):
        yield HOUSES + n, f'cellar{room}', HOUSE, lambda n=n, words=words: house(words, 60 + n)

    from .stencils import marks
    for number, name, *_, words in marks():
        yield number, name, PLATE, lambda words=words, number=number: notice([(line, .8 if len(words) == 1 else .36) for line in words], number)


def generate():
    from .signs import MESH, TEX, dds
    for _, name, _, made in catalog():
        dds(made(), 'FCW' + name)
        (TEX / f'{name}.dds').unlink(missing_ok=True)
        (MESH / f'{name}.nif').unlink(missing_ok=True)


def definitions():
    from .signs import TEX
    signs = paints = b''
    for number, name, kind, _ in catalog():
        picture = TEX / f'FCW{name}.dds'
        if not picture.is_file():
            raise FileNotFoundError(f'{picture} is missing; run python -m worlds.crosscountry.build --signs')
        sign, paint = records(number, number + PAINT, 'FCW' + name, kind, FOLDER)
        signs, paints = signs + sign, paints + paint
    return signs, paints
