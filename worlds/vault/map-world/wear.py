"""Clothes of their own for whoever has a part: cut like garments of New Vegas, in cloth we dye, stain and print ourselves.

The cloth is made from the player's own game while building. Every garment is an ordinary thing that can be worn, sold and mended.
"""
import io, struct
from collections import namedtuple
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from build import dds, nif, noise                                       # before shapes, which would find the vault's own builder
import faces, shapes
from wastes.crosscountry.records import rec, sub

P, OWN, FOLDER = struct.pack, 1 << 24, r'OpenNV\Wear'
FIRST, CLOTH = 0xE60, 0xE6C                                             # numbers of the garments, and of their cloth
SIDE = 1024

# --- the dyer's tools. A place in the cloth is (left, top, right, bottom), each from 0 to 1.
def _part(cloth, place): h, w = cloth.shape[:2]; a, b, c, d = place; return slice(int(b * h), int(d * h)), slice(int(a * w), int(c * w))

def dyed(cloth, colour, place=(0, 0, 1, 1), depth=1., contrast=1.):
    """New colour, the old folds and wear."""
    part = _part(cloth, place); old = cloth[part]; grey = old.mean(2, keepdims=True); mean = max(float(np.median(grey)), 12.); shade = np.clip(grey / mean, 0, 2.4) ** contrast
    cloth[part] = old * (1 - depth) + np.clip(shade * np.array(colour, np.float32), 0, 255) * depth

def stained(cloth, colour, seed, much=.45, depth=.6, place=(0, 0, 1, 1)):
    """Grease, sauce, oil: blotches that follow no seam."""
    part = _part(cloth, place); old = cloth[part]; n = noise(SIDE, seed, 7); n = cv2.resize(n, old.shape[1::-1]); spot = np.clip((n - np.quantile(n, 1 - much)) / (n.std() * .8), 0, 1)[..., None] * depth
    cloth[part] = old * (1 - spot) + old * np.array(colour, np.float32) / 128 * spot

def checked(cloth, colour, place, across=22, depth=.5):
    """A woven check over what is there."""
    part = _part(cloth, place); old = cloth[part]; h, w = old.shape[:2]; band = lambda n: ((np.arange(n) * across / SIDE % 1) < .42).astype(np.float32); hit = (band(h)[:, None] + band(w)[None]) / 2
    cloth[part] = old * (1 - hit[..., None] * depth) + old.mean(2, keepdims=True) * np.array(colour, np.float32) / 90 * hit[..., None] * depth

def printed(cloth, words, place, colour, ground=None, turn=0, size=.8):
    """Words in worn paint, or on a sewn patch when it has a ``ground``."""
    part = _part(cloth, place); h, w = cloth[part].shape[:2]; big = Image.new('L', (w, h) if not turn else (h, w)); draw = ImageDraw.Draw(big); rows = words.split('\n'); tall = int(big.height * size / len(rows))
    while tall > 5 and max(draw.textlength(r, ImageFont.truetype('arialbd.ttf', tall)) for r in rows) > big.width * .9: tall -= 1
    font = ImageFont.truetype('arialbd.ttf', tall)
    for k, row in enumerate(rows): draw.text((big.width / 2, big.height * (k + .5) / len(rows)), row, 255, font, 'mm')
    ink = np.asarray(big.rotate(turn, expand=True).resize((w, h)), np.float32)[..., None] / 255; worn = np.clip(cv2.resize(noise(SIDE, len(words), 7), (w, h)) * 2.6 - .55, .25, 1)[..., None]; old = cloth[part]; fold = np.clip(old.mean(2, keepdims=True) / max(old.mean(), 1), .5, 1.5)
    if ground: fold = .75 + .5 * cv2.resize(noise(SIDE, 4, 7), (w, h))[..., None]; old = np.array(ground, np.float32) * fold; old[[0, 1, 2, -1, -2, -3]] *= .45; old[:, [0, 1, 2, -1, -2, -3]] *= .45
    cloth[part] = old * (1 - ink * worn) + np.array(colour, np.float32) * np.clip(fold, .7, 1.2) * ink * worn

