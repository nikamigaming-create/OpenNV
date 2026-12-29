"""Makes our own models for the scenery of Fallout Tactics.

    blender --background --python art/tactics/make.py -- <folder for the .glb files> [names or beginnings of names]

config/tactics-scenery-v1.json says which tile each of them stands for. The sizes come from the game's own pictures.
"""
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import furniture  # noqa: E402, F401  (all of these register their models)
import household  # noqa: E402, F401
import landmarks  # noqa: E402, F401
import town  # noqa: E402, F401
import wrecks  # noqa: E402, F401
# A model's chance comes from its place in the list, so newer ones follow the older.
import junk  # noqa: E402, F401
import machines  # noqa: E402, F401
import rooms  # noqa: E402, F401
import snow  # noqa: E402, F401
import streets  # noqa: E402, F401
import works  # noqa: E402, F401
import yards  # noqa: E402, F401
import trains  # noqa: E402, F401
import vehicles  # noqa: E402, F401
import giants  # noqa: E402, F401
import ruins  # noqa: E402, F401
import planes  # noqa: E402, F401
import mills  # noqa: E402, F401
import timber  # noqa: E402, F401
import pylon  # noqa: E402, F401
import tanks  # noqa: E402, F401
import kitchens  # noqa: E402, F401
import consoles  # noqa: E402, F401
import shelving  # noqa: E402, F401
import seats  # noqa: E402, F401
import boxes  # noqa: E402, F401
import outdoors  # noqa: E402, F401
import rugs  # noqa: E402, F401
from scenery import MODELS  # noqa: E402
from shapes import Shape  # noqa: E402

# These keep their own foot in the middle instead of the middle of their crown.
GROWN = ('sapling', 'gum', 'dead_', 'weeping', 'thorn', 'low_')


def make(folder, wanted):
    for number, (name, (maker, given)) in enumerate(MODELS.items()):
        if wanted and not any(name.startswith(word) for word in wanted):
            continue
        shape = Shape(1000 + number)
        maker(shape, *given)
        if shape.foot:
            shape.points = [p - Vector((*shape.foot, 0)[:3]) for p in shape.points]
        elif not name.startswith(GROWN):
            middle = Vector([(max(p[a] for p in shape.points) + min(p[a] for p in shape.points)) / 2 for a in range(2)] + [0])
            shape.points = [p - middle for p in shape.points]
        shape.save('tac_' + name, folder)


if __name__ == '__main__':
    given = sys.argv[sys.argv.index('--') + 1:]
    make(given[0], given[1:])
