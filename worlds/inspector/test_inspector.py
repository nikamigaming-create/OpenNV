"""Offline checks. Run with python -B worlds/inspector/test_inspector.py."""
import json
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

import check
import go
import judge
import scene
import show
from lands import LANDS
from notes import CRITICS, GOOD, Notes, FAULTY, UNSEEN, picture_set


def field(tag, data):
    return struct.pack('<4sH', tag, len(data)) + data


def record(tag, number, data=b'', flags=0):
    return struct.pack('<4sIIIIHH', tag, len(data), flags, number, 0, 0, 0) + data


def group(kind, name, data):
    if isinstance(name, int):
        name = struct.pack('<I', name)
    return struct.pack('<4sI4sIII', b'GRUP', len(data) + 24, name, kind, 0, 0) + data


def plugin(path, masters, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    header = b''.join(field(b'MAST', name.encode() + b'\0') for name in masters)
    path.write_bytes(record(b'TES4', 0, header) + data)
    return path


def model(number, name):
    data = field(b'EDID', name.encode() + b'\0') + field(b'MODL', name.encode() + b'.nif\0')
    return group(0, b'STAT', record(b'STAT', number, data))


def room(number, name, children):
    header = record(b'CELL', number, field(b'EDID', name.encode() + b'\0'))
    return group(0, b'CELL', header + group(6, number, group(9, number, children)))


def placed(number, base, position, extra=b''):
    name = field(b'NAME', struct.pack('<I', base))
    where = field(b'DATA', struct.pack('<6f', position, 0, 0, 0, 0, 0))
    return record(b'REFR', number, name + where + extra)


class LoadOrder(unittest.TestCase):
    """The same low numbers belong to different files. The patch lists them in reverse."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.data = self.root / 'data'
        plugin(self.data / 'Core.esm', [], model(9, 'Core'))
        furniture = placed(0x1000010, 0x1000009, 10) + placed(0x1000011, 9, 11)
        space = model(0x1000009, 'Desk') + room(0x1000001, 'Office', furniture)
        self.office = plugin(self.root / 'first/Office.esp', ['Core.esm'], space)
        spare = model(0x1000009, 'Chair') + room(0x1000001, 'Store', placed(0x1000010, 0x1000009, 20))
        self.store = plugin(self.root / 'second/Store.esp', ['Core.esm'], spare)
        self.patch = self.root / 'last/Join.esp'
        self.masters = ['Core.esm', 'Store.esp', 'Office.esp']

    def joined(self, data):
        plugin(self.patch, self.masters, data)
        return scene.Book(self.office, data=self.data, overlays=[self.store, self.patch])

    @staticmethod
    def references(book, name):
        _, rows = book.rows(name)
        things = [scene._thing(book, *row[:4]) for row in rows if row[0] == 'REFR']
        scene._named(book, things)
        return things

    def test_mixed_masters_keep_the_room_and_replace_only_the_right_reference(self):
        changes = placed(0x2000010, 0x1000009, 30) + placed(0x3000010, 0x2000009, 40)
        book = self.joined(room(0x2000001, 'Office', changes))
        office = self.references(book, 'Office')
        store = self.references(book, 'Store')
        self.assertEqual([(t.name, t.place[0]) for t in office], [('Chair', 30), ('Core', 11), ('Desk', 40)])
        self.assertEqual([(t.name, t.place[0]) for t in store], [('Chair', 20)])
        self.assertIn('Office.esp:000010 via Join.esp', office[0].said)
        self.assertIn('Join.esp:000010', office[-1].said)
        self.assertFalse(book.twice())
        self.assertFalse(book.warnings)

    def test_cross_plugin_arrivals_and_parent_links(self):
        target = field(b'XTEL', struct.pack('<I6f', 0x1000010, 1, 2, 3, 0, 0, 0))
        parent = field(b'XESP', struct.pack('<IB3x', 0x2000010, 0))
        patch = room(0x2000001, 'Office', placed(0x3000012, 9, 30, target + parent))
        book = self.joined(patch)
        _, refs = book.rows('Office')
        things = self.references(book, 'Office')
        scene._switch(things, refs, {0x1000010: False})
        self.assertTrue(things[-1].off)
        self.assertEqual(list(book.ways_in({0x2000010})), [('Join.esp:000012', [1, 2, 3, 0, 0, 0])])
        self.assertEqual(list(book.ways_in({0x1000010})), [])
        self.assertFalse(book.warnings)

    def test_master_paths_and_winning_model(self):
        plugin(self.patch, self.masters, model(0x2000009, 'Table'))
        book = scene.Book(self.patch, data=self.data, masters=[self.office, self.store])
        self.assertEqual(self.references(book, 'Office')[0].model, 'table.nif')
        self.assertEqual(self.references(book, 'Store')[0].model, 'chair.nif')
        for path in (self.office, self.store, self.patch):
            (path.parent / 'example.bin').write_bytes(path.name.encode())
        self.assertEqual(book.files.read('example.bin'), b'Join.esp')

    def test_deleted_objects_disappear_without_resurrecting_the_original(self):
        gone = record(b'REFR', 0x2000010, flags=0x20)
        book = self.joined(room(0x2000001, 'Office', gone))
        self.assertEqual([t.place[0] for t in self.references(book, 'Office')], [11])
        self.assertFalse(book.warnings)

    def test_bad_links_and_overrides_identify_both_plugins(self):
        target = field(b'XTEL', struct.pack('<I6f', 0x1000020, 1, 2, 3, 0, 0, 0))
        invalid = placed(0x2000021, 0x1000022, 30, target)
        book = self.joined(room(0x2000001, 'Office', invalid) + model(0x77, 'Missing'))
        self.references(book, 'Office')
        warnings = '\n'.join(book.warnings)
        self.assertIn('Join.esp: unresolved REFR override of Office.esp:000021', warnings)
        self.assertIn('Join.esp: unresolved STAT override of Core.esm:000077', warnings)
        self.assertIn('via Join.esp: unresolved XTEL link to Store.esp:000020', warnings)
        self.assertIn('via Join.esp: unresolved base Store.esp:000022', warnings)

    def test_orphan_group_and_wrong_record_type(self):
        orphan = group(0, b'CELL', group(6, 0x2000033, placed(0x3000012, 9, 0)))
        book = self.joined(orphan + model(0x1000010, 'Bad'))
        warnings = '\n'.join(book.warnings)
        self.assertIn('Join.esp:000012: unresolved parent cell Office.esp:000033', warnings)
        self.assertIn('Join.esp: STAT replaces REFR at Store.esp:000010', warnings)

    def test_invalid_load_order_and_missing_master(self):
        plugin(self.patch, self.masters, b'')
        with self.assertRaisesRegex(ValueError, 'masters before'):
            scene.Book(self.office, data=self.data, overlays=[self.patch, self.store])
        with self.assertRaisesRegex(FileNotFoundError, 'Store.esp for Join.esp'):
            scene.Book(self.office, data=self.data, overlays=[self.patch])
        with self.assertRaisesRegex(ValueError, 'same plugin'):
            scene.Book(self.office, data=self.data, overlays=[self.office])
        with self.assertRaisesRegex(ValueError, 'Join.esp: 04000001'):
            self.joined(model(0x4000001, 'Bad'))

    def test_implicit_mod_masters_beside_a_patch_and_external_link(self):
        folder = self.patch.parent
        main = model(0x1000009, 'Desk') + room(0x1000001, 'Office', placed(0x1000010, 0x1000009, 10))
        plugin(folder / 'Office.esp', ['Core.esm'], main)
        target = field(b'XTEL', struct.pack('<I6f', 0x777, 1, 2, 3, 0, 0, 0))
        patch = room(0x1000001, 'Office', placed(0x2000010, 9, 20, target))
        plugin(self.patch, ['Core.esm', 'Office.esp'], patch)
        book = scene.Book(self.patch, data=self.data)
        self.assertEqual([t.name for t in self.references(book, 'Office')], ['Desk', 'Core'])
        self.assertIn('Join.esp:000010: unresolved XTEL link to Core.esm:000777', book.warnings)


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

    def test_nine_independent_reviews_bind_to_the_exact_views(self):
        self.plan.update(day=False, faults=[], build='one')
        self.plan['squares']['A1']['eyes'] = []
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        pictures = self.folder / 'pictures'
        pictures.mkdir()
        views = picture_set(self.plan, 'A1')
        self.assertEqual(len(views), 11)
        for name in views:
            (pictures / name).write_bytes(name.encode())
        show.record(self.folder, self.plan, ['A1'])
        notes = Notes(self.folder)
        notes.good('A1')
        self.assertEqual(notes.verdicts()['A1'], UNSEEN)
        notes.review('A1', CRITICS[0], 'one', 'View checked')
        with self.assertRaises(ValueError):
            notes.review('A1', CRITICS[1], ' ONE ', 'Same reviewer')
        for subject in CRITICS[1:]:
            self.assertEqual(notes.verdicts()['A1'], UNSEEN)
            notes.review('A1', subject, subject, 'View checked')
        notes.save()
        notes = Notes(self.folder)
        self.assertEqual(notes.verdicts()['A1'], GOOD)
        notes.fault('A1', 6, 'Gap under the bridge')
        self.assertEqual(notes.verdicts()['A1'], FAULTY)
        (pictures / 'A1 from the northeast.jpg').write_bytes(b'retaken')
        self.assertEqual(notes.verdicts()['A1'], UNSEEN)
        show.record(self.folder, self.plan, ['A1'])
        self.assertEqual(Notes(self.folder).outstanding('A1'), list(CRITICS))
        self.plan['build'] = 'two'
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        self.assertFalse(Notes(self.folder).current('A1'))

    def test_plugin_warnings_survive_a_clean_ray_list(self):
        self.notes.plan['warnings'] = ['Example.esp: unresolved <link>']
        self.notes.plan['faults'] = []
        self.assertIn('Example.esp: unresolved', self.notes.list())
        with patch('notes.PAGES', self.folder):
            page = self.notes.page().read_text(encoding='utf-8')
        self.assertIn('Example.esp: unresolved &lt;link&gt;', page)

    def test_check_uses_test_copy_and_local_form_numbers(self):
        data = self.folder / 'Data'
        path = self.folder / 'Sample.esp'
        path.write_bytes(b'test')
        land = replace(LANDS['own-room'], plugin=path)
        source = SimpleNamespace(name=path.name, path=path, masters=['master'], raw=b'test')
        book = SimpleNamespace(main=source, active=[source], slots={'sample.esp': 1}, warnings={})
        self.plan.update(sources={}, arrivals=[])
        self.plan['build'] = '9f86d081884c7d65'
        with patch('scene.Book', return_value=book) as open_book:
            with patch('survey.survey', return_value=self.plan) as scan:
                with patch('check.Notes', return_value=self.notes):
                    total, output = check._report(self.folder, data, [land], {1: True})
        open_book.assert_called_once_with(path, data=data, masters=(), overlays=())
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
            size = (show.WINDOW, show.WINDOW)
            if file == 'A1.jpg':
                size = (4 * show.SMALL, 3 * show.SMALL)
            elif file.startswith('fault-'):
                size = (720, 720)
            elif file.endswith((' by day.jpg', ' at night.jpg')):
                size = show.DOME
            Image.new('RGB', size, 'white').save(pictures / file)
        show.record(self.folder, self.plan, ['A1'])
        self.assertEqual(go.changed(self.folder), [])
        night = pictures / 'A1 at night.jpg'
        captured = night.read_bytes()
        night.unlink()
        self.assertEqual(go.changed(self.folder), ['A1'])
        with self.assertRaisesRegex(ValueError, 'complete set'):
            Notes(self.folder).good('A1')
        night.write_bytes(captured)
        self.assertEqual(go.changed(self.folder), [])
        self.plan['faults'].reverse()
        (self.folder / 'plan.json').write_text(json.dumps(self.plan))
        self.assertEqual(go.changed(self.folder), ['A1'])


if __name__ == '__main__':
    unittest.main()
