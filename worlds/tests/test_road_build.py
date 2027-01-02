"""What the road builder refuses before it writes anything."""
import contextlib
import io
import os
import unittest
from unittest.mock import patch

from worlds.crosscountry import build

ELSEWHERE = {'FC_ROAD_BUILD': 'preview/Data', 'FC_ROAD_WORK': 'preview/work'}


class Arguments(unittest.TestCase):
    def refused(self, *words):
        with contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit):
            build.arguments(words)
        return said.getvalue()

    def test_a_part_of_the_road_never_lands_on_the_whole(self):
        for missing in ELSEWHERE:
            with patch.dict(os.environ, {**ELSEWHERE, missing: ''}):
                self.assertIn('the road that is played', self.refused('--only', '3'))

    def test_a_part_of_the_road_makes_its_own_land(self):
        with patch.dict(os.environ, ELSEWHERE):
            self.assertEqual(build.arguments(['--only', '3']).only, [3])
            self.assertIn('--reuse-land', self.refused('--only', '3', '--reuse-land'))


if __name__ == '__main__':
    unittest.main()
