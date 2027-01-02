"""The clock runs to its hour in small steps, and nothing of ours jumps it."""
from pathlib import Path
import re
import unittest

BEGIN = Path(__file__).with_name('begin')
TICK = (BEGIN / 'ClockTick.txt').read_text(encoding='utf8')
STEP = float(re.search(r'if fStep > ([\d.]+)', TICK)[1])


def run(now, to):
    """ClockTo and ClockTick as they are written: the hours on the way."""
    left, seen = to - now, [now]
    left += 24 if left < -3 else -24 if left >= 24 else 0
    while left > 0:
        step = min(STEP, left)
        now, left = now + step, left - step
        seen.append(now)
        assert len(seen) < 600                     # ten seconds for a whole day, behind a dark screen
    return seen


class Clock(unittest.TestCase):
    def test_the_script_is_the_one_run_here(self):
        limits = set(re.findall(r'[\d.]*\.\d+', TICK.split('begin function')[1]))
        self.assertEqual(limits, {str(STEP)})
        self.assertIn('set GameHour to GameHour + fStep', TICK)
        self.assertIn('let fLeft := fLeft - fStep', TICK)
        to = (BEGIN / 'ClockTo.txt').read_text(encoding='utf8')
        for line in ('let fLeft := fHour - GameHour', 'if fLeft < (0 - 3)', 'let fLeft := fLeft + 24', 'elseif fLeft >= 24', 'let fLeft := fLeft - 24', 'if fLeft <= 0'):
            self.assertIn(line, to)

    def test_it_ends_at_the_hour_and_never_goes_back(self):
        for now, to in ((10, 20.5), (20.5, 10), (21.5, 30.5), (1, 31), (0.1, 23.9), (23.9, 0.1)):
            seen = run(now, to)
            self.assertAlmostEqual(seen[-1] % 24, to % 24)
            steps = [b - a for a, b in zip(seen, seen[1:])]
            self.assertGreater(min(steps), 0)
            self.assertLessEqual(max(steps), STEP + 1e-9)

    def test_a_scene_may_ask_at_every_frame(self):
        for past in (0, 0.01, 2.9):
            self.assertEqual(run(12.5 + past, 12.5), [12.5 + past])

    def test_vault_13_reveal_waits_for_both_clock_and_blackout(self):
        door = (BEGIN / 'LandDoor.txt').read_text()
        for beat, minimum, start, hour in ((3, 0.5, 20.5, 12.5), (6, 0.6, 12.5, 19.2)):
            with self.subTest(beat=beat):
                blackout = door.split(f'elseif iBeat == {beat}\n', 1)[1].split('    elseif', 1)[0]
                self.assertRegex(blackout, rf'Call rClock {re.escape(str(hour))}'
                                 rf'(?s:.*?)if fTime > {re.escape(str(minimum))}'
                                 rf' && \(player.AuxVarGetFlt "\*FCClockLeft"\) <= 0'
                                 rf'\s+let iNext := {beat + 1}')
                self.assertGreater(len(run(start, hour)) - 1, minimum * 60)

    def test_nothing_jumps_the_clock(self):
        for script in BEGIN.glob('*.txt'):
            if script.name != 'ClockTick.txt':
                self.assertNotRegex(script.read_text(encoding='utf8'), r'(?im)^\s*set +gamehour\b', script.name)


if __name__ == '__main__':
    unittest.main()
