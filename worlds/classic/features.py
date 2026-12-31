"""Move a borrowed head to somebody else's, by the words in which the shared cast describes a face.

The sliders are the game's own (facegen/si.ctl). 0 is an ordinary face, five steps either way a strong feature and ten
nearly a caricature. OpenNV reads the same words in the same way: see ClassicFaceShape there.
"""
import hashlib
import io
import random
import struct
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache

import numpy as np

from ..cinematic.crossing_assets import BSA
from .target import DATA

BONES, SKIN = 0, 2
POPULATIONS = 5
AGE, SEX = 0, 1
EVEN = 'SkinEven'                       # tenths of the head's own colouring to take away; how dark it is stays
# Our word, the group and number of the slider, and whether more of the word is its upper end.
WORDS = {'BrowHigh': (BONES, 0, -1), 'CheekbonesHigh': (BONES, 3, 1), 'CheekbonesStrong': (BONES, 4, 1),
         'CheeksHollow': (BONES, 7, 1), 'ChinForward': (BONES, 10, 1), 'ChinLarge': (BONES, 12, 1),
         'ChinWide': (BONES, 14, -1), 'EyesLarge': (BONES, 16, 1), 'EyesApart': (BONES, 18, 1),
         'FaceHeavy': (BONES, 21, -1), 'FaceGaunt': (BONES, 22, 1), 'FaceWide': (BONES, 23, 1),
         'ForeheadLarge': (BONES, 24, 1), 'JawForward': (BONES, 27, 1), 'JawWide': (BONES, 28, -1),
         'MouthSad': (BONES, 32, 1), 'LipsFull': (BONES, 34, 1), 'NoseBridgeLow': (BONES, 41, 1),
         'NoseBridgeLong': (BONES, 42, 1), 'NostrilsLarge': (BONES, 46, 1), 'NoseLong': (BONES, 53, 1),
         'NoseUp': (BONES, 54, 1), 'Stubble': (SKIN, 1, 1), 'SkinLight': (SKIN, 29, 1), 'CheekLines': (SKIN, 25, 1),
         'Ruddy': (SKIN, 32, -1)}
# A ghoul has no flesh on the skull.
WASTED = {'FaceHeavy': -6, 'FaceGaunt': 7, 'CheeksHollow': 7, 'CheekbonesStrong': 5, 'LipsFull': -1, 'EyesLarge': -2,
          'NoseLong': -4}
ORDINARY, MOST = 1.9, 4.2


@dataclass(frozen=True)
class Face:
    """The three rows of numbers that make a head: its even and uneven shape, and its skin."""
    even: np.ndarray
    uneven: np.ndarray
    skin: np.ndarray

    def __add__(self, other):
        return Face(self.even + other.even, self.uneven + other.uneven, self.skin + other.skin)

    def __sub__(self, other):
        return Face(self.even - other.even, self.uneven - other.uneven, self.skin - other.skin)


class Sliders:
    """The controls of a head and the axes of its age and sex, read from the game's own file."""

    def __init__(self, raw):
        file = io.BytesIO(raw)
        numbers = lambda count: np.frombuffer(file.read(4 * count), '<f4').astype(float)
        whole = lambda: struct.unpack('<I', file.read(4))[0]
        if file.read(8) != b'FRCTL001':
            raise ValueError('These are not face sliders')
        file.read(8)                                        # the versions of the two bases
        sizes = [whole() for _ in range(4)]
        self.axes = []
        for size in sizes:
            group = []
            for _ in range(whole()):
                group.append(numbers(size))
                file.read(whole())                          # the label
            self.axes.append(group)
        straight = lambda: [[(numbers(size), numbers(1)[0]) for size in (sizes[BONES], sizes[SKIN])] for _ in (AGE, SEX)]
        self.traits = [straight() for _ in range(POPULATIONS)][0]

    @cached_property
    def shade(self):
        group, index, _ = WORDS['SkinLight']
        return self.axes[group][index]


@lru_cache(None)
def sliders():
    return Sliders(BSA(DATA / 'Fallout - Misc.bsa').read('facegen/si.ctl'))


def set_to(row, axis, value):
    """The row with exactly this much of one slider."""
    return row + (value - row @ axis) * axis


def aged(row, traits, years):
    """The row at another age, the sex kept as it was."""
    axes = np.array([axis for axis, _ in traits])
    change = np.zeros(len(axes))
    change[AGE] = years - (row @ axes[AGE] + traits[AGE][1])
    return row + np.linalg.solve(axes @ axes.T, change) @ axes


def evened(skin, tenths):
    shade = sliders().shade
    return set_to(skin * (1 - tenths / 10), shade, skin @ shade)


def invented(who, ghoul=False):
    """A face that nobody else has: the same name always gives the same one. Colour and age of the skin stay."""
    chance = random.Random(hashlib.sha256(who.encode()).digest())
    out = {}
    for word in sorted(w for w, (group, _, _) in WORDS.items() if group == BONES):
        usual = WASTED.get(word, 0) if ghoul else 0
        out[word] = usual + max(-MOST, min(MOST, chance.gauss(0, ORDINARY))) * (.4 if usual else 1)
    return out


def moved(face, words, years=None):
    """A whole head, race and all, moved by the words of a description."""
    known = sliders()
    even, skin = face.even, face.skin
    if years is not None:
        even = aged(even, [trait[0] for trait in known.traits], years)
        skin = aged(skin, [trait[1] for trait in known.traits], years)
    if EVEN in words:
        skin = evened(skin, words[EVEN])
    for word, amount in words.items():
        if word == EVEN:
            continue
        group, index, sign = WORDS[word]
        axis = known.axes[group][index]
        if group == BONES:
            even = set_to(even, axis, sign * amount)
        else:
            skin = set_to(skin, axis, sign * amount)
    return replace(face, even=even, skin=skin)