SIGN = 'THE\nLONG HAUL'
def _bag(c): dyed(c, (74, 70, 52)); printed(c, SIGN, (.24, .42, .72, .74), (222, 196, 128), (96, 34, 24))
def _cook(c): dyed(c, (132, 126, 110), (.08, 0, .7, .8), contrast=.7); stained(c, (104, 84, 56), 3, .5, .8, (.08, 0, .7, .8)); stained(c, (108, 48, 34), 9, .1, .8, (.08, 0, .7, .5)); dyed(c, (58, 60, 70), (.67, .3, 1, 1))
def _rag(c): dyed(c, (140, 124, 88), contrast=.6); stained(c, (106, 88, 62), 5, .5, .8)
def _shop(c): dyed(c, (92, 40, 30)); dyed(c, (92, 40, 30), (.5, .02, .82, .2), contrast=.12); printed(c, SIGN, (.54, .04, .78, .2), (226, 204, 150)); stained(c, (44, 36, 32), 8, .4, .85)
def _shopman(c): _shop(c); dyed(c, (62, 30, 24), (.05, .12, .32, .23), contrast=.1)
def _plaid(c): dyed(c, (44, 52, 38), (.08, 0, .82, .8), contrast=.8); checked(c, (24, 20, 18), (.08, 0, .66, .8), 30, .7); checked(c, (24, 20, 18), (.66, 0, .82, .3), 30, .7); dyed(c, (62, 48, 34), (.66, .3, 1, 1))
def _dark(c): dyed(c, (38, 40, 48))
def _dress(c):
    red = np.clip((c[..., 0] - c[..., 2] * 1.12) / 24, 0, 1) * np.clip((c.mean(2) - 45) / 30, 0, 1); grey = c.mean(2, keepdims=True) / 118; new = grey * np.array((52, 104, 100), np.float32); c += (new - c) * red[..., None]
def _suit(c): dyed(c, (78, 68, 42), contrast=.8); stained(c, (58, 40, 28), 21, .35, .8)
def _shirt(c): dyed(c, (44, 50, 70), (0, 0, 1, .37)); dyed(c, (44, 50, 70), (.6, .33, .86, .7)); dyed(c, (58, 42, 36), (0, .41, .62, 1)); checked(c, (150, 146, 130), (0, 0, .64, .37), 14, .4)
def _vest(c): dyed(c, (44, 34, 32), (.48, .05, 1, .92)); dyed(c, (52, 38, 30), (0, .35, .5, 1))
def _cap(colour, words, ink):
    """``words`` has to look the same in a mirror: both sides of the cap show the same half of the cloth."""
    def paint(c): dyed(c, colour, (.76, 0, 1, .27)); printed(c, words, (.82, .045, .94, .1), ink)
    return paint

# name, the garment it is cut like, how it is painted by picture, and its worth: caps, health, weight, protection
Wear = namedtuple('Wear', 'name cut paints worth')
WEAR = {'cook': Wear("Skillet's Whites", 0x0EF1CC, {'suspender_d1': _cook, 'bandana': _dark}, (12, 100, 2., 1)), 'rag': Wear("Skillet's Rag", 0x073D57, {'bandanared': _rag}, (3, 20, .5, 0)),
        'shop': Wear('Long Haul Coveralls', 0x13F80F, {'robcojumpsuit': _shop, 'robcojumpsuitmale': _shopman, 'robcojumpsuitfemale': _shop}, (40, 150, 2., 3)),
        'plaid': Wear("Tully's Road Clothes", 0x0EF1CB, {'suspender_d': _plaid, 'overall_d': _plaid, 'bandana': _dark, 'bag_01': _bag}, (30, 150, 2., 2)), 'tullycap': Wear("Tully's Cap", 0x028FF9, {'prewarboysoutfitnew': _cap((120, 96, 44), '8', (40, 30, 24))}, (8, 40, 1., 0)),
        'dress': Wear('Travelling Dress', 0x0CB60F, {'outfitm': _dress, 'outfitf': _dress}, (20, 80, 1.5, 0)), 'suit': Wear('Suit of a Man Who Was Never Here', 0x10E1E0, {'ncr_gambler_m04_d': _suit, 'ncr_gambler_f04_d': _suit}, (25, 100, 2., 0)),
        'driver': Wear("Dot's Road Clothes", 0x11F87B, {'ncr_civ01_d': _shirt, 'ncr_civacces_d': _vest}, (45, 180, 3., 4)), 'dotcap': Wear("Dot's Cap", 0x028FF9, {'prewarboysoutfitnew': _cap((40, 42, 58), '\u25cf', (214, 178, 84))}, (8, 40, 1., 0))}
NUMBER = {key: OWN | FIRST + k for k, key in enumerate(WEAR)}

def _garments():
    raw = (shapes.DATA / 'FalloutNV.esm').read_bytes(); want = {w.cut for w in WEAR.values()}; at = 24 + struct.unpack_from('<I', raw, 4)[0]; got = {}
    while at < len(raw) and len(got) < len(want):
        size = struct.unpack_from('<I', raw, at + 4)[0]; k = at + 24
        while raw[at + 8:at + 12] == b'ARMO' and k < at + size:
            long, _, number = struct.unpack_from('<3I', raw, k + 4)
            if number in want: got[number] = list(faces.fields(raw[k + 24:k + 24 + long]))
            k += 24 + long
        at += size
    return got

