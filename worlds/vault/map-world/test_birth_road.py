"""The river on the way to the Capital: its numbers, its marks and its order, read from the script and from the builder."""
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
ROAD, CLEAR, USED, ARRIVAL = ((HERE / 'begin' / name).read_text('ascii') for name in ('BirthRoad.txt', 'BirthClear.txt', 'BirthUsed.txt', 'ArrivalEast.txt'))
SOURCE = (HERE / 'birth_road.py').read_text('utf-8')
THINGS = re.findall(r"\('(\w+)', (?:lambda|water|handle|bar)", SOURCE.split('THINGS = (')[1].split('HOLD =')[0])
FIRST = 0x1F50


class River(unittest.TestCase):
    def test_every_thing_of_the_script_is_one_the_builder_places(self):
        self.assertEqual(THINGS, 'Dark Shut Water Handle Bar Panel Count'.split())
        used = {int(n) for n in re.findall(r'BuildRef iPkg (80\d\d)', ROAD + CLEAR)}
        places = set(range(FIRST, FIRST + len(THINGS)))
        self.assertEqual(used - {0x1F60, 0x1F61, 0x1F68, 0x1F69}, places - {FIRST + 1} | {FIRST + 1})
        self.assertIn(f'while iPart < {len(THINGS)}', CLEAR)

    def test_whatever_is_shown_is_put_away_again(self):
        for number in range(FIRST, FIRST + len(THINGS)):
            if number in (FIRST, FIRST + 1):
                continue                                                # the two boxes of black end with BirthClear and ArrivalEast
            self.assertRegex(ROAD, rf'BuildRef iPkg {number}\b[\s\S]*?SetPosEx 0 \(0 - 27000\) \(0 - 900\)')
        self.assertIn('8017', ARRIVAL)
        self.assertLess(ARRIVAL.index('8017'), ARRIVAL.index('StartQuest rBirth'))

    def test_marks_end_with_the_river(self):
        for mark in set(re.findall(r'"([*_]FCBirth\w+)"', ROAD + USED)):
            self.assertIn(f'player.AuxVarErase "{mark}"', CLEAR)

    def test_the_black_leaves_the_eyes_only_after_the_road(self):
        self.assertIn('if iPart != 1 || player.AuxVarGetFlt "_FCTripPhase" != 7', CLEAR)

    def test_her_door_opens_with_or_without_the_driver(self):
        self.assertIn('(player.AuxVarGetFlt "*FCBirthUsed" && fTime > 0.6) || fTime > 16', ROAD)

    def test_the_steps_are_all_there_and_nobody_explains_them(self):
        self.assertEqual([int(n) for n in re.findall(r'let iNext := (\d)', ROAD)], [1, 2, 3, 4, 5])
        self.assertNotIn('MessageBox', ROAD)
        for word in ('clone', 'copied you', 'reborn', 'dead'):
            self.assertNotIn(word, (ROAD + SOURCE).lower())


if __name__ == '__main__':
    unittest.main()
