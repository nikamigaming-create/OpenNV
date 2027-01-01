"""What the games built with one side only has a back. Needs the games: python -m unittest worlds.tests.test_lining"""
import io
import unittest

import numpy as np

from worlds import nif_shapes
from worlds.crosscountry import boards, lining
from worlds.crosscountry.strewn import models
from worlds.inspector_files import read


def facing(raw, every=False):
    """Each open triangle, or with ``every`` each one, as its three places in turning order, lowest first, and its normal's side."""
    found = set()
    for shape in nif_shapes.read_stream(io.BytesIO(raw)):
        if shape['hidden'] or shape['mat']['double']:
            continue
        places = np.round(shape['v'] * 10).astype(int)
        opened = lining.loose_ends(shape['v'], shape['t'])
        for triangle, loose in zip(places[shape['t']].tolist(), opened):
            low = triangle.index(min(triangle))
            if loose or every:
                found.add(tuple(map(tuple, triangle[low:] + triangle[:low])))
    return found


class Lining(unittest.TestCase):
    def test_every_open_surface_can_be_seen_from_behind(self):
        for model in (*(models()[base] for base in lining.NEEDS), boards.MODELS[boards.GREEN][0], boards.MODELS[boards.CREAM][0]):
            before = facing(read('meshes\\' + model))
            after = facing(lining.lined(read('meshes\\' + model)), every=True)
            bare = [t for t in before if (t[0], t[2], t[1]) not in after]
            self.assertFalse(bare, (model, len(bare), len(before)))
            self.assertLessEqual(before, after, model)

    def test_a_back_is_lit_from_its_own_side(self):
        for shape in nif_shapes.read_stream(io.BytesIO(lining.lined(read('meshes\\' + models()[0x161991])))):
            a, b, c = (shape['v'][shape['t'][:, i]] for i in range(3))
            way = np.cross(b - a, c - a)
            good = (way * shape['n'][shape['t']].mean(1)).sum(1) > 0
            self.assertGreater(np.average(good, weights=np.linalg.norm(way, axis=1)), .97)

    def test_a_sign_has_no_letters_on_its_back(self):
        model = boards.MODELS[boards.GREEN][0]
        before, after = (nif_shapes.read_stream(io.BytesIO(raw)) for raw in (read('meshes\\' + model), lining.lined(read('meshes\\' + model), plain=True)))
        for old, new in zip(before, after):
            self.assertLess(np.ptp(new['uv'][len(old['uv']):], axis=0).max(initial=0), .01)

    def test_numbers_are_free(self):
        self.assertEqual(len(set(lining.LINED.values())), len(lining.NEEDS))


if __name__ == '__main__':
    unittest.main()
