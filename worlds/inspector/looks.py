"""A place looked at square by square, the way people look at it.

LiDAR finds what does not fit. Whether it is any good, somebody has to see. So every square is pictured from the north, the south, the
east and the west, all the way round from the ground, and from above; on three levels, each a third of the last. A level is judged by
people or agents, mended, and looked at again.

    python looks.py <plugin> <place> <folder> --game <folder> --side 24576 --roads "x0,x1" [--only B2 C4] [--finer B2]
"""
import argparse
import io
import json
import os
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import lidar
import scene as scenes
from rays import GROUND, SOLID, WATER
from squares import Grid

SKY, LAND = (168, 190, 214), (158, 134, 98)
WIDE, HIGH = 640, 400


def mean_colour(files, model):
    """What one takes the colour of a thing to be from far off: the mean of its first picture."""
    try:
        raw = files.read('meshes\\' + model)
        for name in re.findall(rb'textures[\\/][ -~]{3,120}?\.dds', raw, re.I):
            name = name.decode('latin1')
            if not re.search(r'(_n|_g|_m|_e|_sk|_hh)\.dds$', name, re.I):
                picture = Image.open(io.BytesIO(files.read(name))).convert('RGBA').resize((16, 16))
                value = np.asarray(picture, float).reshape(-1, 4)
                shown = value[value[:, 3] > 60] if (value[:, 3] > 60).any() else value
                return shown[:, :3].mean(0) * 1.25 + 14
    except Exception:
        pass
    return np.array((150., 142, 130))


def colours(files, scene, path):
    """The colour of every model of a scene. It takes a minute to find them out, so they are kept."""
    kept = json.loads(path.read_text()) if path.exists() else {}
    fresh = {thing.model for thing in scene.things if thing.model} - set(kept)
    if fresh:
        kept |= {model: mean_colour(files, model).tolist() for model in fresh}
        half = path.with_suffix(f'.{os.getpid()}')
        half.write_text(json.dumps(kept))
        try:
            half.replace(path)
        except PermissionError:
            half.unlink()
    return kept


class Painter:
    def __init__(self, scene, files, folder):
        self.scene = scene
        kept = colours(files, scene, Path(folder) / 'colours.json')
        self.colours = np.array([kept.get(thing.model, (150, 142, 130)) for thing in scene.things] + [LAND, LAND], float)

    def shade(self, start, way, reach=60000):
        rays = self.scene.rays
        far, number, _ = rays.cast(np.broadcast_to(start, way.shape), way, reach, passed=SOLID, drawn=True)
        hit = number >= 0
        safe = np.maximum(number, 0)
        marks = rays.marks(number)
        light = .32 + .8 * np.clip(rays.normal(safe) @ np.array((.48, .3, .82)), 0, 1)
        colour = np.where(((marks & GROUND) > 0)[:, None], LAND, self.colours[np.where(hit, rays.whose(safe), -1)])
        colour = np.where(((marks & WATER) > 0)[:, None], (74, 98, 104), colour * light[:, None])
        haze = np.clip(far / 110000, 0, .6)[:, None]
        return np.where(hit[:, None], np.clip(colour, 0, 255) * (1 - haze) + np.array(SKY) * haze, SKY).astype('u1')

    def view(self, eye, at, wide=WIDE, high=HIGH, across=70):
        eye, at = np.asarray(eye, float), np.asarray(at, float)
        ahead = (at - eye) / np.linalg.norm(at - eye)
        right = np.cross(ahead, (0, 0, 1))
        right /= np.linalg.norm(right)
        up, half = np.cross(right, ahead), np.tan(np.radians(across / 2))
        x, y = np.meshgrid((np.arange(wide) + .5) / wide * 2 - 1, (1 - (np.arange(high) + .5) / high * 2) * high / wide)
        way = ahead + half * (x[..., None] * right + y[..., None] * up)
        way = (way / np.linalg.norm(way, axis=-1, keepdims=True)).reshape(-1, 3)
        return self.shade(eye, way).reshape(high, wide, 3)

    def round(self, eye, wide=4 * WIDE, high=HIGH):
        """All the way round from the ground, north in the middle, from 24 degrees down to 32 up."""
        turn, tilt = np.meshgrid((np.arange(wide) + .5) / wide * 2 * np.pi - np.pi, np.radians(np.linspace(32, -24, high)))
        way = np.c_[(np.cos(tilt) * np.sin(turn)).ravel(), (np.cos(tilt) * np.cos(turn)).ravel(), np.sin(tilt).ravel()]
        return self.shade(np.asarray(eye, float), way).reshape(high, wide, 3)


def sheet(painter, name, low, high, stand):
    """One square: from N, S, E and W on top, all the way round from where one stands below, and from above in the corner."""
    middle, half = (low + high) / 2, (high - low) / 2
    floor = lidar.ground(painter.scene.rays, np.array([middle, stand]))
    floor = np.where(np.isfinite(floor), floor, np.nanmean(floor) if np.isfinite(floor).any() else 0)
    size, tiles = float(half.max()), []
    for said, (x, y) in (('from the N', (0, 1)), ('from the S', (0, -1)), ('from the E', (1, 0)), ('from the W', (-1, 0))):
        eye = np.array((middle[0] + x * size * 1.75, middle[1] + y * size * 1.75, floor[0] + size * .95 + 250))
        under = lidar.ground(painter.scene.rays, eye[None, :2])[0]
        eye[2] = max(eye[2], under + 400 if np.isfinite(under) else eye[2])
        tiles.append(np.asarray(_said(painter.view(eye, (*middle, floor[0])), f'{name} {said}')))
    around = _said(painter.round((*stand, floor[1] + 118)), f'{name} from the ground at {stand.round().astype(int).tolist()}: S - W - N - E - S')
    return Image.fromarray(np.concatenate([np.concatenate(tiles, 1), np.asarray(around)]))


def _said(picture, text):
    image = Image.fromarray(picture)
    ImageDraw.Draw(image).text((10, 8), text, fill='yellow', stroke_width=2, stroke_fill='black', font_size=20)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plugin', type=Path)
    parser.add_argument('place')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--game', action='append', default=[], type=Path)
    parser.add_argument('--side', type=float, default=24576)
    parser.add_argument('--stands', type=Path, help='x y on each line: where people go. A square is seen from the one next to its middle; one without any is left out')
    parser.add_argument('--only', nargs='*')
    parser.add_argument('--finer', nargs='*', default=[], help='these squares in nine parts each')
    args = parser.parse_args()
    book = scenes.Book(args.plugin, (), games=args.game)
    scene = scenes.load(book, args.place, args.folder)
    low, high = scene.bounds()
    grid, painter = Grid(low, high, args.side), Painter(scene, book.files, args.folder)
    stands = np.loadtxt(args.stands, ndmin=2) if args.stands else None
    names = args.only or grid.names()
    for name in args.finer:
        names = [one for one in names if one != name] + [f'{name}.{a}{b}' for a in 'abc' for b in (1, 2, 3)]
    out = args.folder / args.place / 'looks'
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    for name in names:
        a, b = map(np.asarray, grid.corners(name))
        stand = (a + b) / 2
        if stands is not None:
            here = stands[((stands >= a) & (stands < b)).all(1)]
            if not len(here):
                continue
            stand = here[np.argmin(np.hypot(*(here - stand).T))]
        sheet(painter, name, a, b, stand).resize((1920, 600)).save(out / f'{name}.jpg', quality=82)
        count += 1
    print(f'{args.place}: {count} squares of {np.round(grid.wide).astype(int).tolist()} units pictured')


if __name__ == '__main__':
    main()
