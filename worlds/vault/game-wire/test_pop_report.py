"""A made-up flight: a textured wall that comes nearer. A box that is suddenly there must be found, the wall alone must not."""
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

import pop_report


def flight(path, box_at=None, flicker=False):
    rough = np.random.default_rng(4).integers(60, 190, (90, 160, 3), dtype=np.uint8)
    wall = cv2.resize(rough, pop_report.SIZE, interpolation=cv2.INTER_CUBIC)
    film = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), 60, pop_report.SIZE)
    for number in range(24):
        picture = wall.copy()
        if box_at is not None and (number == box_at if flicker else number >= box_at):
            cv2.rectangle(picture, (600, 300), (640, 340), (0, 0, 0), -1)
        near = cv2.getRotationMatrix2D((480, 270), 0, 1 + number * .004)
        film.write(cv2.warpAffine(picture, near, pop_report.SIZE, borderMode=cv2.BORDER_REFLECT))
    film.release()


class Pops(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.film = Path(folder) / 'flight.mp4'

    def test_land_that_only_comes_nearer_is_no_pop(self):
        flight(self.film)
        self.assertEqual(pop_report.report(self.film, start=1)['pops'], 0)

    def test_a_box_out_of_nowhere_is_one(self):
        flight(self.film, box_at=12)
        found = pop_report.report(self.film, start=1)
        self.assertEqual(found['with_pops'], 1)
        self.assertGreater(found['pops'], 0)

    def test_a_flicker_counts_only_when_it_goes(self):
        flight(self.film, box_at=12, flicker=True)
        self.assertEqual([number for number, (_, new) in enumerate(pop_report.pops(self.film), 1) if new], [13])


if __name__ == '__main__':
    unittest.main()
