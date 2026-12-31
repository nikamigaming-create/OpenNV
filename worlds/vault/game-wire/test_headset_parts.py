import tempfile
from pathlib import Path
import unittest

import headset_parts as parts


class HeadsetParts(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / 'local build'
        self.output = self.root / parts.FOLDER
        self.overwrite = self.root / 'overwrite'
        for path in parts.plugins(self.source):
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(path.stem)
        (self.source / 'NVSE/Plugins/TTWVR.dll').write_text('unrelated')

    def test_stage_only_existing_companion_names(self):
        digest = parts.verify_profile(self.source, [self.source], self.overwrite)
        self.assertEqual(digest, parts.stage(self.source, self.output))
        self.assertEqual(set(self.output.rglob('*.dll')), set(parts.plugins(self.output)))
        with self.assertRaises(FileExistsError):
            parts.stage(self.source, self.output)
        modules = [{'name': p.name.lower(), 'path': str(p)} for p in parts.plugins(self.output)]
        self.assertEqual(digest, parts.verify_loaded(self.output, modules))
        for wrong in [modules[1:], [*modules, modules[0]],
                      [{**modules[0], 'path': str(parts.plugins(self.source)[0])}, *modules[1:]]]:
            with self.assertRaises(RuntimeError):
                parts.verify_loaded(self.output, wrong)

    def test_incomplete_or_conflicting_profile(self):
        with self.assertRaises(RuntimeError):
            parts.verify_profile(self.source, [], self.overwrite)
        with self.assertRaises(RuntimeError):
            parts.verify_profile(self.source, [self.source], self.source)
        parts.plugins(self.source)[-1].unlink()
        with self.assertRaises(FileNotFoundError):
            parts.stage(self.source, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
