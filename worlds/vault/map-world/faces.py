"""New faces on New Vegas's own head. Nobody's face is copied.

The game shapes a face with 50 sliders, 30 more for its unevenness and 50 for the skin. How far each may go, and which move together, is measured over all
people of the player's own game; new faces are drawn from that spread, the ones farthest from each other and from everybody known are kept.
"""
import io, struct, zlib
from collections import namedtuple
from functools import lru_cache
import cv2, numpy as np
from PIL import Image
from shapes import DATA, taken

SLIDERS = ('FGGS', 'FGGA', 'FGTS'); COUNTS = (50, 30, 50)
CAUCASIAN, HISPANIC, ASIAN, AFRICAN = 0x19, 0x38E5, 0x38E6, 0x424A
OLD = {CAUCASIAN: 0x42C3, HISPANIC: 0x42C5, ASIAN: 0x42C1, AFRICAN: 0x42BF}

CALM = .5                                                                # skins stay nearer to the average than shapes: green lips are nobody's
# seed: which of the drawn faces; bold: how far from the average; hair, beard and eyes by their numbers; colour of the hair; and how long the body is.
Face = namedtuple('Face', 'race old woman seed bold hair colour beard eyes tall', defaults=(1.,))

def fields(raw):
    at = 0
    while at + 6 <= len(raw): size = struct.unpack_from('<H', raw, at + 4)[0]; yield raw[at:at + 4].decode(), raw[at + 6:at + 6 + size]; at += 6 + size

@lru_cache
def book():
    """All races, people, hair, beards and eyes of the game, by kind and number."""
    raw = (DATA / 'FalloutNV.esm').read_bytes(); at = 24 + struct.unpack_from('<I', raw, 4)[0]; got = {}
    while at < len(raw):
        size, kind = struct.unpack_from('<I', raw, at + 4)[0], raw[at + 8:at + 12].decode('latin1'); k = at + 24
        while kind in ('RACE', 'NPC_', 'HAIR', 'HDPT', 'EYES') and k < at + size:
            long, flags, number = struct.unpack_from('<3I', raw, k + 4); said = raw[k + 24:k + 24 + long]
            got[kind, number] = list(fields(zlib.decompress(said[4:]) if flags & 0x40000 else said)); k += 24 + long
        at += size
    return got

def _sliders(said): return np.concatenate([np.frombuffer(said[tag], np.float32) for tag in SLIDERS])

@lru_cache
def race(number, woman):
    """What the race itself adds to every face of it."""
    rows = [np.frombuffer(data, np.float32) for tag in SLIDERS for data in [d for t, d in book()['RACE', number] if t == tag][woman:woman + 1]]
    return np.concatenate(rows)

@lru_cache
def known(number, woman):
    """The sliders of everybody of that race in the game, each face once."""
    people = [dict(said) for (kind, _), said in book().items() if kind == 'NPC_']
    rows = [_sliders(p) for p in people if 'FGGS' in p and struct.unpack('<I', p['RNAM'])[0] == number and p['ACBS'][0] & 1 == woman]
    return np.unique(np.round(rows, 4), axis=0)

@lru_cache
def drawn(number, woman, bold, count=12):
    """New faces of a race: ``count`` of them, as far from each other and from everybody known as they get."""
    old = known(number, woman); mean, spread = old.mean(0), old.std(0) + 1e-3; plain = (old - mean) / spread
    _, long, ways = np.linalg.svd(plain, full_matrices=False); long = long / np.sqrt(len(old)); keep = slice(0, min(24, len(long)))
    many = np.random.default_rng(number * 2 + woman).normal(size=(1500, len(long[keep]))); many = np.clip(many, -2., 2.) * bold
    shapes = many @ (long[keep, None] * ways[keep]); far = np.array([np.linalg.norm(plain - s, axis=1).min() for s in shapes]); near = far.copy(); picked = []
    for _ in range(count):
        best = int(near.argmax()); picked.append(best); near = np.minimum(near, np.linalg.norm(shapes - shapes[best], axis=1))
    return mean + shapes[picked] * spread * np.repeat((1., 1., CALM), COUNTS)

CHILDREN = 0x42BE, 0x42C0, 0x42C2, 0x42C4

def sliders(face):
    """The person's own part of the sliders. The game has too few children to measure a spread: theirs stay near the head they all share, in its own skin."""
    if face.race in CHILDREN: return np.r_[np.random.default_rng(face.seed).normal(size=COUNTS[0]) * .3 * face.bold, np.zeros(sum(COUNTS[1:]))].astype('<f4')
    return drawn(face.race, face.woman, face.bold)[face.seed].astype('<f4')

def whole(face): return sliders(face) + race(OLD[face.race] if face.old else face.race, face.woman)

def ways(raw, kind, points=0):
    """The moves of each slider in a file of the game: places of the points, or colours of the skin."""
    if kind == 'egm': n, *many = struct.unpack('<3I', raw[8:20]); size, form, shape = n * 6, '<i2', (n, 3)
    else: rows, columns, *many = struct.unpack('<4I', raw[8:24]); size, form, shape = rows * columns * 3, 'i1', (3, rows, columns)
    return np.array([struct.unpack_from('<f', raw, 64 + k * (size + 4))[0] * np.frombuffer(raw, form, size // np.dtype(form).itemsize, 68 + k * (size + 4)).reshape(shape).astype(np.float32) for k in range(sum(many))])

@lru_cache
def _skins(woman):
    path = rf"meshes\characters\head\head{'female' if woman else 'human'}.egt"; return ways(taken({path})[path], 'egt')

def skin(face):
    """How the skin differs from the race's plain picture, in steps of colour."""
    return np.einsum('k,kcxy->xyc', whole(face)[80:], _skins(face.woman))[::-1]

def picture(face):
    """The skin as the game wants it beside a mod: half as strong, around the middle grey."""
    return np.clip(skin(face) * .5 + 128, 0, 255).astype(np.uint8)

def _stored(colours):
    """A picture in the game's own small format, with all its smaller copies."""
    side, levels = len(colours), []
    while side: file = io.BytesIO(); Image.fromarray(cv2.resize(colours, (max(side, 4),) * 2, interpolation=cv2.INTER_AREA)).save(file, 'DDS', pixel_format='DXT1'); levels.append(file.getvalue()[128:][:max(side // 4, 1) ** 2 * 8]); side //= 2
    head = struct.pack('<4s7I44x', b'DDS ', 124, 0xA1007, len(colours), len(colours), len(levels[0]), 0, len(levels)) + struct.pack('<2I4s5I', 32, 4, b'DXT1', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x401008, 0, 0, 0, 0)
    return head + b''.join(levels)

def skins(face, plugin, number):
    """The two pictures the game looks for beside a person of a mod: the skin of the face, and the one colour of the body, which is that of the neck's edge."""
    whole = picture(face); neck = whole[232, 8] if face.woman else whole[240, 240]; folder = r'textures\characters'
    yield rf'{folder}\facemods\{plugin.lower()}\{number & 0xFFFFFF:08x}_0.dds', _stored(whole)
    yield rf"{folder}\bodymods\{plugin.lower()}\{number & 0xFFFFFF:08x}modbody{'female' if face.woman else 'male'}.dds", _stored(np.tile(neck, (8, 8, 1)).astype(np.uint8))
