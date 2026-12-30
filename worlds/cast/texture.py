"""Pictures as the game wants them, with all their smaller sizes."""
import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image

SMALLER, COMPLEX, SHOWN = 0x20000, 0x400008, 0x1000


def packed(dots):
    """One .dds."""
    solid = dots.shape[2] == 4
    kind, side = 'DXT5' if solid else 'DXT1', dots.shape[0]
    levels = []
    while side >= 1:
        small = Image.fromarray((np.clip(dots, 0, 1) * 255 + .5).astype('u1')).resize((max(side, 4),) * 2, Image.BOX)
        out = io.BytesIO()
        small.save(out, 'DDS', pixel_format=kind)
        levels.append(out.getvalue())
        side //= 2
    head = bytearray(levels[0][:128])
    head[8:12] = struct.pack('<I', struct.unpack_from('<I', head, 8)[0] | SMALLER)
    head[28:32] = struct.pack('<I', len(levels))
    head[108:112] = struct.pack('<I', COMPLEX | SHOWN)
    return bytes(head) + b''.join(level[128:] for level in levels)


def save(path, colour, bumps=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if colour.shape[2] == 4 and colour[..., 3].min() >= 1:
        colour = colour[..., :3]
    path.with_name(path.name + '.dds').write_bytes(packed(colour))
    if bumps is not None:
        path.with_name(path.name + '_n.dds').write_bytes(packed(bumps))
