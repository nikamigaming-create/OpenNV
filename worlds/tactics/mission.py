"""One mission of the original game as OpenNV exported it, and where its places lie in New Vegas."""
from functools import cached_property

import numpy as np

from ..classic.lamps import FULL
from ..classic.source import FRAME, M
from .export import document

LIT, SMALL = 2., 2.            # how much farther a lamp reaches seen from the ground than from above, and the metres of one without a radius
GLOW = {'mission02': .7, 'mission03': .3}            # how strong the lamps are: by the quarry's bright day a strong one burns the picture out
DATUM = 32.                               # the height, in metres, at which nearly every mission lays its ground


class Mission:
    """The people, the zones and the scenery of one mission. All it needs is its name, such as ``mission01``."""

    def __init__(self, name):
        self.name = name
        places = [place['Mission'].rsplit('/', 1)[-1] for place in document('world/province')['Places']]
        self.number, self.title = places.index(name) + 1, document('world/province')['Places'][places.index(name)]['Name']
        self.story, self.scenery = document(f'missions/{name}'), document(f'districts/{name}')
        if not self.scenery['Outdoors']: raise ValueError(f'{name} lies under a roof and needs rooms, not land')
        low, high = np.array(self.scenery['From']), np.array(self.scenery['To'])
        self.middle = np.array([(low[0] + high[0]) / 2, DATUM, (low[2] + high[2]) / 2])

    def spot(self, places):
        """Places of the mission in game units, with the middle of the map at nothing."""
        return (np.asarray(places, 'f8') - self.middle) @ FRAME.T * M

    @cached_property
    def arrival(self):
        """Where the original puts somebody who comes alone."""
        return self.spot(next(thing['Is']['Position'] for thing in self.story['Fixtures'] if thing['Is'].get('Name') == 'SinglePlayerSpawn'))

    @property
    def lamps(self):
        """The fires and lamps where the original hung them, in the words of the older lands' ``Lamps``, with their places in the game."""
        for thing in self.story['Fixtures']:
            if thing['Is']['Kind'] != 'Light': continue
            lamp = thing['Lamp']
            strongest = max(1., *lamp['First'])
            yield {'range': LIT * lamp.get('Radius', SMALL), 'colour': [max(0., part) / strongest for part in lamp['First']], 'energy': FULL * GLOW.get(self.name, .5)}, self.spot(thing['Is']['Position'])

    def meshes(self, *kinds):
        """The surfaces of some kinds: points, normals, triangles, colours, materials, and whether they stop people."""
        array = self.scenery.array
        for mesh in self.scenery['Meshes']:
            if mesh['Kind'] not in kinds: continue
            yield array(mesh['Points']), array(mesh['Normals']), array(mesh['Order']).reshape(-1, 3), array(mesh['Colours']), array(mesh['Materials']), mesh['Solid']

    def tiles(self, kind):
        """The corners, in metres of the mission, of all tiles whose file lies in some folder of the original, or of all."""
        scenery = self.story['Scenery']
        tile, first, last = (self.story.array(scenery[name]) for name in ('Tile', 'From', 'To'))
        wanted = np.isin(tile, [number for number, said in enumerate(scenery['Tiles']) if not kind or f'/{kind}/' in said['File']])
        return np.minimum(first, last)[wanted], np.maximum(first, last)[wanted]

    @cached_property
    def scene(self): return self.scenery['Scene']

    @cached_property
    def places(self): return self.scenery.array(self.scene['Places']).reshape(-1, 4, 3).astype('f8')
