"""Makes the far land of finished worlds: ``python -m worlds.farland.make <folder of the land> <plugin> <world> ... [--into <folder>]``.

The folder holds the plugin with the land's own models and pictures, loose or in archives. Every builder ends with this one way,
and a world whose far land alone has to change needs no other step.
"""
import argparse
import io
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .. import nif_shapes
from ..classic import target
from ..names import ROAD_PLUGIN
from ..plugin_records import fields
from . import ground, models, survey, things
from .shelf import Shelf

WORKERS = 2                                     # each holds the lists of all archives


def masters_of(plugin):
    """The masters of a plugin in its own order."""
    size, = struct.unpack_from('<I', plugin, 4)
    return [survey.text(value).lower() for name, value in fields(plugin[24:24 + size]) if name == b'MAST']


@dataclass(frozen=True)
class Home:
    """What a plugin leans on."""
    sources: tuple                              # its masters, in its own order
    games: tuple                                # the archives of the games, the one that wins last
    beyond: dict = field(default_factory=dict)  # for a world how high the country round it lies, if not as ``ground.mountains`` says


def home(plugin):
    """The road crosses the lands of Tale of Two Wastelands. All other plugins stand on New Vegas."""
    if plugin == ROAD_PLUGIN:
        from ..crosscountry import skyline
        return skyline.home()
    return Home(tuple(target.sources()), tuple(target.archives()))


def shared_boards(plugin, worn):
    """The blank board for each detour sign of the road, whose words change with the trip."""
    if plugin.lower() != ROAD_PLUGIN.lower():
        return {}
    from ..crosscountry.records import SELF
    from ..crosscountry.signs import BLANK_DETOUR, DETOUR
    blank = SELF + BLANK_DETOUR
    if blank not in worn:
        return {}
    model, swapped, _ = worn[blank][1].partition('|')
    if not swapped:
        return {}
    return {base: blank for base in (SELF + n for n in DETOUR)
            if base in worn and worn[base][1].split('|')[0] == model}


def shared_things(plugin, land, worn):
    return survey.either_way(land.switched, worn, shared_boards(plugin, worn))


def make(folder, plugin, keys, into=None):
    """Writes the far land of the worlds ``keys`` into ``into``, or beside the plugin."""
    folder = Path(folder)
    into = Path(into or folder)
    raw = (folder / plugin).read_bytes()
    leans = home(plugin)
    if masters_of(raw) != [source.name.lower() for source in leans.sources]:
        raise ValueError(f'{plugin} leans on {masters_of(raw)}')
    shelf = Shelf(folder, leans.games)
    looks, paints = survey.bases(raw, leans.sources), survey.paints(raw, leans.sources)
    if any(model.startswith(survey.BLOCKS) for _, model in looks.values()):
        raise ValueError(f'The pieces of {plugin} are joined already. Its whole builder makes the far land first')
    worn = survey.dressed(looks, raw, leans.sources)
    for key in keys:
        began = time.time()
        land = survey.read(raw, key)
        country = ground.Country(land, leans.beyond.get(key, ground.mountains))
        pictures = {form: [_open(shelf, name) for name in paints[form]] for form in land.paint}
        tiles = ground.write(country, ground.Paint(country, pictures), into)
        land.things += [*country.crags(looks), *shared_things(plugin, land, worn)]
        names = {worn[base][1] for base, *_ in land.things if base in worn}
        far = models.models(names, shelf, target.CACHE / f'far-{key}.pickle', WORKERS)
        told = things.write(land, things.standing(land, worn, far), far, shelf, into)
        counts = sorted(told['triangles'])
        print(f"{key}: {tiles} tiles of ground, {told['things']} things in {told['tiles']} tiles of {counts[len(counts) // 2]} triangles, at most {counts[-1]}, "
              f"a sheet of {told['sheet']} at {told['units a pixel']:.1f} units a pixel, {time.time() - began:.0f} s", flush=True)


def _open(shelf, name):
    raw = shelf.read(nif_shapes.norm(name))
    if raw is None:
        raise FileNotFoundError(name)
    return Image.open(io.BytesIO(raw))


if __name__ == '__main__':
    asked = argparse.ArgumentParser()
    asked.add_argument('folder')
    asked.add_argument('plugin')
    asked.add_argument('worlds', nargs='+')
    asked.add_argument('--into')
    said = asked.parse_args()
    make(said.folder, said.plugin, said.worlds, said.into)
