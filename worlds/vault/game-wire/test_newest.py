"""Which renderer a private flat run gets."""
import os
import types
import unittest
from pathlib import Path
from unittest import mock

import newest


class Newest(unittest.TestCase):
    def test_a_flat_trial_gets_the_build_and_keeps_its_own_mods(self):
        trial = types.SimpleNamespace(PLUGINS=(), prepare=lambda root: {'Keys': Path('keys')})
        with mock.patch.dict(os.environ), mock.patch.object(newest, 'sound', lambda: 'abc'):
            os.environ.pop('FC_PLAIN', None)
            newest.use(trial)
            self.assertTrue(trial.DIRECT)
            self.assertEqual(trial.prepare(None), {'Keys': Path('keys'), 'Smooth Land': newest.READY})

    def test_nobody_has_two_shadows(self):
        for light, wanted in ((0, (('a', 1),)), (100, (('a', 1), *newest.ONE_SHADOW))):
            trial = types.SimpleNamespace(WISHES=(('a', 1),))
            with mock.patch.dict(os.environ), mock.patch.object(newest, 'LIGHT', light):
                os.environ.pop('FC_PLAIN', None)
                newest.use(trial)
            self.assertEqual(trial.WISHES, wanted)

    def test_the_headset_and_a_trial_with_its_own_renderer_are_left_alone(self):
        for trial in (types.SimpleNamespace(RENDERER=True), types.SimpleNamespace(DIRECT=False)):
            before = dict(vars(trial))
            newest.use(trial)
            self.assertEqual(vars(trial), before)

    def test_it_can_be_asked_to_stay_plain(self):
        trial = types.SimpleNamespace()
        with mock.patch.dict(os.environ, FC_PLAIN='1'):
            newest.use(trial)
        self.assertFalse(vars(trial))


if __name__ == '__main__':
    unittest.main()
