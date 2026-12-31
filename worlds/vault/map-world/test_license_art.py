"""The blank license is our own two-ink drawing and leaves every live field clear."""
import sys
import unittest

import numpy as np
from PIL import Image

import license_card


class LicenseArt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Image.open(license_card.asset()) as stock:
            cls.mode, cls.size = stock.mode, stock.size
            cls.sheet = np.asarray(stock.convert('RGB'), np.float32)

    def test_stock_is_what_the_script_prints(self):
        sys.path.insert(0, str(license_card.asset().parent))
        self.addCleanup(sys.path.pop, 0)
        import draw_card
        self.assertEqual((self.mode, self.size), ('RGB', draw_card.SIZE))
        printed = np.asarray(draw_card.card(), np.float32)
        # Another Pillow may round an edge differently. The picture must agree.
        self.assertLess(np.abs(printed - self.sheet).mean(), 1.5)

    def test_photo_name_scores_and_issue_line_are_blank(self):
        boxes = [(56, 331, 448, 823), (500, 297, 1200, 355), (314, 886, 1180, 940)]
        boxes += [(x - 24, 746, x + 24, 842) for x in license_card.COLUMNS]
        for x0, y0, x1, y1 in boxes:
            light = self.sheet[y0:y1, x0:x1].mean(axis=2)
            self.assertLess((light < 140).mean(), .004, (x0, y0))


if __name__ == '__main__':
    unittest.main()
