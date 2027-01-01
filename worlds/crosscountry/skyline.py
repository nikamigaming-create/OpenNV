"""What one sees beyond the loaded squares of the road: its ground and everything that always stands there.

``worlds.farland`` makes it out of the finished plugin, as it does for Fallout 1, 2 and Tactics. This is what is different
here: the masters and archives of Tale of Two Wastelands, and the mountains of each stretch. What exists only with one way
of a road has a parent in the plugin, and nothing that has one goes into the far land.
"""
from functools import partial

from ..farland.ground import relief
from ..farland.make import Home
from .atlas import REGIONS, landforms
from .records import GAME, MASTERS, sources

KINDS = 'Meshes', 'Textures', 'Textures2', 'Main'


def archives():
    """The archives with models and pictures, the one that wins last. A mod that brings its own copy wins over the game's folder."""
    folders = [*dict.fromkeys(source.path.parent for source in reversed(list(sources()))), GAME]
    names = [f'{stem} - {kind}.bsa' for stem in ('Fallout', *(name[:-4] for name in MASTERS)) for kind in KINDS]
    found = (next((folder / name for folder in folders if (folder / name).is_file()), None) for name in names)
    return [path for path in found if path]


def ranges(r, x, y, out):
    """How high the country lies ``out`` units past the border of a stretch: low rises first, then hills, and the mountains only far out.
    Three lines behind each other, and not one wall behind the border."""
    hills, mountains = landforms.fade((out - 9000) / 16000), landforms.fade((out - 34000) / 42000)
    return 230 + r.peak * relief(x, y, r.seed) * (.16 + .3 * hills + .95 * mountains)


def home():
    """What the far land of the road is made from."""
    return Home(tuple(sources()), tuple(archives()), {r.key: partial(ranges, r) for r in REGIONS})
