"""A thing that stands still, or that a script moves: its model in the mod's folder and its record."""
import numpy as np

from . import nif
from .records import P, field, record

MODELS = 'KingTide'


def write(out, key, name, build, extra=(), nodes=(), solid=True, skins=None):
    """A thing as a model of the game. Gives its bounds."""
    path = out / 'meshes' / MODELS / f'{name}.nif'
    path.parent.mkdir(parents=True, exist_ok=True)
    made = (build.meshes(skins) if build else []) + list(extra)
    path.write_bytes(nif.static(key + name, made, build.solid() if build and solid else None, nodes=nodes))
    points = np.concatenate([m.v for m in made])
    return tuple(np.clip(np.floor(points.min(0)), -32000, 32000).astype(int)), tuple(np.clip(np.ceil(points.max(0)), -32000, 32000).astype(int))


def said(key, name, kind, form, bounds, title='', model=''):
    """Its record. ``model``: where its model lies, if it is not one of ours."""
    text = field('EDID', key + name) + field('OBND', P('<6h', *bounds[0], *bounds[1])) + (field('FULL', title) if title else b'') + field('MODL', model or f'{MODELS}\\{name}.nif')
    return record(kind, form, text)
