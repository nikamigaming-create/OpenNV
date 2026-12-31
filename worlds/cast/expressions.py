"""Every movement the game asks of a face, made of the twelve that were sculpted.

The game speaks with sixteen sounds and has moods, brows, lids and eyes of its own. Names and order are the game's.
"""
from dataclasses import replace

import numpy as np

from .piece import smooth

SOUNDS = {'Aah': {'Aah': .85}, 'BigAah': {'Aah': 1}, 'BMP': {'BMP': 1}, 'ChJSh': {'Ee': .3, 'OohQ': .65}, 'DST': {'DST': 1},
          'Ee': {'Ee': 1}, 'Eh': {'Aah': .45, 'Ee': .45}, 'FV': {'FV': 1}, 'I': {'Ee': .7, 'Aah': .28}, 'K': {'Aah': .3, 'DST': .6},
          'N': {'DST': .7, 'Th': .2}, 'Oh': {'Oh': 1}, 'OohQ': {'OohQ': 1}, 'R': {'Oh': .35, 'OohQ': .6}, 'Th': {'Th': 1}, 'W': {'OohQ': .9, 'Oh': .1}}
MOODS = {'Anger': {'Anger': 1}, 'Disgust': {'Anger': .8, 'Ee': .1}, 'Fear': {'Aah': .3, 'Up': .9}, 'Happy': {'Happy': 1}, 'Sad': {'BMP': .3, 'Up': .5},
         'Surprise': {'Aah': .35, 'Oh': .2, 'Up': 1}, 'MoodNeutral': {}, 'MoodAfraid': {'Aah': .12, 'Up': .6}, 'MoodAnnoyed': {'Anger': .55},
         'Cocky': {'Happy': .6}, 'MoodDrugged': {'Aah': .22}, 'MoodPleasant': {'Happy': .6}, 'MoodAngry': {'Anger': .8}, 'MoodSad': {'BMP': .25, 'Up': .4},
         'Pained': {'Anger': .6, 'Ee': .4}, 'CombatAnger': {'Anger': .9, 'Aah': .35}}
SIDES = {'Left': -1, 'Right': 1}                # his own sides
BROWS = {'BrowDown': (0, -.0035), 'BrowIn': (-.0030, 0), 'BrowUp': (0, .0055)}     # inwards and up, in metres
SPOKEN = ('Aah', 'Anger', 'BigAah', 'BMP', 'BrowDownLeft', 'BrowDownRight', 'BrowInLeft', 'BrowInRight', 'BrowUpLeft', 'BrowUpRight', 'ChJSh',
          'Disgust', 'DST', 'Ee', 'Eh', 'Fear', 'FV', 'Happy', 'I', 'K', 'N', 'Oh', 'OohQ', 'R', 'Sad', 'Surprise', 'Th', 'W', 'MoodNeutral',
          'MoodAfraid', 'MoodAnnoyed', 'Cocky', 'MoodDrugged', 'MoodPleasant', 'MoodAngry', 'MoodSad', 'Pained', 'CombatAnger')
LIDS = 'BlinkLeft', 'BlinkRight', 'SquintLeft', 'SquintRight', 'LookDown', 'LookLeft', 'LookRight', 'LookUp'
TURN = 24                                        # degrees an eye turns at most


def brow(points, side, inwards, up, height):
    """One brow pushed about. ``height``: metres from the floor to the middle of the brows."""
    x, y, z = points.T
    on = np.exp(-((side * x - .032) / .024) ** 2 - ((z - height) / .016) ** 2) * smooth((side * x + .004) / .012) * smooth((y - .05) / .03)
    return on[:, None] * np.array([side * inwards, 0, up])


def complete(piece, height):
    """A piece of the face with all the movements of the game instead of the sculpted ones."""
    sculpted, still = piece.moves, np.zeros_like(piece.points)
    out = {}
    for name in BROWS:
        for title, side in SIDES.items():
            out[name + title] = brow(piece.points, side, *BROWS[name], height)
    known = {**sculpted, 'Up': out['BrowUpLeft'] + out['BrowUpRight']}
    for name, recipe in {**SOUNDS, **MOODS}.items():
        out[name] = sum((known[k] * share for k, share in recipe.items()), still)
    both = sculpted['BlinkLeft'] + sculpted['BlinkRight']
    for title in SIDES:
        out['Blink' + title], out['Squint' + title] = sculpted['Blink' + title], sculpted['Blink' + title] * .5
    out.update(LookDown=both * .35, LookUp=both * -.18, LookLeft=still, LookRight=still)
    return replace(piece, moves=out)


def rolling(eye, middle):
    """An eyeball, which knows nothing but to look."""
    c, s = np.cos(np.radians(TURN)), np.sin(np.radians(TURN))
    level, tip = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]), np.array([[1, 0, 0], [0, c, s], [0, -s, c]])     # rows: turned to -x, and up
    turns = {'LookLeft': level, 'LookRight': level.T, 'LookUp': tip, 'LookDown': tip.T}
    around = eye.points - middle
    return replace(eye, moves={name: around @ turn - around for name, turn in turns.items()})