def _shapes(raw):
    """The pictures of each shape of a model, in the order the game counts them."""
    blocks = [b for b in nif.check(raw)[0].blocks if type(b).__name__ in ('NiTriShape', 'NiTriStrips')]
    return [(bytes(b.name).decode('latin1'), next(([bytes(t).decode('latin1') for t in p.texture_set.textures] for p in b.properties if getattr(p, 'texture_set', None)), [])) for b in blocks]

name = lambda path: path.lower().rsplit('\\', 1)[-1].removesuffix('.dds')
def made(write):
    """``write``: takes a path under the game's data and the bytes for it. Gives the garments and their cloth, and for each model with a shoulder bag the swap that puts our patch on it."""
    text = lambda b: b.rstrip(b'\0').decode('latin1').lower(); old = _garments(); slots = {'MODL': 'MODS', 'MOD3': 'MO3S'}
    models = shapes.taken({'meshes\\' + text(d) for said in old.values() for t, d in said if t in slots}); inside = {path: _shapes(raw) for path, raw in models.items()}
    arts = shapes.taken({t[0].lower() for rows in inside.values() for _, t in rows if t}); armour, cloths, number, bags = b'', b'', OWN | CLOTH, {}
    for key, wear in WEAR.items():
        cloth = {}
        def swap(model):
            nonlocal cloths, number
            rows = []
            for k, (shape, art) in enumerate(inside['meshes\\' + model]):
                if not art or name(art[0]) not in wear.paints: continue
                if name(art[0]) not in cloth:
                    picture = np.asarray(Image.open(io.BytesIO(arts[art[0].lower()])).convert('RGBA'), np.float32); picture = cv2.resize(picture, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC); wear.paints[name(art[0])](c := picture[..., :3].copy()); picture[..., :3] = c
                    path = rf'{FOLDER}\{key}_{name(art[0])}.dds'; write('textures\\' + path, dds(np.clip(picture, 0, 255))); cloth[name(art[0])] = number
                    cloths += rec('TXST', number, sub('EDID', f'FCCloth{number & 0xFF:02X}') + sub('OBND', bytes(12)) + b''.join(sub(f'TX0{n}', (path if n == 0 else t.lower().removeprefix('textures\\'))) for n, t in enumerate(art) if t) + sub('DNAM', b'\0\0')); number += 1
                rows.append(P('<I', len(shape)) + shape.encode('latin1') + P('<Ii', cloth[name(art[0])], k))
                if name(art[0]) == 'bag_01': bags[model] = P('<I', 1) + rows[-1]
            return P('<I', len(rows)) + b''.join(rows)
        said = sub('EDID', 'FCWear' + key.capitalize())
        for tag, data in old[wear.cut]:
            if tag in ('EDID', 'FULL', 'SCRI', 'EITM', 'MODS', 'MO2S', 'MO3S', 'MO4S', 'REPL', 'BIPL', 'DESC'): continue
            caps, health, weight, holds = wear.worth
            if tag == 'DATA': data = P('<IIf', caps, health, weight)
            if tag == 'DNAM': data = P('<h', holds) + data[2:] if len(data) < 12 else P('<hHfI', 0, 0, holds, 0)
            said += sub(tag, data)
            if tag == 'OBND': said += sub('FULL', wear.name)
            if tag in slots: said += sub(slots[tag], swap(text(data)))
        armour += rec('ARMO', NUMBER[key], said)
    assert number <= OWN | 0xE80, 'the cloth runs into the numbers of the spoken lines'
    return armour, cloths, bags

if __name__ == '__main__':
    import sys; tiles = []
    def seen(path, raw): side = SIDE; a = np.frombuffer(raw, 'u1', side * side * 4, 128).reshape(side, side, 4)[..., :3]; a = cv2.resize(a, (480, 480), interpolation=cv2.INTER_AREA).copy(); cv2.putText(a, path[-32:], (6, 20), 0, .55, (0, 255, 255), 1); tiles.append(a)
    armour, cloths, _ = made(seen); print(len(armour), cloths.count(b'TXST'), len(tiles)); tiles += [tiles[0] * 0] * (-len(tiles) % 4); cv2.imwrite(sys.argv[1], np.vstack([np.hstack(tiles[k:k + 4]) for k in range(0, len(tiles), 4)]))
