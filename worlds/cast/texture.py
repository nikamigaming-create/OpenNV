"""Pictures as the game wants them, with all their smaller sizes."""
import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image

SMALLER, COMPLEX, SHOWN = 0x20000, 0x400008, 0x1000


def as_full(small, solid, cut):
    """A smaller picture of hair or leaves that covers as much as the large one. Plain averages let the skin through from a few steps away."""
    dots = np.array(small, float) / 255
    share = (solid > cut).mean()
    at = np.quantile(dots[..., 3], 1 - share) if 0 < share < 1 else cut
    dots[..., 3] = np.clip(dots[..., 3] * max(1, 1.1 * cut / max(at, .02)), 0, 1)         # never less solid than it was, or whole locks are cut away
    return Image.fromarray((dots * 255 + .5).astype('u1'))


def highlights(hair):
    """The light that runs over hair. The game lays this picture over the hair by its alpha, and a flat grey one if there is none."""
    bright = hair[..., :3].mean(2)
    top = max(np.quantile(bright[hair[..., 3] > .5], .98), .02) if (hair[..., 3] > .5).any() else 1
    return np.dstack([np.clip(hair[..., :3] * 1.6, 0, 1), np.clip(bright / top, 0, 1) ** 2 * hair[..., 3] * .4])


def packed(dots, cut=0):
    """One .dds. ``cut``: how solid a dot must be to be drawn, for pictures with holes."""
    solid = dots.shape[2] == 4
    kind, side = 'DXT5' if solid else 'DXT1', dots.shape[0]
    levels = []
    while side >= 1:
        small = Image.fromarray((np.clip(dots, 0, 1) * 255 + .5).astype('u1')).resize((max(side, 4),) * 2, Image.BOX)
        if cut and levels:
            small = as_full(small, dots[..., 3], cut)
        out = io.BytesIO()
        small.save(out, 'DDS', pixel_format=kind)
        levels.append(out.getvalue())
        side //= 2
    head = bytearray(levels[0][:128])
    head[8:12] = struct.pack('<I', struct.unpack_from('<I', head, 8)[0] | SMALLER)
    head[28:32] = struct.pack('<I', len(levels))
    head[108:112] = struct.pack('<I', COMPLEX | SHOWN)
    return bytes(head) + b''.join(level[128:] for level in levels)


def save(path, colour, bumps=None, cut=0):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if colour.shape[2] == 4 and colour[..., 3].min() >= 1:
        colour = colour[..., :3]
    path.with_name(path.name + '.dds').write_bytes(packed(colour, cut if colour.shape[2] == 4 else 0))
    if bumps is not None:
        path.with_name(path.name + '_n.dds').write_bytes(packed(bumps))
