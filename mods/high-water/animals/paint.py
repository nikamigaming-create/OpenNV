"""Draws the pictures of a cast animal: python paint.py <animal> <folder of the cast> [size] [another skin of the same body]

Another skin is a function in the animal's shape.py. Its pictures carry its name: gator_aged.dds.
"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
from kit.painting import paint, save
import shape as animal

if __name__ == '__main__':
    from PIL import Image
    folder, size, start = Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2048, time.time()
    other = sys.argv[4] if len(sys.argv) > 4 else ''
    name, whole = sys.argv[1] + (f'_{other}' if other else ''), animal.shape(getattr(animal, other)) if other else animal.shape()
    mesh = np.load(folder / 'mesh.npz')
    colour, relief, *light = paint(whole, mesh['points'], mesh['uv'], mesh['faces'], size)
    save(folder / f'{name}.dds', colour)
    save(folder / f'{name}_n.dds', relief)
    seen = f'{other}_' if other else ''                                    # what Blender looks at
    Image.fromarray(colour).save(folder / f'{seen}colour.png')
    if light: save(folder / f'{name}_g.dds', light[0]), Image.fromarray(light[0]).save(folder / f'{seen}glow.png')
    Image.fromarray(relief[..., :3]).save(folder / f'{seen}relief.png')
    Image.fromarray(relief[..., 3]).save(folder / f'{seen}gloss.png')
    print(f'painted at {size} in {time.time() - start:.0f} s')
