import unittest

import reel_export as reel


class GameClock(unittest.TestCase):
    def test_holds_are_counted_once(self):
        frames = [i / 60 for i in range(121) if i not in range(33, 40)]
        count, ms = reel.stats(frames, 1)
        self.assertEqual(count, 53)
        self.assertAlmostEqual(ms, 1000 * 8 / 60)
        count, ms = reel.stats(frames, 2)
        self.assertEqual(count, 60)
        self.assertAlmostEqual(ms, 1000 / 60)
        count, ms = reel.stats([0, .5, 2.5], 1.75)
        self.assertEqual((count, ms), (0, 1000))

    def test_tags_use_game_time_including_capture_lead(self):
        row = dict(pictures=[40 + n/60 for n in range(121)], start=40.25,
                   route=dict(look='quality', rays=False, result=dict(crossing_s=[.1, .3, 1, 1.5])))
        data = reel.panel(row, "Test course", False)
        self.assertIn('60 FPS', data)
        self.assertIn('16.7 ms peak', data)
        self.assertIn('Measuring', data)
        self.assertNotIn('RAY AO', data)
        self.assertIn('4 of 4 cell boundaries crossed', data)
        self.assertNotIn('4 of 4 cell boundaries crossed', '\n'.join(
            s for s in data.splitlines() if s.startswith('Dialogue: 1,0:00:01.60,')))
        row['route'].update(rays=True, direction='entry', result=dict(use_s=.2, ready_s=.7, moving_s=1.1))
        door = reel.panel(row, 'Example door', True)
        self.assertIn('QUALITY + RAY AO', door)
        self.assertIn('Entering   /   Loading', door)
        self.assertIn('Entering   /   Movement confirmed', door)
        for unsafe in ('', 'x'*33, '{test}', 'test\nstop', r'test\Ntest'):
            with self.assertRaises(ValueError):
                reel.panel(row, unsafe, True)

    def test_timestamps_and_binary_pts(self):
        self.assertEqual(reel.stamp(59.9999), '0:01:00.00')
        self.assertEqual(reel.lookup([0, 16057, 42500]), 'if(lt(N,1),0,if(lt(N,2),16057,42500))')


if __name__ == '__main__':
    unittest.main()
