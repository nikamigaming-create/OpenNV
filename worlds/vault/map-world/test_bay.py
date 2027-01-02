"""Bay 2 after the King Tide has come home: what stands there, what its scripts name, and what a job takes. Nothing here starts the game."""
import re
import unittest
from pathlib import Path

import numpy as np

import bay
import gear
import stop
from wastes.plugin_records import records

HERE = Path(__file__).parent
REPOSITORY = next(p for p in HERE.parents if (p / 'worlds/classic/nif.py').is_file())
SCRIPTS = 'Bay', 'BayHolds', 'BayWakes', 'BayWork', 'BayUsed', 'BayGift'
LONGEST_LINE, LARGEST = 450, 16000
CAR = (-246, -122), (308, 122)                                            # the widest she gets, from the middle: back and right, front and left


def read(data):
    """Kind and flags of every record, by its number."""
    return {number: (kind.decode(), flags) for kind, number, flags, *_ in records(data)}


def texts():
    made = {'BaySheet': bay.sheet_script(), 'BayPick': bay.pick_script(), 'BayDone': bay.done_script()}
    return made | {name: (HERE / f'begin/{name}.txt').read_text(encoding='ascii') for name in SCRIPTS}


class BayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bases, called, still = bay.made(gear.letter)
        cls.bases, cls.called, cls.still = read(bases), read(called), read(still)
        cls.all = cls.bases | cls.called | cls.still

    def test_every_number_is_used_once_and_by_nobody_else(self):
        self.assertEqual(len(self.all), len(self.bases) + len(self.called) + len(self.still))
        self.assertTrue(all(bay.OWN | 0x1D00 <= number < bay.OWN | 0x1D40 for number in self.all))

    def test_what_a_script_calls_is_kept_by_the_game(self):
        for number, (_, flags) in self.called.items():
            self.assertTrue(flags & 0x400, hex(number))

    def test_scripts_name_only_what_is_there(self):
        kept = [stop.OWN | 0xED0, stop.OWN | 0xED1, stop.CELL]
        for name, text in texts().items():
            for number in re.findall(r'"OpenNV\.esp" "([0-9A-F]{6})"', text):
                self.assertIn(stop.OWN | int(number, 16), [*self.all, *kept], name)
            for other in re.findall(r'CompileScript "FCVault/(\w+)\.txt"', text):
                self.assertTrue(other in texts() or (HERE / f'begin/{other}.txt').is_file(), f'{name}: {other}')
        self.assertIn(f'({bay.FIRST_LIGHT - stop.OWN - 3} + iBeat)', texts()['BayWakes'])
        for name in ('Bay', 'BayWork'):
            self.assertIn(f'({bay.FIRST_CAR} + iJobs)', texts()[name])

    def test_the_lamps_that_go_out_are_the_bay_s_own(self):
        places = [(name, at) for name, *_, places, _ in stop.LIGHTS for at in places]
        self.assertEqual([places[k][0] for k in (0x10, 0x11)], ['Kept', 'Kept'])

    def test_the_game_can_read_the_scripts(self):
        for name, text in texts().items():
            self.assertLess(len(text), LARGEST, name)
            self.assertLessEqual(max(map(len, text.splitlines())), LONGEST_LINE, name)
            self.assertEqual(len(re.findall(r'(?m)^\s*if\b', text)), len(re.findall(r'(?m)^\s*endif\b', text)), name)
            for reference in set(re.findall(r'\br[A-Z]\w+', re.sub(r';.*|"[^"]*"', '', text))):
                self.assertRegex(text, rf'(?m)^ref {reference}$', name)
            for number in set(re.findall(r'\b[if][A-Z]\w+', re.sub(r';.*|"[^"]*"', '', text))):
                self.assertRegex(text, rf'(?m)^(int|float) {number}$', name)
            self.assertNotIn('iMod', re.sub(r';.*|"[^"]*"', '', text))

    def test_the_sheet_is_the_one_from_the_hotel(self):
        planned = (REPOSITORY / 'mods/king-tide/valet.py').read_text(encoding='utf8').split('WORK_PLANNED = """')[1].split('"""')[0]
        places = [planned.index(job.line) for job in bay.JOBS]
        self.assertEqual(places, sorted(places))

    def test_there_is_one_job_for_every_form_of_the_car(self):
        from worlds.crosscountry import drivable_king_tide, king_tide_works
        self.assertEqual(len(bay.JOBS), len(king_tide_works.WORKS))
        self.assertEqual(drivable_king_tide.IDS, tuple(range(bay.FIRST_CAR, bay.FIRST_CAR + len(bay.JOBS) + 1)))
        guns, rockets = (king_tide_works.WORKS.index(job) for job in ('guns', 'rockets'))
        self.assertEqual([k for k, job in enumerate(bay.JOBS) if job.paid], [guns, rockets])

    def test_jobs_get_harder(self):
        self.assertEqual([job.repair for job in bay.JOBS], sorted(job.repair for job in bay.JOBS))
        self.assertLessEqual(max(job.repair for job in bay.JOBS), 75)

    def test_she_has_room(self):
        """Between everything that stands in the bay and the car, parked as the crew leaves her, a person gets through."""
        x, y, _, _ = bay.CAR_IN_THE_BAY
        low, high = np.array(CAR[0]) + (x, y), np.array(CAR[1]) + (x, y)
        rows = bay.placed() + [(*row, 1.) for row in stop.ROOMS if abs(row[2] - y) < 410 and row[0] < stop.OWN]
        for row, shape in zip(rows, stop.shapes.placed(rows)):
            points = shape.reshape(-1, 3)[:, :2]
            apart = np.linalg.norm(np.maximum(np.maximum(low - points, points - high), 0), axis=1).min()
            self.assertGreater(apart, 50, row)

    def test_nothing_stands_in_the_wall_or_in_another_thing(self):
        hut = stop.garage.placed(*stop.BAY[1:])
        boxes = []
        for row, shape in zip(bay.placed(), stop.shapes.placed(bay.placed())):
            points = shape.reshape(-1, 3)
            for z in range(10, int(points[:, 2].max()), 40):
                near = points[abs(points[:, 2] - z) < 25]
                if len(near):
                    self.assertGreater(near[:, 1].min(), wall_at(hut, z) - 1, row)
            self.assertLess(abs(points[:, 2].min() + 2), 3, row)
            boxes.append((points[:, :2].min(0), points[:, :2].max(0), row))
        for k, (low, high, row) in enumerate(boxes):
            for other_low, other_high, other in boxes[k + 1:]:
                self.assertTrue((high < other_low + 6).any() or (other_high < low + 6).any(), (row, other))


def wall_at(hut, z):
    """How far north the south wall comes at this height, by what its triangles have there."""
    crossing = []
    for a, c in ((0, 1), (1, 2), (2, 0)):
        p, q = hut[:, a], hut[:, c]
        over = (p[:, 2] - z) * (q[:, 2] - z) < 0
        share = (z - p[over, 2]) / (q[over, 2] - p[over, 2])
        crossing.append(p[over] + share[:, None] * (q[over] - p[over]))
    points = np.concatenate(crossing)
    points = points[(abs(points[:, 0]) < 500) & (points[:, 1] < stop.BAY[2])]
    return np.median(points[:, 1])


if __name__ == '__main__':
    unittest.main()
