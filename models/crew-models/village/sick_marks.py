"""Painted marks of sickness for the village's children: dark hollows under the eyes, blotches, and dirt. Our own paint, laid out on a face.

    blender -b -t 3 -P sick_marks.py -- write
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tailor import *
from stage import Person

SIZE = 1024


def places(who):
    """Where a point of the face lies on the picture, across and down, from 0 to 1."""
    head = next(row for row in who.shapes if row['role'] == 'head')
    points = who.points(head, who.rest)
    def at(x, y, z):
        near = np.argmin(((points - [x, y, z]) ** 2).sum(1))
        return head['uv'][near] % 1
    return at


def spot(across, down, u, v, wide, high):
    return np.exp(-(((across - u) / wide) ** 2 + ((down - v) / high) ** 2))


def marks():
    at = places(Person('boy'))
    down, across = np.mgrid[:SIZE, :SIZE] / SIZE
    shape = (SIZE, SIZE)
    rough = fbm(shape, 70, 6, 5)
    fine = fbm(shape, 14, 9, 4)
    hollow = np.zeros(shape)
    for side in (-1, 1):
        u, v = at(side * .038, .125, 1.715)
        print('under the eye', side, u, v)
        hollow = np.maximum(hollow, spot(across, down, u, v, .085, .060))
        u, v = at(side * .062, .09, 1.66)
        print('cheek', side, u, v)
        hollow = np.maximum(hollow, .45 * spot(across, down, u, v, .05, .07))
    hollow = np.clip(hollow * (.95 + .25 * rough), 0, 1) * .6
    # Sores in patches with sharp, darker rims.
    patch = smooth(.95, 2.0, rough + .35 * fine)
    rim = smooth(.45, .75, patch) * smooth(1, .85, patch)
    freckle = smooth(2.0, 2.9, fbm(shape, 12, 21, 3)) * .45
    dirt = smooth(.2, 1.8, fbm(shape, 120, 31, 5)) * .28
    layers = [(hollow, srgb('3a2230')), (dirt, srgb('4a3524')), (freckle, srgb('6b2f20')), (patch * .5, srgb('8a4a36')), (rim * .35, srgb('4a1c16'))]
    colour, alpha = np.zeros((*shape, 3)), np.zeros(shape)
    for share, tone in layers:
        whole = share + alpha * (1 - share)
        colour = (tone * share[..., None] + colour * (alpha * (1 - share))[..., None]) / np.maximum(whole, 1e-6)[..., None]
        alpha = whole
    return colour, alpha


def write(path):
    colour, alpha = marks()
    colour = np.where(colour <= .0031308, colour * 12.92, 1.055 * np.maximum(colour, 1e-9) ** (1 / 2.4) - .055)
    image = bpy.data.images.new('marks', SIZE, SIZE, alpha=True)
    image.pixels.foreach_set(np.dstack([colour, alpha])[::-1].astype(np.float32).ravel())
    image.filepath_raw, image.file_format = path, 'PNG'
    image.save()


write('D:/code/OpenNV/runtime/assets/classic/people/sick_marks.png')
