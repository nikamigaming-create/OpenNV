"""Scenes that the people of the lands play themselves, in the land's own places.

    python -m worlds.cast.scene words <scene> <folder>                       what the voice studio has to record
    python -m worlds.cast.scene play <scene> <folder> <land> <our Data>      the scene as a small mod

On a flat screen the player's eyes are the camera. In the headset nobody's head is ever moved: there the player stands in one
place of each room, and the same people play the same moments round them. Any key ends a scene and puts the player where it ends.
"""
import importlib
import json
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import numpy as np

from ..classic import nif, voices
from ..crosscountry import records as R
from ..names import MAKER
from . import direction
from .mod import fields, masters

PLUGIN = 'CastScene.esp'
FIRST = 0x800
TAKES = 'abc'
FLOOR = (-300, -300, -8), (300, 300, 0)
BLACK = 24.                                      # half the side of the box that is black from inside


@dataclass(frozen=True)
class Voice:
    """What somebody sounds like, in words for the studio, and where the game looks for voices of their kind."""
    sound: str
    folder: str = 'MaleAdult01Default'


@dataclass(frozen=True)
class Line:
    """``cut``: which part of it is heard. ``steel``: it comes through a closed vault door."""
    voice: str
    words: str
    gesture: int = 0
    cut: float = 1.
    steel: bool = False

    @property
    def heard(self):
        """The words up to the cut."""
        said = self.words.split()
        return self.words if self.cut == 1 else ' '.join(said[:round(len(said) * self.cut)]) + '...'


@dataclass(frozen=True)
class Cue:
    at: float
    line: str


@dataclass(frozen=True)
class Shot:
    """From one place to another in so many seconds: turn round the middle, distance and height; the height one looks at; the view in degrees."""
    seconds: float
    start: tuple
    end: tuple
    look: tuple
    wide: tuple


@dataclass(frozen=True)
class Actor:
    """Who, the number of the person in the land, turn and distance from the middle, and which way they face from there."""
    voice: str
    person: int
    at: tuple
    faces: float
    motion: int = 0
    turns: float = 0.                            # when they show their back


@dataclass(frozen=True)
class Roll:
    """A wheel of steel that rolls into its place and is then pushed home. All times count from the start of its sound."""
    door: int
    start: float
    begins: float
    rolls: float
    far: float
    middle: tuple
    before: float
    pushes: tuple
    sound: int


@dataclass(frozen=True)
class Place:
    cell: int
    middle: tuple
    facing: float
    stand: tuple
    actors: tuple
    shots: tuple
    cues: tuple
    sounds: tuple = ()                           # when, and the number of the game's own sound
    roll: Roll | None = None

    def around(self, turn, far, high=0.):
        way = math.radians(self.facing + turn)
        return self.middle[0] + far * math.sin(way), self.middle[1] + far * math.cos(way), self.middle[2] + high

    @property
    def seconds(self):
        return sum(shot.seconds for shot in self.shots)


# ---- voices
def words(scene, folder):
    """Every line three times, the first takes of all of them first: the studio learns a voice from its first lines."""
    rows = [dict(take=f'{name}-{take}.flac', voice=scene.VOICES[line.voice].sound, words=line.words) for take in TAKES for name, line in scene.LINES.items()]
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'lines.json').write_text(json.dumps(rows, indent=1), encoding='utf8')


def chosen(folder, name):
    """The take of middling length: the others hurry or dawdle."""
    takes = {take: voices.heard(('-i', str(folder/'voices'/f'{name}-{take}.flac'))) for take in TAKES}
    middle = median(len(y) for y in takes.values())
    return min(takes.values(), key=lambda y: abs(len(y) - middle))


def through_steel(y):
    """What is left of a voice behind a hand's breadth of steel."""
    order = [*voices.FFMPEG, '-f', 'f32le', '-ar', str(voices.RATE), '-ac', '1', '-i', 'pipe:0', '-af', 'lowpass=f=620:p=2,lowpass=f=900,equalizer=f=240:t=q:w=1.2:g=5,aecho=.8:.5:37|61:.28|.18',
             '-f', 'f32le', 'pipe:1']
    return np.frombuffer(subprocess.run(order, input=y.astype('<f4').tobytes(), capture_output=True, check=True).stdout, '<f4').astype(float)


def speech(scene, folder, target, stems):
    """Writes every line and its mouth for the game. Gives the seconds of each."""
    voices.start()
    long = {}
    for name, line in scene.LINES.items():
        y = chosen(folder, name)
        if line.cut < 1:
            y = y[:int(len(y) * line.cut)] * np.minimum(1, np.arange(int(len(y) * line.cut))[::-1] / (.06 * voices.RATE))
        y = through_steel(y) * .8 if line.steel else y
        place = target/scene.VOICES[line.voice].folder
        place.mkdir(parents=True, exist_ok=True)
        long[name] = voices.finish(y, line.heard, str(place/stems[name]))
    return long


def overlaps(scene, long):
    """Nobody talks over anybody, and nobody talks into the next room."""
    for place in scene.PLACES:
        ends = [cue.at for cue in place.cues[1:]] + [place.seconds]
        for cue, end in zip(place.cues, ends):
            if cue.at + long[cue.line] > end + .3:
                yield f'{cue.line}: {cue.at:.1f} s + {long[cue.line]:.1f} s runs over {end:.1f} s'


# ---- records
class Numbers:
    """The numbers of the scene's own records, by what they are for."""

    def __init__(self, own):
        self.own, self.given = own, {}

    def __getitem__(self, name):
        return self.given.setdefault(name, self.own | FIRST + len(self.given))


