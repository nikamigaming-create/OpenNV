"""Our words on the game's own road signs.

The boards, their posts, rust, bullet holes and collision are New Vegas's. The player's PC takes the paint sheet of the
game's sign, clears its lettering, and puts ours there with the same wear. A texture record then gives the game's own
model the new paint, so no mesh of the game is copied and none of ours is needed.
"""
import io
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import lining
from .records import P, rec, sub

FACE = 'C:/Windows/Fonts/bahnschrift.ttf'                # the road lettering that comes with Windows
GREEN, CREAM, HOUSE, PLATE = 'green', 'cream', 'house', 'plate'       # the last two are painted by notices.py
SHEETS = {GREEN: 'textures\\clutter\\signnv\\nvhighwaysigns\\nv_highway_signs04', CREAM: 'textures\\architecture\\wasteland\\nv_signs_state',
          HOUSE: 'textures\\clutter\\campguardiansign\\campguardiansign', PLATE: 'textures\\clutter\\hooverdam\\hooverdamintsigns'}
MODELS = {GREEN: ('clutter\\signnv\\nvhighwaysigns\\nvsignhighwayjct164.nif', b'NVSignHighwayJCT164:0', (-160, -7, -12, 160, 10, 234)),
          CREAM: ('architecture\\wasteland\\nv_signstatenev.nif', b'NV_SignStateNev:0', (-112, -9, -12, 112, 8, 214)),
          HOUSE: ('clutter\\campguardiansign\\campguardiansign.nif', b'Box03:0', (-90, 4, 0, 90, 11, 170)),
          PLATE: ('clutter\\hooverdam\\hdintsignelev01.nif', b'HDIntSignElev01:0', (-25, -1, -15, 25, 0, 15))}
SIDE = 1024                                              # the sheets are 512 wide: twice that keeps our letters sharp
# Where the plates lie on a sheet: left, top, right, bottom. The green board carries two, the left one first.
PLATES = {GREEN: ((222, 40, 985, 470), (222, 548, 985, 975)), CREAM: ((36, 28, 760, 500),)}
HOLE = {GREEN: (733, 662), CREAM: (138, 192)}          # a hole on clean paint, away from any letter
INK = {GREEN: (176, 168, 154), CREAM: (38, 44, 96)}
AHEAD, LEFT, RIGHT = 2, -1, 1
PLAIN = ('quiet', 'war')                                # one pale plate; everything that points the way is green
SMALL = {'and', 'for', 'of', 'the', 'til', 'to', 'your'}


def picture(path):
    from ..inspector_files import read
    return np.array(Image.open(io.BytesIO(read(path))).convert('RGB').resize((SIDE, SIDE), Image.Resampling.LANCZOS))


def shot(paint, relief, kind):
    """One clean bullet hole of the game's sheet, set wherever its relief map has a dent."""
    away = np.abs(relief - np.median(relief, (0, 1))).max(2)
    x, y = HOLE[kind]
    size = 15
    stamp = paint[y - size:y + size + 1, x - size:x + size + 1].copy()
    down, over = np.mgrid[-size:size + 1, -size:size + 1]
    edge = np.clip((size - 1 - np.hypot(down, over)) / 4, 0, 1)
    layer, alpha = np.zeros_like(paint), np.zeros(paint.shape[:2], 'f4')
    count, _, boxes, middles = cv2.connectedComponentsWithStats((away > 55).astype('u1'))
    for i in range(1, count):
        cx, cy = middles[i].round().astype(int)
        inside = any(left + size < cx < right - size and top + size < cy < bottom - size for left, top, right, bottom in PLATES[kind])
        if boxes[i][cv2.CC_STAT_AREA] < 40 or not inside:
            continue
        spot = np.s_[cy - size:cy + size + 1, cx - size:cx + size + 1]
        alpha[spot], layer[spot] = np.maximum(alpha[spot], edge), stamp
    return layer, alpha[..., None]


