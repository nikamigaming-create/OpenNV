"""A road sign is as solid as it looks: its panel and both posts, and nothing where one sees between them."""
import sys, tempfile, unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'worlds/inspector')]
import shapes
from rays import SOLID
from worlds.crosscountry import signs


class Signs(unittest.TestCase):
    def test_solid_where_it_is_drawn(self):
        with tempfile.TemporaryDirectory() as folder:
            signs.nif('road0000', directory=Path(folder))
            model = shapes.read((Path(folder) / 'road0000.nif').read_bytes())
        hard = (model.kinds & SOLID) > 0
        drawn, solid = model.corners[~hard], model.corners[hard]
        np.testing.assert_allclose(solid.min((0, 1)), drawn.min((0, 1)), atol=8)
        np.testing.assert_allclose(solid.max((0, 1)), drawn.max((0, 1)), atol=8)
        under = solid[solid[..., 2].min(1) < 90]
        self.assertGreater(np.abs(under[..., 0]).min(), 80, 'one walks between the posts')


if __name__ == '__main__':
    unittest.main()
