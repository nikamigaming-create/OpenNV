"""Pressed enamel viewfinder for the license desk. Our own controls surround
the game's live head and change the actor directly. No menu assets are read.
Coordinates here are millimetres in the optical assembly, +z up and -y forward.
"""
import numpy as np

import build as b
from license_machine import (
    Cabinet, AMBER, BRASS, DARK, EDGE, HOT, IVORY, LIGHT, RED, RUBBER, SILVER,
    STEEL, TEAL, badge, bridge, unit,
)

NAME = 'FCDispatchHood'
PAGES = ('DRIVER', 'TYPE', 'FACE', 'HAIR')


def eyepiece(c):
    # Hollow, elliptic graduated bezel. Leave the entire live portrait open.
    rings = [(38, 4, EDGE), (37.5, 6, STEEL), (36.4, 8, SILVER), (35.7, 8.4, IVORY),
             (34.7, 8.3, STEEL), (34.2, 7.3, DARK), (33.8, 7.6, BRASS),
             (33.1, 7.8, HOT), (32.8, 7.7, DARK), (31.9, 6, RUBBER), (31.3, 4, DARK)]
    theta = np.arange(80) * np.pi / 40
    rx, rz = np.cos(theta), np.sin(theta)
    radii, depths, colours = zip(*rings)
    dr, dd = np.gradient(radii), np.gradient(depths)
    v, n = [], []
    for i, (radius, depth, _) in enumerate(rings):
        v.append(np.c_[-24.1 + radius * rx, np.full(80, -depth), 5.6 + (radius + 8.6) * rz])
        n.append(np.c_[dd[i] * rx, np.full(80, dr[i]), dd[i] * rz])
    c.add(np.vstack(v), unit(np.vstack(n)), bridge(80, len(v)), np.repeat(colours, 80, axis=0), 'metal')


def crest(c):
    sign = Cabinet()
    badge(sign)
    for finish, parts in sign.parts.items():
        for v, n, f, rgb in parts:
            c.add((v - (0, -20, 127.5)) * .85 + (36.4, -4.9, 41.1), n, f, rgb * 255., finish)


def finder():
    c = Cabinet()
    c.panel(0, 0, 138, 112, 14, .5, 13, EDGE, bevel=4)
    c.panel(0, 0, 136, 110, 13, 2.2, 6, SILVER, 'metal', 1.8)
    c.panel(0, 0, 132, 106, 12, 4.6, 6, TEAL, bevel=2.6)
    # Lens ring and the deep gasket around the live control glass.
    eyepiece(c)
    for w, h, d, colour in [(46.1, 70, 5.1, EDGE), (45, 69, 5.7, SILVER),
                             (43.8, 67.8, 6, STEEL), (42.7, 66.7, 6.4, RUBBER)]:
        c.panel(37.3, -1.2, w, h, 5, d, 2, colour, 'metal', .52)
    crest(c)
    for side in (-1, 1):
        for row in (-1, 1):
            c.rivet(side * 59.3, row * 45.8, 4.7, 1.48)
    for i in range(3):
        c.panel(-53 + i * 3, 43.2 + i * .94, 1.25, 4, .6, 4.8, .6, DARK, 'matte')
    c.panel(0, -43, 108, 13, 4, 5.4, 3, DARK, 'metal', .65)
    lamps = []
    for i, label in enumerate(PAGES):
        x = (i - 1.5) * 25.6
        c.panel(x, -43, 24.9, 10.2, 2, 6.4, 2, STEEL, 'metal', 1.2)
        c.panel(x, -42.7, 24.25, 9, 1.5, 7.6, 2, IVORY, 'paint', .82)
        c.label(label, x + 2, -42.6, 2.7 * len(label), 3.28, 7.8, DARK)
        c.dial(x - 9, -42.7, [(1.67, 7.7, DARK), (1.39, 8.13, STEEL), (1.05, 8.18, RED)])
        light = Cabinet()
        light.dial(x - 9, -42.7, [(1.15, 8.19, AMBER), (.7, 8.4, HOT)], 'light')
        lamps.extend(light.pieces())
    body = c.pieces()
    if len(body) != 3 or len(lamps) != 4:
        raise ValueError('Unexpected number of finishes in camera')
    return b.model(NAME, body + lamps)


def shade():
    # The dark cloth on the real cabinet folds over the bright keyboard
    # during exposure. The stereo renderer keys dark glass into the room.
    c = Cabinet()
    c.panel(0, 78, 55.4, 51, 4, 31.3, 1.4, (9, 20, 20), 'matte', .7)
    return b.model('FCDispatchShade', c.pieces())
