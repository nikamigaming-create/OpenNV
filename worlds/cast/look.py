"""Puts a finished person into the file that ``preview.py`` draws: python -m worlds.cast.look <person> <sculpt.npz> <folder>"""
import importlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def picture(path, dots, bumps=False):
    """Blender counts green up the picture, the game down."""
    shown = dots[..., :3].copy() if bumps else dots
    if bumps:
        shown[..., 1] = 1 - shown[..., 1]
    Image.fromarray((np.clip(shown, 0, 1) * 255).astype('u1')).save(path)
    return str(path)


def main(name, sculpt, folder):
    folder, out = Path(folder), {}
    for part, (piece, colour, bumps, _) in importlib.import_module(f'{__package__}.{name}').person(sculpt).items():
        pictures = picture(folder/f'{part}.png', colour), picture(folder/f'{part}_n.png', bumps, True)
        out.update({f'{part}/points': piece.points, f'{part}/faces': piece.faces, f'{part}/uv': piece.uv, f'{part}/normals': piece.normals,
                    f'{part}/pictures': np.array(pictures), **{f'{part}/move {k}': v for k, v in piece.moves.items()}})
    np.savez(folder/'look.npz', **out)


if __name__ == '__main__':
    main(*sys.argv[1:])
