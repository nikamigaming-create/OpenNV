"""Offline checks. Run with python -B worlds/inspector/test_inspector.py."""
import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

import check
import go
import judge
import scene
import show
from lands import LANDS
from notes import Notes, FAULTY, UNSEEN, picture_set


class Switches(unittest.TestCase):
    def test_room_without_head_clearance_has_no_walkable_starts(self):
        rays = Mock(corners=np.zeros((1, 3, 3)))
        rays.cast.side_effect = [
            (np.array([100.]), np.array([0]), None),
            (np.array([100.]), np.array([-1]), None),
        ]
        rays.normal.return_value = np.array([[0., 0., 1.]])
        with patch('judge._afloat', return_value=np.array([0.])):
            with patch('judge._fits', return_value=(np.array([False]), np.array([0.]))):
                spots = judge.stand(SimpleNamespace(rays=rays), (0, 0), (32, 32), [(0, 0, 0)])
        self.assertEqual(spots.places.shape, (0, 3))

    def test_follow_enable_parents(self):
        things = [SimpleNamespace(number=k, off=True) for k in range(1, 6)]
        references = [
            ('REFR', 1, 0, [], ()),
            ('REFR', 2, 0, [(b'XESP', struct.pack('<IB3x', 1, 0))], ()),
            ('REFR', 3, 0, [(b'XESP', struct.pack('<IB3x', 2, 1))], ()),
            ('REFR', 4, 0, [(b'XESP', struct.pack('<IB3x', 3, 1))], ()),
            ('REFR', 5, 0, [], ()),
        ]
        scene._switch(things, references, {1: True})
        self.assertEqual([thing.off for thing in things], [False, False, True, False, True])
        scene._switch(things, references, {1: False})
        self.assertEqual([thing.off for thing in things], [True, True, False, True, True])
        with self.assertRaisesRegex(ValueError, 'No such reference'):
            scene._switch(things, references, {6: True})

    def test_cycle_is_an_error(self):
        things = [SimpleNamespace(number=1, off=True), SimpleNamespace(number=2, off=True)]
        loop = ('REFR', 2, 0, [(b'XESP', struct.pack('<IB3x', 2, 0))], ())
        with self.assertRaisesRegex(ValueError, 'Cyclic'):
            scene._switch(things, [loop], {1: False})


class Reports(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.plan = {
            'title': 'Workshop',
            'squares': {'A1': {'digest': 'first'}},
            'faults': [
                {'square': 'A1', 'what': 'Floats', 'thing': 'Tool', 'where': [12, 20, 31]},
                {'square': 'A1', 'what': 'Floats', 'thing': 'Tool', 'where': [13, 20, 31]},
            ],
        }
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        self.notes = Notes(self.folder)

    def test_each_finding_keeps_its_number_and_separate_review(self):
        self.assertIn('ray 0, unreviewed: Tool: Floats [at 12, 20, 31]', self.notes.list())
        self.notes.ray('0', '0', 'The tool is hung from a wire')
        self.notes.save()
        loaded = Notes(self.folder)
        self.assertNotIn('ray 0', loaded.list())
        self.assertIn('ray 1, unreviewed', loaded.list())
        self.assertEqual(loaded.verdicts()['A1'], UNSEEN)
        loaded.ray('1', '3')
        self.assertEqual(loaded.verdicts()['A1'], FAULTY)
        loaded.plan['squares']['A1']['digest'] = 'second'
        self.assertEqual(loaded.list().count('unreviewed'), 2)

    def test_invalid_notes_cannot_hide_a_finding(self):
        for args in [('0', '0', ' '), ('-1', '1'), ('2', '1'), ('1', '10'), ('1', '-1')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.notes.ray(*args)
        self.assertEqual(len(self.notes.found()), 2)

    def test_check_uses_test_copy_and_local_form_numbers(self):
        data = self.folder / 'Data'
        book = SimpleNamespace(main=SimpleNamespace(masters=['master'], raw=b'test'))
        self.plan['build'] = '9f86d081884c7d65'
        with patch('scene.Book', return_value=book) as open_book:
            with patch('survey.survey', return_value=self.plan) as scan:
                with patch('check.Notes', return_value=self.notes):
                    total, output = check._report(self.folder, data, [LANDS['own-room']], {1: True})
        open_book.assert_called_once_with(LANDS['own-room'].plugin, data=data)
        self.assertEqual(scan.call_args.kwargs['switches'], {0x01000001: True})
        self.assertEqual(total, 2)
        self.assertEqual(output.count('unreviewed'), 2)

    def test_explicit_cell_uses_all_entrances(self):
        args = SimpleNamespace(cell='NewRoom', lands=[], plugin=Path('Example.esp'),
                               start=[[-120, 0, 4], [200, 0, 2]])
        land, = check._places(None, args)
        self.assertEqual(land.place, 'NewRoom')
        self.assertEqual(land.plugin, args.plugin)
        self.assertEqual(land.start, ((-120, 0, 4), (200, 0, 2)))
        self.assertEqual(land.side, LANDS['own-room'].side)

    def test_missing_night_view_never_marks_a_square_complete(self):
        self.plan.update(day=True, top=500, faults=[])
        self.plan['squares']['A1']['eyes'] = [{'at': [0, 0, 0]}]
        camera = Mock()
        camera.game.alive.side_effect = [True, True, False]
        with patch('show.hour'), patch('show.outside'), patch('show.sheet') as sheet:
            with patch('show.standing', return_value=(None, 0)):
                done = show.tour(camera, self.plan, self.folder, ['A1'], float('inf'))
        self.assertEqual(done, [])
        sheet.assert_not_called()

    def test_retired_pictures_and_renumbered_faults_require_new_views(self):
        self.plan['day'] = True
        self.plan['squares']['A1']['eyes'] = [{'at': [0, 0, 0]}]
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        pictures = self.folder / 'pictures'
        pictures.mkdir()
        for file in picture_set(self.plan, 'A1'):
            (pictures / file).write_bytes(b'example')
        show.record(self.folder, self.plan, ['A1'])
        self.assertEqual(go.changed(self.folder), [])
        night = pictures / 'A1 at night.jpg'
        night.unlink()
        self.assertEqual(go.changed(self.folder), ['A1'])
        with self.assertRaisesRegex(ValueError, 'complete set'):
            Notes(self.folder).good('A1')
        night.write_bytes(b'example')
        self.plan['faults'].reverse()
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        self.assertEqual(go.changed(self.folder), ['A1'])


if __name__ == '__main__':
    unittest.main()
