"""What grows beyond the edge of the original map: the same plants as inside it.

The older lands lie in the desert and are planted with its cacti, yuccas and Joshua trees. The missions lie in the Midwest, so
whatever of those would stand here gives its place to a tree or a bush of the mission itself. Rocks and wrecks stay.
"""
import re

import numpy as np

from ..classic import growth
from ..classic.growth import plant

DESERT_TREES = r'treejosh|yucca[ab]nv'
DESERT_BUSHES = r'cactus|yuccacnv|creosote|sagebrush'
TREES, BUSHES = r'tac_(sapling|gum_tree|dead_tree|fat_tree)', r'tac_(low_scrub|thorn_bush|thorn_small)'
WOODED = {'mission01': .35}               # how many of the bushes are trees as well, where the map is a wood


def grown(name, ground, standing):
    """Everything that grows, as (form of the game, or a model of ours, spot, yaw, scale)."""
    known, chance = growth.forms(), np.random.default_rng(2197)
    kinds = {known[model + '.nif'][0]: model for model, *_ in growth.KINDS if model + '.nif' in known}
    ours = {wanted: [(model, scale, spot[2] - ground.surface(*spot[:2])) for model, spot, _, scale in standing.places if re.match(wanted, model)] for wanted in (TREES, BUSHES)}
    for form, x, y, z, yaw, scale in plant(ground, lambda x, y, far: False):
        model = kinds.get(form, '')
        wanted = TREES if re.search(DESERT_TREES, model) else BUSHES if re.search(DESERT_BUSHES, model) else None
        if not wanted:
            yield form, (x, y, z), yaw, scale
            continue
        if wanted == BUSHES and chance.random() < WOODED.get(name, 0): wanted = TREES
        model, size, above = ours[wanted][chance.integers(len(ours[wanted]))]
        yield model, (x, y, float(ground.surface(x, y)) + float(above)), yaw, size * float(chance.uniform(.85, 1.2))
