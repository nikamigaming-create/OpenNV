"""Every line somebody can hear can be read, in time and in one piece."""
import re
import unittest
from pathlib import Path

import captions

BEGIN = Path(__file__).with_name('begin')


class Captions(unittest.TestCase):
    def test_every_number_the_radio_knows_has_its_words(self):
        text = captions.script()
        numbers = [int(n) for n in re.findall(r'if iCue == (\d+)', text)]
        self.assertEqual(numbers, [*range(1, 33), captions.CREW])
        self.assertIn('MessageExAlt', text)
        self.assertEqual(text.count('\n    if '), text.count('\n    endif'))

    def test_long_lines_stay_longer(self):
        shown = [(float(s), len(words)) for s, words in re.findall(r'MessageExAlt ([\d.]+) "(.*)"', captions.script())]
        self.assertEqual([s for s, _ in sorted(shown, key=lambda row: row[1])], sorted(s for s, _ in shown))
        self.assertLess(max(s for s, _ in shown), 14)

    def test_the_scripts_ask_for_them(self):
        self.assertIn('Call rCaption iCue', (BEGIN / 'Dispatch.txt').read_text())
        self.assertIn(f'Call rCall {captions.CREW}', (BEGIN / 'LandHook.txt').read_text())


if __name__ == '__main__':
    unittest.main()