@lru_cache(None)
def sheet(kind):
    """The game's paint without its lettering, and the bullet holes that go back over ours."""
    paint, relief = picture(SHEETS[kind] + '.dds'), picture(SHEETS[kind] + '_n.dds').astype(int)
    holes = shot(paint, relief, kind)
    for left, top, right, bottom in PLATES[kind]:
        part = paint[top:bottom, left:right]
        r, g, b = (cv2.GaussianBlur(part[..., i], (0, 0), 1.5).astype(int) for i in range(3))
        letters = (np.maximum(r, b) > 62) | (r > g + 9) & (r > 50) | (b > g + 7) if kind == GREEN else b > r + 3
        mask = cv2.dilate(letters.astype('u1') * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
        filled = mask > 0
        # Smooth paint under the letters, then the grain of the clean paint beside them.
        smooth = cv2.inpaint(part, mask, 9, cv2.INPAINT_TELEA).astype('f4')
        soft = cv2.GaussianBlur(smooth, (0, 0), 6)
        grain = part.astype('f4') - cv2.GaussianBlur(part, (0, 0), 6)
        grain[filled] = 0
        for shift in range(40, right - left, 40):        # borrow it from the nearest clean paint in the same row
            missing = filled & (np.abs(grain).sum(2) == 0)
            if not missing.any():
                break
            for way in (shift, -shift):
                grain[missing] = np.roll(grain, way, 1)[missing]
                missing = filled & (np.abs(grain).sum(2) == 0)
        part[filled] = np.clip(soft + grain, 0, 255)[filled]
    return paint, *holes


@lru_cache(None)
def face(size, weight='Bold'):
    font = ImageFont.truetype(FACE, size)
    font.set_variation_by_name(weight)
    return font


def _line(draw, box, words, most, spread=0.):
    """One line of capitals or a name, as large as its box allows, in the middle of it."""
    left, top, right, bottom = box
    size = most
    while True:
        font = face(size)
        gap = spread * size
        wide = sum(font.getlength(c) for c in words) + gap * (len(words) - 1)
        low, high = font.getbbox('Hg' if any(c.islower() for c in words) else 'H')[1::2]
        if wide <= right - left and high - low <= bottom - top or size <= 14:
            break
        size -= 2
    x, y = left + (right - left - wide) / 2, top + (bottom - top - high + low) / 2 - low
    for c in words:
        draw.text((x, y), c, fill=255, font=font)
        x += font.getlength(c) + gap


def _arrow(draw, middle, way, size):
    """The game's own kind of arrow: a plain head on a straight stem."""
    head = np.array([(0, -1), (.62, -.18), (.24, -.3), (.18, 1), (-.18, 1), (-.24, -.3), (-.62, -.18)]) * size
    turn = {AHEAD: 0, LEFT: -np.pi / 2, RIGHT: np.pi / 2}[way]
    c, s = np.cos(turn), np.sin(turn)
    draw.polygon([(middle[0] + x * c - y * s, middle[1] + x * s + y * c) for x, y in head], fill=255)


def paint(kind, plates, seed):
    """A whole sheet with our words. Each plate is (small line, name, last line, arrow or None)."""
    base, before, dents = sheet(kind)
    mask = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(mask)
    for (left, top, right, bottom), (small, name, last, way) in zip(PLATES[kind], plates, strict=True):
        wide, high = right - left, bottom - top
        x0, x1 = left + wide * .05, right - wide * .05
        if way is not None:
            room = wide * .2
            _arrow(draw, (left + room * .6 if way == LEFT else right - room * .6, top + high * .5), way, high * .3 if way == AHEAD else wide * .1)
            x0, x1 = (x0 + room, x1) if way == LEFT else (x0, x1 - room)
        lines = split(name, x1 - x0, high * (.3 if small or last else .4))
        rows = ([(small.upper(), .15, .12)] if small else []) + [(line, .3 if len(lines) == 1 else .24, 0) for line in lines] + ([(last.upper(), .13, .12)] if last else [])
        gap = .06
        y = top + high * (1 - sum(row[1] for row in rows) - gap * (len(rows) - 1)) / 2
        for words, share, spread in rows:
            _line(draw, (x0, y, x1, y + high * share), words, int(high * share * 1.35), spread)
            y += high * (share + gap)
    ink = cv2.GaussianBlur(np.asarray(mask, 'f4') / 255, (0, 0), 1.1)
    grey = base.mean(2).astype('f4')
    rough = grey - cv2.GaussianBlur(grey, (0, 0), 14)
    noise = np.random.default_rng(seed).standard_normal((SIDE // 8, SIDE // 8)).astype('f4')
    flakes = cv2.resize(noise, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC) + .35 * cv2.resize(np.random.default_rng(seed + 1).standard_normal((SIDE // 3, SIDE // 3)).astype('f4'), (SIDE, SIDE))
    # Paint comes off where the plate under it is dark with rust, and here and there of itself.
    kept = np.clip(1.1 - .05 * np.maximum(-rough, 0) - .9 * np.clip(flakes * 1.6 - 1.2, 0, 1), .08, .9)
    alpha = (ink * kept)[..., None]
    tone = np.array(INK[kind], 'f4') * np.clip(1 + rough / 90, .7, 1.2)[..., None]
    done = base * (1 - alpha) + tone * alpha
    # The holes shot through the plate go through our letters as well.
    return with_holes(done, before, dents)


def with_holes(paint, old, holes):
    return Image.fromarray(np.clip(paint * (1 - holes) + old * holes, 0, 255).astype('u1'))


def split(name, wide, high):
    """A long name on two lines, as road signs do it."""
    words = name.split()
    font = face(int(high))
    if len(words) < 2 or font.getlength(name) <= wide:
        return [name]
    return min(([' '.join(words[:k]), ' '.join(words[k:])] for k in range(1, len(words))), key=lambda two: max(map(font.getlength, two)))


def told(words):
    """Capitals become the mixed letters of a road sign. Names that are mixed already stay."""
    if words != words.upper():
        return words
    return ' '.join(w.lower() if i and w.lower() in SMALL else w.capitalize() for i, w in enumerate(' '.join(words.split()).split()))


def board(seed, tag, name, line, sort, arrow):
    """The kind of the game's sign that suits these words, and its new paint."""
    if sort in PLAIN:
        return CREAM, paint(CREAM, ((tag, told(name), line, arrow or None),), seed)
    return GREEN, paint(GREEN, (('', told(name), '', arrow or None), (tag, told(line), '', None)), seed)


def records(form, skin, name, kind, folder):
    """The game's own model under our name, and the paint it wears. What stands by a road gets a back of bare metal."""
    model, part, bounds = MODELS[kind]
    dress = P('<I', 1) + P('<I', len(part)) + part + P('<II', skin, 0)
    wear = rec('TXST', skin, sub('EDID', name + 'Paint') + sub('OBND', bytes(12)) + sub('TX00', f'{folder}\\{name}.dds') +
               sub('TX01', SHEETS[kind].removeprefix('textures\\') + '_n.dds') + sub('DNAM', bytes(2)))
    return rec('STAT', form, sub('EDID', name) + sub('OBND', P('<6h', *bounds)) + sub('MODL', model if kind == PLATE else lining.path(model)) + sub('MODS', dress)), wear
