"""A quick picture of a sculpted shape without Blender: rays walk to the drawn skin.

python glimpse.py <animal>[@<another skin>] <picture> <width> <view>...      A view: x,y,z:toward x,y,z:metres that the picture is wide
"""
import sys
import time
from pathlib import Path

import numpy as np

STEPS, HIGHEST = 40, .06                   # looks along each ray; no drawing stands out further than this many metres
SUN = np.array((.45, .35, .82), 'f4') / np.linalg.norm((.45, .35, .82))


def look(shape, at, to, wide, width, height):
    """Straight rays, no perspective."""
    at, to = np.asarray(at, float), np.asarray(to, float)
    ahead = (to - at) / np.linalg.norm(to - at)
    right = np.cross(ahead, (0, 0, 1) if abs(ahead[2]) < .98 else (0, 1, 0))
    right /= np.linalg.norm(right)
    above = np.cross(right, ahead)
    x, y = np.meshgrid((np.arange(width) + .5) / width - .5, .5 * height / width - (np.arange(height) + .5) / width)
    p = (at + x.reshape(-1, 1) * wide * right + y.reshape(-1, 1) * wide * above).astype('f4')
    ahead, going = ahead.astype('f4'), np.arange(len(p))
    end = np.linalg.norm(to - at) * 2
    gone = np.zeros(len(p), 'f4')
    for _ in range(STEPS):
        # Far off, the smooth body will do. Close to it, the drawing counts too.
        far = shape.in_parts(p[going], lambda q: shape.smooth(q)[0]) - HIGHEST
        close = np.nonzero(far < .02)[0]
        if len(close): far[close] = shape.in_parts(p[going[close]], lambda q: shape.skin(q)[0])
        p[going] += ahead * (np.clip(far, -.01, 9) * .8)[:, None]
        gone[going] += far
        going = going[(np.abs(far) > .0012) & (gone[going] < end)]
        if not len(going): break
    hit = np.setdiff1d(np.nonzero(gone < end)[0], going)
    here, colour = shape.in_parts(p[hit], lambda q: (lambda r: (r[0], r[2][1]))(shape.skin(q)))
    slope = np.stack([shape.in_parts(p[hit] + s, lambda q: shape.skin(q)[0]) - here for s in np.eye(3, dtype='f4') * .001], 1)
    slope /= np.maximum(np.linalg.norm(slope, axis=1, keepdims=True), 1e-9)
    light = .30 + .25 * slope[:, 2] + .95 * np.clip(slope @ SUN, 0, 1)
    picture = np.full((len(p), 3), (.62, .66, .70), 'f4')
    picture[hit] = np.clip(colour * light[:, None] * 1.15, 0, 1)
    return np.uint8(picture.reshape(height, width, 3) * 255)


if __name__ == '__main__':
    from PIL import Image
    here = Path(__file__).parents[1]
    name, _, other = sys.argv[1].partition('@')
    sys.path[:0] = [str(here), str(here / 'animals' / name)]
    import shape as animal
    start, whole, width = time.time(), animal.shape(*([getattr(animal, other)] if other else [])), int(sys.argv[3])
    pictures = [look(whole, *(tuple(map(float, v.split(','))) for v in view.split(':')[:2]), float(view.split(':')[2]), width, round(width * float((view.split(':') + ['.5'])[3]))) for view in sys.argv[4:]]
    Image.fromarray(np.concatenate(pictures)).save(sys.argv[2], quality=88)
    print(f'{time.time() - start:.0f} s')
