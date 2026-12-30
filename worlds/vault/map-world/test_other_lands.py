"""The roads to the other lands, without a game: the plugin records and the scripts have to name the same things."""
from pathlib import Path
import re
import sys
import unittest

LOCAL = Path('D:/code/OpenNV/local/map-world')
sys.path[:0] = [str(LOCAL), str(LOCAL / 'stage')]
import other_lands as lands

BEGIN = Path(__file__).with_name('begin')
SCRIPTS = {path.stem: '\n'.join(line.partition(';')[0].rstrip() for line in path.read_text('ascii').splitlines()) for path in BEGIN.glob('Land*.txt')}
OURS = range(0x1E00, 0x1F00)


def rows(data):
    at = 0
    while at < len(data):
        kind, size = data[at:at + 4], int.from_bytes(data[at + 4:at + 8], 'little')
        if kind == b'GRUP':
            yield from rows(data[at + 24:at + size])
            at += size
        else:
            number = int.from_bytes(data[at + 12:at + 16], 'little')
            yield kind.decode(), number & 0xffffff, data[at + 24:at + 24 + size]
            at += 24 + size


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, uses, stats, lamps = lands.records(0x010009B0)
        notes, quests = lands.lists()
        cls.rows = list(rows(b''.join((*uses, *stats, *lamps, *notes, *quests, *lands.places()))))
        cls.kinds = {number: kind for kind, number, _ in cls.rows}

    def test_numbers_are_ours_and_used_once(self):
        numbers = [number for _, number, _ in self.rows]
        self.assertEqual(len(numbers), len(set(numbers)))
        self.assertTrue(all(number in OURS for number in numbers))

    def test_what_the_scripts_take_hold_of_exists(self):
        asked = {int(n) for text in SCRIPTS.values() for n in re.findall(r'BuildRef iPkg (\d+)', text)}
        asked |= {7720 + k for k in range(5)} | {7714 + k for k in range(4)} | {7744 + k for k in range(6)}
        for number in asked & set(OURS):
            self.assertEqual(self.kinds.get(number), 'REFR', hex(number))

    def test_each_land_with_a_truck_has_its_note_and_quest(self):
        for land in (3, 4):
            self.assertEqual((self.kinds[7757 + land], self.kinds[7759 + land]), ('QUST', 'NOTE'))

    def test_goals_point_at_persistent_things_of_ours(self):
        for kind, _, data in self.rows:
            if kind == 'QUST':
                for target in re.findall(rb'QSTA\x08\0(....)', data, re.S):
                    self.assertEqual(self.kinds[int.from_bytes(target, 'little') & 0xffffff], 'REFR')


class Scripts(unittest.TestCase):
    def test_blocks_close(self):
        for name, text in SCRIPTS.items():
            words = [line.split()[0] for line in text.splitlines() if line.strip()]
            self.assertEqual(words.count('if'), words.count('endif'), name)
            self.assertEqual(words.count('while'), words.count('loop'), name)
            self.assertEqual((words.count('begin'), words[-1]), (1, 'end'), name)

    def test_every_name_is_declared(self):
        for name, text in SCRIPTS.items():
            known = set(re.findall(r'^(?:int|float|ref) (\w+)', text, re.M))
            bare = re.sub(r'"[^"]*"', '', text)
            self.assertEqual(set(re.findall(r'\b[irf][A-Z]\w*', bare)) - known, set(), name)

    def test_called_scripts_exist(self):
        for text in SCRIPTS.values():
            for called in re.findall(r'"FCVault/(\w+)\.txt"', text):
                self.assertTrue((BEGIN / f'{called}.txt').is_file(), called)

    def test_other_plugins_are_only_asked_for(self):
        """A land that is switched off stops at the board, and every thing taken from one is asked for by name."""
        for plugin in ('FCFallout1.esp', 'FCFallout2.esp', 'HighWater.esp'):
            self.assertIn(f'GetModIndex "{plugin}"', SCRIPTS['LandMap'])
        self.assertNotIn('MAST', (Path(__file__).with_name('other_lands.py')).read_text('utf-8'))

    def test_nobody_is_asked_in_a_box(self):
        for name, text in SCRIPTS.items():
            for box in re.findall(r'MessageBoxEx "([^"]*)"', text):
                self.assertEqual((name, box.count('|')), ('LandMap', 1))

    def test_views_change_only_in_the_dark(self):
        for name in ('LandDoor', 'LandFire', 'LandFlood', 'LandDrive'):
            for part in SCRIPTS[name].split('SetAngle')[1:]:
                before = SCRIPTS[name][:SCRIPTS[name].index(part)]
                self.assertTrue('if iBeat == 0' in before or 'rSign' in before[-20:], name)


if __name__ == '__main__':
    unittest.main()
