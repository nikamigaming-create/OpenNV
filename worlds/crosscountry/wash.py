"""Bow wave and spray for the shallow-draft Atlantic skiff.

The hull faces positive Y. Two broken crests start at the chines. The
ribbons follow the wake, while crossing ellipses of foam eject droplets
over the crests. Only the parts above the water are visible. The helm
sinks the whole disturbance below the hull as the throttle comes off.
"""
import math

import numpy as np


def crests(build, rng, side):
    # Each ribbon widens abaft the stem. Break the outer crests up into
    # separate foam patches, leaving the water visible between strands.
    for line in range(7):
        front = 2.18 + rng.uniform(-.16, .14) - .09 * line
        start = 0.
        while start < 9:
            end = min(start + rng.uniform(.36, 1.6), 9.)
            d = np.linspace(start, end, 7)
            flare = 1.08 + (.43 + .058 * line) * d ** .79 + .05 * line
            z = (.28 - .022 * line) * np.exp(-.46 * d) + .046
            z += rng.uniform(-.046, .052, len(d))
            w = rng.uniform(.04, .14, len(d)) * np.sin(np.linspace(.01, math.pi - .01, len(d)))
            edge = np.stack([side * (flare - w), front - d, z - .135], 1)
            lip = np.stack([side * (flare + w), front - d, z], 1)
            build.sheet('letters', np.stack([edge, lip]), .96 - .05 * line)
            start = end + rng.uniform(.03, .20 + .21 * line)


def droplets(build, rng, side):
    # Rotation around the local X axis carries each fleck up, aft and
    # back under water. The axis sits just below the waterline.
    faces = []
    for i in range(175):
        a = rng.uniform(-math.pi, math.pi)
        r = .17 + .71 * rng.random() ** 2
        x = side * (rng.uniform(.04, .87) + (.72 - r) * .19)
        centre = np.array((x, r * math.cos(a), r * math.sin(a)))
        along = np.array((0, -math.sin(a), math.cos(a))) * rng.uniform(.017, .088)
        offset = np.array((side * rng.uniform(.008, .026), 0, 0))
        faces.append([centre + along, centre - offset, centre - .42 * along, centre + offset])
    build.faces('letters', faces, rng.uniform(.76, 1., len(faces)), two_sided=True)


def skiff(kit):
    body, moving = kit.airboat.airboat()
    rng = np.random.default_rng(77)
    wake = kit.Build()
    for side, label in ((-1, 'Port'), (1, 'Starboard')):
        crests(wake, rng, side)
        spray = kit.Build()
        droplets(spray, rng, side)
        moving['Spray' + label] = ((side * 1.13, 1.76, -.12), spray)
    moving['Foam'] = ((0., 0., 0.), wake)
    return body, moving
