"""The railway read from the game's own track, and the train that runs on it."""
import math
import unittest
from pathlib import Path

import numpy as np

from worlds.crosscountry import drivable_gyro, drivable_pickup, railway, war_train, warband
from worlds.crosscountry.records import GAME

OWNED = unittest.skipUnless((Path(GAME) / 'Fallout - Meshes.bsa').is_file(), "needs the player's own New Vegas")
STRAIGHT, CURVE = 'metro\\metroextrailsstrait01.nif', 'metro\\metroextrailscurve01.nif'


class LineTests(unittest.TestCase):
    def test_pieces_join_end_to_end_whichever_way_they_lie(self):
        laid = [(STRAIGHT, (0, 512 * i, 0, 0, 0, math.pi * (i % 2))) for i in (2, 0, 3, 1)] + [(STRAIGHT, (9000, 0, 0, 0, 0, 0))]
        chains = railway.lines(laid)
        self.assertEqual([round(railway.length(c)) for c in chains], [2048, 512])
        self.assertTrue(np.allclose(chains[0][:, 2], railway.TOP))

    def test_a_curve_leaves_the_way_it_came_in(self):
        curve = railway.middle(CURVE)
        steps = np.diff(curve, axis=0)
        turns = np.degrees(np.arctan2(steps[:, 0], steps[:, 1]))
        self.assertLess(turns[0], 4)                                   # straight on from the piece before it
        self.assertTrue((np.diff(turns) > 0).all())
        self.assertAlmostEqual(np.ptp(np.linalg.norm(steps, axis=1)), 0, places=6)

    def test_overlaps_do_not_send_the_train_backwards(self):
        line = railway.even(np.array([(0, 0, 0), (0, 2048, 0), (0, 2044, 4), (0, 4096, 4)], float))
        self.assertTrue((np.diff(line[:, 1]) > 200).all())

    @OWNED
    def test_the_western_line_can_be_ridden(self):
        line = railway.western(GAME)
        steps = np.diff(line, axis=0)
        way = np.degrees(np.unwrap(np.arctan2(steps[:, 0], steps[:, 1])))
        self.assertGreater(railway.length(line), 95_000)
        self.assertLess(np.abs(np.diff(way)).max(), 6)
        self.assertLess(np.degrees(np.arcsin(np.abs(steps[:, 2]) / railway.STEP)).max(), 1)


class TrainTests(unittest.TestCase):
    def test_every_number_is_used_once(self):
        gangs = [n for gang in warband.GANGS for n in warband.ids(gang)]
        numbers = [*drivable_pickup.CARS.values(), *drivable_gyro.IDS.values(), *gangs, *war_train.IDS.values()]
        self.assertEqual(len(set(numbers)), len(numbers))

    @OWNED
    def test_the_rails_fit_in_a_script(self):
        """Past 16 KB of compiled script the game does not complain, it falls over. A number takes 9 bytes, a loop some 150."""
        scripts = dict(war_train.rails(GAME))
        self.assertEqual(list(scripts), ['X', 'Y', 'Z'])
        for script in scripts.values():
            self.assertLess(max(map(len, script.splitlines())), 500)
            self.assertLess(script.count(',') * 10 + script.count('while ') * 200, 10_000)

    @OWNED
    def test_everything_bolted_on_holds_to_its_car(self):
        """Nothing hangs in the air: each piece meets the car, or another that does."""
        from worlds.crosscountry import garage_fit, salvage
        stock = salvage.Parts(GAME)
        for car, (source, yaw, _) in war_train.CARS.items():
            with self.subTest(car):
                rig = war_train.dressed(stock, car)
                self.assertEqual(war_train.loose(stock, car, rig), [])


if __name__ == '__main__':
    unittest.main()