def black(size):
    """A box that is black from inside."""
    corner = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    sides = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    faces = np.array([t for a, b, c, d in sides for t in ((a, b, c), (a, c, d), (a, c, b), (a, d, c))])
    skin = nif.Skin('textures\\landscape\\scrubdirtstripNV01.dds')
    return nif.Mesh(skin, corner * size, -nif.unit(corner), np.zeros((8, 2)), np.tile([0., 0, 0, 1], (8, 1)), faces)


def things(numbers, folder):
    """The blind and the floor: a mesh and a record for each."""
    low, high = FLOOR
    corner = np.array([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], float)
    solid = corner, np.array(((1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4)))
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'blind.nif').write_bytes(nif.static('FCCastBlind', [black(BLACK)]))
    (folder/'floor.nif').write_bytes(nif.static('FCCastFloor', [black(.02)], solid))
    size = {'blind': (-24,) * 3 + (24,) * 3, 'floor': low + high}
    return b''.join(R.rec('STAT', numbers[name], R.sub('EDID', f'FCCast{name.title()}') + R.sub('OBND', R.P('<6h', *size[name])) + R.sub('MODL', f'FCWorlds\\Cast\\{name}.nif'))
                    for name in ('blind', 'floor'))


def topic(scene, name):
    return f'FCSay{name.title()}'[:15]


def talk(scene, numbers):
    """A quest that holds the lines, and one topic with one answer for each. Also the names of their files."""
    quest = f'FC{scene.NAME}'[:10]
    stems, rows = {}, b''
    for name, line in scene.LINES.items():
        own, info = numbers[f'topic {name}'], numbers[f'info {name}']
        stems[name] = f'{quest}_{topic(scene, name)}_{info & 0xffffff:08x}_1'.lower()
        said = (R.sub('DATA', bytes(4)) + R.sub('QSTI', numbers['quest']) + R.sub('TRDT', R.P('<IIIB3xIB3x', 0, 50, 0, 1, 0, 1)) + R.sub('NAM1', line.heard) + R.sub('NAM2', '') + R.sub('NAM3', '')
                + (R.sub('SNAM', line.gesture) if line.gesture else b'') + R.sub('NEXT', b''))
        rows += R.rec('DIAL', own, R.sub('EDID', topic(scene, name)) + R.sub('QSTI', numbers['quest']) + R.sub('FULL', topic(scene, name)) + R.sub('PNAM', R.P('<f', 50)) + R.sub('DATA', bytes((1, 0))))
        rows += R.group(own, 7, R.rec('INFO', info, said))
    quest = R.rec('QUST', numbers['quest'], R.sub('EDID', quest) + R.sub('FULL', scene.NAME) + R.sub('DATA', R.P('<BB2xf', 0x11, 84, 0)))
    return stems, rows, quest


def cell(raw, land, place, number, numbers):
    """The land's own room with our people in it. They are not there until the scene calls them."""
    own = land | place.cell
    refs = b''.join(R.ref(numbers[f'{name} {number}'], numbers[name], direction.put_away(place), persist=True) for name in ('blind', 'floor'))
    for k, actor in enumerate(place.actors):
        x, y, z = place.around(*actor.at)
        refs += R.ref(numbers[f'actor {number} {k}'], land | actor.person, (x, y, z + 6), place.facing + actor.faces, persist=True, flags=0x800, kind='ACHR')
    room = R.rec('CELL', own, b''.join(R.sub(t.decode(), v) for t, v in fields(raw, own, b'CELL')))
    index = place.cell
    return R.group(R.u(index % 10), 2, R.group(R.u(index // 10 % 10), 3, room + R.children(own, 8, refs)))


def play(scene, folder, land, ours):
    raw = (land/scene.LAND).read_bytes()
    above = [*masters(raw), scene.LAND]
    numbers, home = Numbers(len(above) << 24), len(above) - 1 << 24
    stats = things(numbers, ours/'meshes/FCWorlds/Cast')
    stems, topics, quest = talk(scene, numbers)
    long = speech(scene, folder, ours/f'sound/voice/{PLUGIN}', stems)
    print({name: seconds for name, seconds in long.items()})
    for fault in overlaps(scene, long):
        print('TOO LONG', fault)
    rooms = b''.join(cell(raw, home, place, n, numbers) for n, place in enumerate(scene.PLACES, 1))
    kept, R.MASTERS = R.MASTERS, tuple(above)
    data = R.group('STAT', 0, stats) + R.group('CELL', 0, rooms) + R.group('DIAL', 0, topics) + R.group('QUST', 0, quest)
    (ours/PLUGIN).write_bytes(R.plugin(data, FIRST + 0x1000, description=f'{MAKER} | a scene, for trials'))
    R.MASTERS = kept
    scripts = ours/'NVSE/user_defined_functions/FCCast'
    scripts.mkdir(parents=True, exist_ok=True)
    for name, text in direction.scripts(scene, numbers, PLUGIN).items():
        (scripts/name).write_text(text, encoding='ascii')
    begins = ours/'NVSE/plugins/scripts/ln_CastScene.txt'
    begins.parent.mkdir(parents=True, exist_ok=True)
    begins.write_text(direction.LISTENS, encoding='ascii')


def main(what, name, folder, *more):
    scene = importlib.import_module(f'{__package__}.{name}')
    if what == 'words':
        words(scene, Path(folder))
    else:
        play(scene, Path(folder), *map(Path, more))


if __name__ == '__main__':
    main(*sys.argv[1:])
