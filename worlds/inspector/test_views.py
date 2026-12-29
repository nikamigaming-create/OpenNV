"""Synthetic checks for the room camera, capture sets and private trial guards."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

import go
import private_views as views
from notes import Notes, picture_set
import show
from trials import license_wire as trial


class SyntheticCamera(show.Camera):
    """Red points east, green points north and blue points up."""

    def __init__(self, focus):
        self.focus = self.lens = focus

    def turn(self, way, down):
        self.rotation = show._turned(np.eye(3), way, down)

    def picture(self, wait=0):
        side = 200
        y, x = np.indices((side, side)) + .5
        local = np.stack((x - side / 2, np.full_like(x, self.lens), side / 2 - y), -1)
        world = local @ self.rotation.T
        return np.rint(127 + 120 * world / np.linalg.norm(world, axis=2, keepdims=True)).astype('uint8')


class Projection(unittest.TestCase):
    def test_north_is_at_the_top_in_plan_and_centre_in_panorama(self):
        camera = SyntheticCamera(92)
        camera.measure()
        self.assertAlmostEqual(camera.focus, 92, delta=1)
        camera.turn(0, 89)
        overhead = camera.picture()
        self.assertGreater(overhead[0, 100, 1], overhead[-1, 100, 1])
        with patch.object(show, 'DOME', (256, 128)):
            dome = camera.dome()
        self.assertGreater(dome[64, 128, 1], 240)
        self.assertGreater(dome[64, 192, 0], 240)
        self.assertGreater(dome[0, 128, 2], 240)
        self.assertLess(np.max(np.abs(dome[:, 0].astype(int) - dome[:, -1])), 5)

    def test_incomplete_lens_and_frozen_calibration_are_rejected(self):
        camera = SyntheticCamera(145)
        with patch.object(show, 'DOME', (256, 128)), self.assertRaisesRegex(ValueError, 'gaps'):
            camera.dome()
        camera.picture = Mock(return_value=np.zeros((64, 64, 3), np.uint8))
        with self.assertRaisesRegex(ValueError, 'blank'):
            camera.measure()


class Capture(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.local = Path(scratch.name).resolve()
        self.root = self.local / 'private-wire-test'
        self.hall = self.local / 'hall'
        self.hall.mkdir()
        self.plugin = self.hall / 'OpenNV.esp'
        self.plugin.write_bytes(b'room for inspection')
        self.digest = sha256(self.plugin.read_bytes()).hexdigest()
        self.folder = self.local / 'slots/room'
        self.folder.mkdir(parents=True)
        self.plan = {
            'title': 'Test room',
            'capture': {'place': 'FCVault', 'cell': 0x800, 'plugin': self.digest,
                        'meshes': {'meshes/fixture.nif': None}},
            'build': self.digest[:16],
            'day': False, 'top': 120,
            'faults': [{'square': 'A1', 'thing': 'Fixture', 'what': 'Check this', 'where': [1, 2, 3]}],
            'squares': {'A1': {'digest': 'grid-1', 'eyes': [{'at': [0, 0, 0]}]}},
        }
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        self.wire = Mock(WIRE=self.root / 'wire', __file__=str(self.local / 'game-wire/wire.py'))
        self.wire.WIRE.mkdir(parents=True)
        self.wire.state.return_value = dict(process='900', cell='form 06000800 kind 57', loading='0',
                                            main_menu='0', any_menu='0')
        self.wire.alive.return_value = True
        self.wire.wait.return_value = True
        self.wire.script.side_effect = lambda line: '6' if line.startswith('GetModIndex') else '1'
        self.game = views.Room(self.wire, Mock(), 900, 6, 0x800)

    def test_no_command_under_another_pid_room_or_menu(self):
        self.assertTrue(self.game.alive())
        for wrong in (dict(process='901'), dict(cell='form 07000800 kind 57'),
                      dict(cell='form 06001000 kind 57'), dict(loading='1'), dict(any_menu='1')):
            with self.subTest(wrong), patch.dict(self.wire.state.return_value, wrong):
                with self.assertRaises(ValueError):
                    self.game.console('tm')
                with self.assertRaises(ValueError):
                    self.game.picture(self.wire.WIRE / 'one.png')
        self.wire.order.assert_not_called()
        self.wire.sight.assert_not_called()

    def test_private_worker_requires_local_slot_and_build(self):
        env = dict(FC_FLAT_GAME=str(self.local / 'cast-runtime/local/flat-capture/game'),
                   FC_FLAT_STUDIO=str(self.local / 'route-2077'), FC_INSPECT_SLOT='room')
        with patch.dict(sys.modules, {'flat_desktop': Mock(), 'wire': self.wire}):
            with patch.dict('os.environ', env), patch.object(views, 'SLOTS', self.folder.parent):
                with patch.object(sys, 'argv', ['runner', '--hall', str(self.hall)]):
                    self.assertEqual(trial.prepare(self.root), {})
                    self.plugin.write_bytes(b'updated')
                    with self.assertRaisesRegex(ValueError, 'hall build changed'):
                        trial.prepare(self.root)
                with patch.object(sys, 'argv', ['runner', '--hall', str(self.local.parent)]):
                    with self.assertRaisesRegex(ValueError, 'project-local'):
                        trial.prepare(self.root)
        with self.assertRaises(ValueError):
            views.slot('../shared')

    def test_geometry_changes_need_a_new_survey_even_with_the_same_plugin(self):
        models = self.hall / 'meshes'
        models.mkdir()
        (models / 'fixture.nif').write_bytes(b'local replacement')
        with self.assertRaisesRegex(ValueError, 'geometry changed'):
            views.request(self.folder, self.plugin, 'A1')

    def test_cannot_choose_missing_duplicate_or_unrelated_squares(self):
        for names in ('A2', 'A1,A1', '../A1', 'A1,'):
            with self.subTest(names), self.assertRaisesRegex(ValueError, 'square'):
                views.request(self.folder, self.plugin, names)

    def run_tour(self, enter=None):
        def photograph(camera, plan, pictures, names, end):
            for name in names:
                sides = {f'from the {side}': np.zeros((64, 64, 3), np.uint8)
                         for side in ('north', 'east', 'south', 'west')}
                sides['from above'] = sides['from below'] = np.zeros((64, 64, 3), np.uint8)
                day = np.full((64, 128, 3), 128, np.uint8)
                show.sheet(pictures, name, sides, day, None)
                Image.new('RGB', (720, 720), 'orange').save(pictures / 'fault-000.jpg')
            return list(names)

        room = Mock()
        room.enter.side_effect = enter
        with patch.multiple(show, WINDOW=64, SMALL=32, DOME=(128, 64)), patch.object(show, 'Camera'):
            with patch.object(show, 'tour', side_effect=photograph), patch('builtins.print') as output:
                views.inspect(self.wire, room, Mock(), 900, self.folder, self.plugin, 'A1')
                output.assert_called_once_with('PRIVATE_ROOM_VIEWS', 'FCVault', 'squares', 'A1', flush=True)
        room.enter.assert_called_once_with('FCVault')

    def test_changed_plan_cannot_take_credit_for_earlier_views(self):
        def changed(place):
            self.plan['title'] = 'Another survey'
            (self.folder / 'plan.json').write_text(json.dumps(self.plan))

        with self.assertRaisesRegex(ValueError, 'survey changed'):
            self.run_tour(changed)
        self.assertEqual([item.name for item in self.folder.iterdir()], ['plan.json'])

    def test_complete_shot_is_unreviewed_then_expires_if_a_view_changes(self):
        self.run_tour()
        notes = Notes(self.folder)
        self.assertTrue(notes.current('A1'))
        self.assertFalse(notes.looked('A1'))
        notes.good('A1')
        self.assertTrue(notes.looked('A1'))
        image = self.folder / 'pictures/A1 from above.jpg'
        Image.new('RGB', (64, 64), 'cyan').save(image)
        self.assertFalse(notes.current('A1'))
        with patch.multiple(show, WINDOW=64, SMALL=32, DOME=(128, 64)):
            show.record(self.folder, self.plan, ['A1'])
        notes.save()
        self.assertFalse(Notes(self.folder).looked('A1'))
        with self.assertRaisesRegex(ValueError, 'fresh plan'):
            views.request(self.folder, self.plugin, 'A1')

    def test_private_review_never_replaces_the_public_page(self):
        self.run_tour()
        with patch.object(views, 'SLOTS', self.folder.parent), patch('builtins.print'):
            go.main('good', '--view-slot', 'room', 'A1')
            go.main('page', '--view-slot', 'room')
            self.assertTrue(Notes(self.folder).looked('A1'))
            self.assertIn('data:image/jpeg', (self.folder / 'inspection.html').read_text(encoding='utf-8'))
            with self.assertRaises(FileExistsError):
                go.main('page', '--view-slot', 'room')
            with self.assertRaises(SystemExit):
                go.main('pictures', '--view-slot', 'room')

    def test_missing_or_wrong_images_cannot_finish_a_room(self):
        pictures = self.folder / 'pictures'
        pictures.mkdir()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            views.complete(self.folder, self.plan, ['A1'])
        for file in picture_set(self.plan, 'A1'):
            Image.new('RGB', (8, 8), 'green').save(pictures / file)
        with self.assertRaisesRegex(ValueError, 'dimensions'):
            views.complete(self.folder, self.plan, ['A1'])
        self.assertFalse((self.folder / 'pictured.json').exists())


if __name__ == '__main__':
    unittest.main()
