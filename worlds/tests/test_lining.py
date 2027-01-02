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
        if shape['hidden'] or shape['mat']['double'] or shape['mat']['unlit']:
            continue
        places = np.round(shape['v'] * 10).astype(int)
        opened = lining.loose_ends(shape['v'], shape['t'])
        for triangle, loose in zip(places[shape['t']].tolist(), opened):
            low = triangle.index(min(triangle))
            if loose or every:
                found.add(tuple(map(tuple, triangle[low:] + triangle[:low])))
    return found


def surface(triangles):
    places = np.array(sorted(triangles), float).reshape(-1, 3, 3)
    return np.linalg.norm(np.cross(places[:, 1] - places[:, 0], places[:, 2] - places[:, 0]), axis=1).sum()


class Lining(unittest.TestCase):
    def test_every_open_surface_can_be_seen_from_behind(self):
        for model in (*(models()[base] for base in lining.NEEDS), boards.MODELS[boards.GREEN][0], boards.MODELS[boards.CREAM][0]):
            before = facing(read('meshes\\' + model))
            after = facing(lining.lined(read('meshes\\' + model)), every=True)
            # What another plate covers from behind has its back already.
            every = np.array(sorted(facing(read('meshes\\' + model), every=True))) / 10
            bare = [t for t in before if (t[0], t[2], t[1]) not in after]
            bare = [t for t, covered in zip(bare, lining.backed(np.array(bare) / 10, every, lining.THICK + .3) if bare else ()) if not covered]
            # The places are rounded here, so a few slivers fall on the other side of the line: never more than a thousandth.
            self.assertLessEqual(surface(bare), .001 * surface(before), (model, len(bare), len(before)))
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
            if len(new['uv']) > len(old['uv']):
                self.assertLess(np.ptp(new['uv'][len(old['uv']):], axis=0).max(), .01)

    def test_what_has_a_back_gets_no_second_one(self):
        """Two plates in one place that look the same way: one of them would cover the letters of the other."""
        def twice(raw):
            places = [shape['v'][shape['t']] for shape in nif_shapes.read_stream(io.BytesIO(raw))]
            return sum(lining.backed(here, np.concatenate([np.zeros((0, 3, 3)), *(there[:, ::-1] for k, there in enumerate(places) if k != n)])).sum()
                       for n, here in enumerate(places))
        for model in {board[0] for kind, board in boards.MODELS.items() if kind != boards.PLATE}:
            raw = read('meshes\\' + model)
            self.assertLessEqual(twice(lining.lined(raw, plain=True)), twice(raw), model)

    def test_a_glow_stays_as_bright_as_it_is(self):
        model = next(name for name in models().values() if name.lower().endswith('nv_barrelpile03.nif'))
        before, after = (nif_shapes.read_stream(io.BytesIO(raw)) for raw in (read('meshes\\' + model), lining.lined(read('meshes\\' + model))))
        glows = [(len(a['t']), len(b['t'])) for a, b in zip(before, after) if a['mat']['unlit']]
        self.assertEqual(len(glows), 4)
        self.assertTrue(all(a == b for a, b in glows), glows)

    def test_numbers_are_free(self):
        self.assertEqual(len(set(lining.LINED.values())), len(lining.NEEDS))


if __name__ == '__main__':
    unittest.main()
