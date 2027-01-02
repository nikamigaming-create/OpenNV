"""Exercise only synthetic files. Never consult the real runtime or start a worker."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import private_renderer as r


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fake_ini():
    return b'\r\n'.join(key + b'=synthetic' for key in (
        b'Ray Tracing', b'Frame Gen', b'Upscaler', b'Upscaler Level',
        b'Resolution', b'Fov Render', b'Camera Tracking', b'Voice'))


class Renderer(unittest.TestCase):
    def setUp(self):
        slot = Path(__file__).resolve().parents[2] / 'tmp/road-voice'
        slot.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=slot)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.worker = self.folder / 'private-wire-test'
        for leaf in ('wire/in', 'wire/out'):
            (self.worker / leaf).mkdir(parents=True)
        sim = self.folder / 'sim'
        (sim / 'build').mkdir(parents=True)
        manifest = b'{"runtime":{"name":"bvr-xrsim","library_path":"build\\\\bvr_xrsim32.dll"}}'
        (sim / 'runtime.json').write_bytes(manifest)
        (sim / 'build/bvr_xrsim32.dll').write_bytes(b'fake sensor')
        self.release = self.folder / 'release'
        self.entries = {r.INI: fake_ini(), 'menus/fake.xml': b'fixture'}
        self.entries.update({name: b'synthetic component' for name in r.CHECKS})
        inputs = patch.multiple(r, LOCAL=self.folder, RELEASE=self.release, SIM=sim, RUNTIME=sha(manifest),
                                SIMULATOR=sha(b'fake sensor'),
                                CHECKS={k: sha(b'synthetic component') for k in r.CHECKS})
        inputs.start()
        self.addCleanup(inputs.stop)

    def fixture(self):
        for name, data in self.entries.items():
            path = self.release / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        known = patch.object(r, 'TREE', r.tree(self.release)[0])
        known.start()
        self.addCleanup(known.stop)

    def contents(self):
        return {p.relative_to(self.release).as_posix(): p.read_bytes() for p in self.release.rglob('*') if p.is_file()}

    def test_one_private_copy_and_only_child_settings(self):
        self.fixture()
        r.verified()
        self.assertFalse((self.worker / 'renderer').exists())
        mods, xr = r.prepare(self.worker)
        mount = mods['TTWVR 1.3.1']
        self.assertEqual(mount, self.worker / 'renderer')
        self.assertEqual((mount / 'menus/fake.xml').read_bytes(), b'fixture')
        config = (mount / r.INI).read_bytes()
        for key in (b'Ray Tracing=On', b'Frame Gen=Off', b'Voice=Off', b'Camera Tracking=Off'):
            self.assertIn(key, config.splitlines())
        self.assertEqual(self.contents(), self.entries)
        inherited = {'PATH': 'dummy', 'FC_XRSIM_DELIVERY': '1', 'bvr_xrsim_dir': 'other'}
        child = r.child_environment(inherited, xr)
        self.assertEqual(inherited['FC_XRSIM_DELIVERY'], '1')
        self.assertNotIn('FC_XRSIM_DELIVERY', child)
        self.assertNotIn('bvr_xrsim_dir', child)
        self.assertEqual(child['PATH'], 'dummy')
        self.assertEqual(child['SEATED_TEST_DIR'], str(self.worker / 'wire/xr'))
        overlay = self.worker / 'organizer/native/FalloutNV'
        overlay.mkdir(parents=True)
        r.seed_native(overlay)
        self.assertEqual(sorted(p.stat().st_size for p in overlay.iterdir()), [0] * 4)
        with self.assertRaises(ValueError):
            r.seed_native(overlay)
        with self.assertRaises(ValueError):
            r.prepare(self.worker)

    def test_comparison_settings_and_duplicate_rejection(self):
        self.assertIn(b'Ray Tracing=Off', r.settings(fake_ini(), False))
        with self.assertRaises(ValueError):
            r.settings(fake_ini() + b'\nvoice=On', True)
        with self.assertRaises(ValueError):
            r.settings(b'', True)

    def refused(self):
        with self.assertRaisesRegex(ValueError, 'have changed'):
            r.prepare(self.worker)
        self.assertFalse((self.worker / 'renderer').exists())
        self.assertFalse((self.worker / 'wire/xr').exists())

    def test_changed_file(self):
        self.fixture()
        (self.release / 'menus/fake.xml').write_bytes(b'another')
        self.refused()

    def test_missing_file(self):
        self.fixture()
        (self.release / 'menus/fake.xml').unlink()
        self.refused()

    def test_added_file(self):
        self.fixture()
        (self.release / 'menus/more.xml').write_bytes(b'unknown')
        self.refused()

    def test_own_settings_are_not_a_change(self):
        self.fixture()
        (self.release / r.INI).write_bytes(r.settings(fake_ini(), True))
        self.assertIn(b'Ray Tracing=Off', r.verified(False)[1].splitlines())

    def test_component_substitution(self):
        self.entries[next(iter(r.CHECKS))] = b'unexpected'
        self.fixture()
        with self.assertRaisesRegex(ValueError, 'component'):
            r.prepare(self.worker)

    def test_scope_and_overwrite_refusal(self):
        self.fixture()
        with self.assertRaisesRegex(ValueError, 'private wire'):
            r.prepare(self.folder / 'unrelated')
        existing = self.worker / 'renderer'
        existing.mkdir()
        marker = existing / 'keep'
        marker.write_bytes(b'untouched')
        with self.assertRaises(FileExistsError):
            r.prepare(self.worker)
        self.assertEqual(marker.read_bytes(), b'untouched')


if __name__ == '__main__':
    unittest.main()
