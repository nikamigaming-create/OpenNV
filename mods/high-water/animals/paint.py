"""Draws the pictures of a cast animal: python paint.py <animal> <folder of the cast> [size]"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
from kit.painting import paint, save
from shape import shape

if __name__ == '__main__':
    from PIL import Image
    folder, size, start = Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2048, time.time()
    mesh = np.load(folder / 'mesh.npz')
    colour, relief, *light = paint(shape(), mesh['points'], mesh['uv'], mesh['faces'], size)
    save(folder / f'{sys.argv[1]}.dds', colour)
    save(folder / f'{sys.argv[1]}_n.dds', relief)
    Image.fromarray(colour).save(folder / 'colour.png')
    if light: save(folder / f'{sys.argv[1]}_g.dds', light[0]), Image.fromarray(light[0]).save(folder / 'glow.png')
    Image.fromarray(relief[..., :3]).save(folder / 'relief.png')
    Image.fromarray(relief[..., 3]).save(folder / 'gloss.png')
    print(f'painted at {size} in {time.time() - start:.0f} s')
