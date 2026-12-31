"""What ground and houses are made of, as pictures the game can lay on them.

A material is a part of one of the game's own pictures. Its light and dark goes over the colour that the points of a
mesh bring along, so the picture is divided by its own usual colour first.
"""
import io
from functools import lru_cache

import numpy as np
from PIL import Image

from kit.nif import Skin

from .. import home
from ..cinematic.crossing_assets import BSA, norm
from .export import document

ARCHIVES = 'Fallout - Textures.bsa', 'Fallout - Textures2.bsa'
PICTURES = 'opennv/tactics'               # our folder below the game's textures
SIDE = 512                                # of a picture, or of the part that is folded back on itself
GAMMA = 2.2
SHOULDER = 1.6                            # how strongly bright colours are held back: the sun of New Vegas would burn them out
BRIGHTEST = .6 / (1 + SHOULDER * .6)      # the strongest light that any point asks of a material. All missions share the pictures


def held_back(light):
    """Light of the original in the brightness New Vegas can take: dark stays as it is, bright comes down."""
    return light / (1 + SHOULDER * light)


@lru_cache(None)
def archives(): return [BSA(home.new_vegas() / 'Data' / name) for name in ARCHIVES]


@lru_cache(8)
def owned(path):
    """A picture of the game, as colours from 0 to 1 and how solid they are."""
    held = next((archive for archive in archives() if norm(path) in archive.index), None)
    if held is None: raise FileNotFoundError(f'{path} is in none of the game\'s archives')
    with Image.open(io.BytesIO(held.read(path))) as image: return image.convert('RGBA')


def resized(image, size, way):
    """Each channel by itself: the fourth one is gloss, and the library would wipe out all colour where it is nothing."""
    return Image.merge(image.mode, [channel.resize(size, way) for channel in image.split()])


def part_of(image, part):
    """The part of a picture that shows the material, in the size all of them have."""
    if part:
        left, top, right, bottom = (share * size for share, size in zip(part, image.size * 2))
        image = image.crop((int(left), int(top), int(right), int(bottom)))
    return np.asarray(resized(image, (SIDE, SIDE), Image.Resampling.BICUBIC), 'f4') / 255


def folded(pixels, leans=False):
    """Four copies, each the mirror of its neighbours, so that a part of a larger picture has no seam. The slope of bumps turns with them."""
    beside, below, across = pixels[:, ::-1].copy(), pixels[::-1].copy(), pixels[::-1, ::-1].copy()
    if leans:
        for copy, channels in ((beside, (0,)), (below, (1,)), (across, (0, 1))):
            for channel in channels: copy[..., channel] = 1 - copy[..., channel]
    return np.vstack((np.hstack((pixels, beside)), np.hstack((below, across))))


def write_dds(path, pixels, solid=True):
    """A picture with all its smaller copies. ``solid``: the fourth channel is not needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image, levels = Image.fromarray(np.uint8(np.clip(pixels, 0, 1) * 255 + .5)), []
    while True:
        stream = io.BytesIO()
        image.save(stream, 'DDS', pixel_format='DXT1' if solid else 'DXT5')
        levels.append(stream.getvalue())
        if max(image.size) == 1: break
        image = resized(image, [max(1, size // 2) for size in image.size], Image.Resampling.BOX)
    head = np.frombuffer(levels[0][:128], '<u4').copy()
    head[2] |= 0x20000                    # says that there are smaller copies
    head[7] = len(levels)
    head[27] |= 0x400008
    path.write_bytes(head.tobytes() + b''.join(level[128:] for level in levels))


class Stuff:
    """One material: its pictures in the mod, and how colours of points have to be given so that they come out right."""

    def __init__(self, name, brightest=BRIGHTEST):
        """``brightest``: the strongest light any point asks of it, from 0 to 1."""
        self.name, self.said = name, document('world/stuffs')['Stuffs'][name]
        self.full = float(np.clip(brightest, .15, 1))
        self.colour = part_of(owned(self.said['Picture']), self.said.get('Part'))[..., :3] ** GAMMA
        self.usual = np.maximum(self.colour.reshape(-1, 3).mean(0), .01)
        folds = 2 if self.said.get('Part') else 1
        self.metres = np.array(self.said['Metres']) * folds
        file = f'{PICTURES}/{name}'.replace('/', '\\')
        shine = .06 + .5 * self.said['Metal']
        self.skin = Skin(f'textures\\{file}.dds', f'textures\\{file}_n.dds', gloss=8 + 40 * (1 - self.said['Rough']), shine=shine)

    def write(self, data):
        """Puts both pictures into the mod."""
        fold = folded if self.said.get('Part') else lambda pixels, leans=False: pixels
        grain = 1 + (self.colour / self.usual - 1) * self.said['Contrast']
        write_dds(data / 'textures' / PICTURES / f'{self.name}.dds', fold(np.clip(grain * self.full, 0, 1) ** (1 / GAMMA)))
        bumps = part_of(owned(self.said['Bumps']), self.said.get('Part')).copy()
        lean = (bumps[..., :2] * 2 - 1) * self.said['Relief']
        up = np.sqrt(np.clip(1 - (lean ** 2).sum(-1, keepdims=True), .04, 1))
        bumps[..., :3] = np.dstack((lean, up)) / np.sqrt((lean ** 2).sum(-1, keepdims=True) + up ** 2) * .5 + .5
        write_dds(data / 'textures' / PICTURES / f'{self.name}_n.dds', fold(bumps, True), solid=False)

    def painted(self, light):
        """The colours a mesh has to give its points for this much light."""
        return np.clip(light / self.full, 0, 1) ** (1 / GAMMA)
