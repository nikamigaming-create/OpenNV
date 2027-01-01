import json
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import flat_options
import measure
import playtest


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.config = self.folder / 'Flat.ini'
        self.original = (playtest.HERE / 'Flat.ini').read_text(encoding='utf-8')
        self.config.write_text(self.original, encoding='utf-8')
        self.options = flat_options.Options.load(self.config)

    def test_native_target_and_scoped_options(self):
        self.assertEqual(self.options.resolution, '2160p')
        self.assertEqual(self.options.fps, 60)
        self.assertEqual(self.options.renderer()['DXVK_CONFIG'], 'd3d9.maxFrameRate = 60')
        for invalid in ('FPS=120', 'FPS=0', 'Look=unspecified', 'HUD=unrecognized',
                        'VSync=unknown', 'Resolution=invalid', 'extra=1', 'Light=151', 'Light=-1'):
            key = invalid.split('=')[0]
            lines = [line for line in self.original.splitlines() if not line.startswith(key+'=')]
            self.config.write_text('\n'.join([*lines, invalid]), encoding='utf-8')
            with self.assertRaises(ValueError):
                flat_options.Options.load(self.config)

    def test_only_the_quality_look_sows_more_grass(self):
        self.assertEqual(dict(flat_options.wishes('quality'))['iMinGrassSize'], 50)
        self.assertEqual(dict(flat_options.wishes('performance'))['iMinGrassSize'], 80)
        self.assertNotIn('iMinGrassSize', dict(flat_options.wishes('profile')))

    def test_optional_light_leaves_defaults_alone(self):
        old = self.original.replace('Light=0', '')
        self.config.write_text(old, encoding='utf-8')
        self.assertEqual(flat_options.Options.load(self.config), self.options)
        self.config.write_text(old + '\nLight=75\n', encoding='utf-8')
        lit = flat_options.Options.load(self.config)
        self.assertEqual(lit, self.options.with_light(75))
        self.assertIn('d3d9.openNvRayStrength = 75', lit.renderer()['DXVK_CONFIG'])
        self.assertIn('d3d9.openNvRayView = 5', lit.renderer()['DXVK_CONFIG'])
        self.assertIn('d3d9.openNvRayQueries = True', lit.renderer()['DXVK_CONFIG'])
        self.assertNotIn('RayTiming', lit.renderer()['DXVK_CONFIG'])
        # Traced light brings its own shadows, so only those of the game go.
        changed = dict(set(lit.display()) - set(self.options.display()))
        self.assertEqual(changed, {'bDrawShadows': 0, 'iActorShadowCountInt': 0, 'iActorShadowCountExt': 0})
        self.config.write_text(old.replace('Look=quality', 'Look=profile') + '\nLight=75\n')
        with self.assertRaises(ValueError):
            flat_options.Options.load(self.config)

    def test_separate_lighting_install_preserves_saves_and_files(self):
        source = self.folder / 'source'
        source.mkdir()
        (self.folder / playtest.MANIFEST).touch()
        (self.folder / 'launcher').mkdir()
        saves = self.folder / 'profile/saves'
        saves.mkdir(parents=True)
        (saves / 'example').write_bytes(b'test')
        for name in playtest.graphics.RAY_FILES:
            (source / name).write_bytes(name.encode())
        def sign():
            (source / 'ray.json').write_text(json.dumps({
                name: playtest.graphics.digest(source / name) for name in playtest.graphics.RAY_FILES}))
        sign()
        playtest.install_lighting(self.folder, source)
        playtest.install_lighting(self.folder, source)
        self.assertTrue((self.folder / playtest.RAY_ENTRY).is_file())
        self.assertEqual((saves / 'example').read_bytes(), b'test')
        self.assertEqual(self.config.read_text(), self.original)
        (source / 'OpenNVRay.exe').write_bytes(b'different')
        with self.assertRaises(RuntimeError):
            playtest.install_lighting(self.folder, source)
        self.assertEqual((self.folder / 'lighting/OpenNVRay.exe').read_bytes(), b'OpenNVRay.exe')
        sign()
        playtest.install_lighting(self.folder, source)
        self.assertEqual((self.folder / 'lighting/OpenNVRay.exe').read_bytes(), b'different')
        self.assertEqual((saves / 'example').read_bytes(), b'test')

    def test_a_failed_swap_brings_the_old_folder_back(self):
        target, file = self.folder / 'lighting', self.folder / 'new.txt'
        file.write_text('new')
        target.mkdir()
        (target / 'old.txt').write_text('old')
        rename = Path.rename
        with mock.patch.object(Path, 'rename', lambda path, to: rename(path, to) if path.name != 'new' else self.refuse()):
            with self.assertRaises(PermissionError):
                playtest.replace_folder(target, {'new.txt': file})
        self.assertEqual([path.name for path in target.iterdir()], ['old.txt'])
        playtest.replace_folder(target, {'new.txt': file})
        self.assertEqual([path.name for path in target.iterdir()], ['new.txt'])

    def refuse(self):
        raise PermissionError('in use')

    def test_changed_settings_outlive_an_update(self):
        mod, player = self.folder / 'mod', self.folder / 'player'
        ours, theirs = mod / playtest.SETTINGS, player / 'mods' / playtest.SMOOTH / playtest.SETTINGS
        for path in (ours, theirs):
            path.parent.mkdir(parents=True)
            path.write_text('bFastPages=1')
        (player / playtest.MANIFEST).write_text('{}')
        playtest.note_settings(player, mod)
        ours.write_text('bFastPages=0')
        self.assertEqual(playtest.mod_files(player, mod)[playtest.SETTINGS], ours)
        theirs.write_text('bShortNaps=0')
        self.assertEqual(playtest.mod_files(player, mod)[playtest.SETTINGS], theirs)

    def test_a_broken_install_can_be_repeated(self):
        player, tries = self.folder / 'player', []

        def fill(folder):
            folder.mkdir()
            tries.append(folder)
            if len(tries) == 1:
                raise OSError('the power went out')

        with mock.patch.object(playtest, 'fill', fill):
            with self.assertRaises(OSError):
                playtest.install(player)
            self.assertFalse(player.exists())
            playtest.install(player)
        self.assertTrue(player.is_dir() and not tries[1].exists())

    def test_only_own_leftovers_are_removed(self):
        game, lighting = self.folder / 'game', self.folder / 'lighting'
        game.mkdir(exist_ok=True)
        lighting.mkdir()
        (lighting / 'd3d9.dll').write_bytes(b'ours')
        (game / 'd3d9.dll').hardlink_to(lighting / 'd3d9.dll')
        playtest.tidy(self.folder)
        self.assertFalse((game / 'd3d9.dll').exists())
        self.assertEqual((lighting / 'd3d9.dll').read_bytes(), b'ours')
        (game / 'd3d9.dll').write_bytes(b'ours')                # the same bytes, but somebody else's file
        playtest.tidy(self.folder)
        self.assertTrue((game / 'd3d9.dll').exists())

    def test_ini_preserves_custom_values_and_save_isolation(self):
        for name in ('profile', 'initial'):
            directory = self.folder / name
            directory.mkdir()
            (directory / 'settings.ini').write_text('[General]\nLocalSettings=true\nLocalSaves=true\n')
            (directory / 'main.ini').write_text('[General]\nSLocalSavePath=Saves\\\n[Display]\n'
                'iSize W=1920\niSize H=1080\nbFull Screen=0\niPresentInterval=1\niShadowMapResolution=256\n'
                'bBackground Keyboard=1\n[Controls]\nsensitivity=17\n')
        target = self.folder / 'profile/main.ini'
        playtest.configure(self.folder, self.options, ['main.ini'])
        self.assertIn('iSize W=3840', target.read_text())
        self.assertIn('iShadowMapResolution=2048', target.read_text())
        self.assertIn('SLocalSavePath=__MO_Saves\\', target.read_text())
        self.assertIn('bBackground Keyboard=0', target.read_text())
        target.write_text(target.read_text().replace('sensitivity=17', 'sensitivity=2'))
        self.config.write_text(self.original.replace('Look=quality', 'Look=profile'))
        playtest.configure(self.folder, flat_options.Options.load(self.config), ['main.ini'])
        self.assertIn('iShadowMapResolution=256', target.read_text())
        self.assertIn('sensitivity=2', target.read_text())
        (self.folder / 'profile/settings.ini').write_text('LocalSaves=false\n')
        with self.assertRaises(RuntimeError):
            playtest.configure(self.folder, self.options, ['main.ini'])

    def test_no_unknown_plugin_order(self):
        masters = ('FalloutNV.esm', 'TTW.esm')
        for name in playtest.ORDERS:
            (self.folder / name).write_text('# managed\n' + '\n'.join(masters) + '\nexample.esp\n')
        self.assertEqual(playtest.check_orders(self.folder, masters), [*masters, 'example.esp'])
        (self.folder / 'loadorder.txt').write_text('FalloutNV.esm\n')
        with self.assertRaises(RuntimeError):
            playtest.check_orders(self.folder, masters)

    def test_opening_and_ray_tests_cannot_mix_with_recording_or_stereo(self):
        check = ['--look', 'quality', '--profile', 'OpenNV', '--headset-parts', str(self.folder),
                 '--uhd', '--totals', '--opening']
        self.assertTrue(measure.arguments(['flat', *check]).opening)
        import contextlib
        import io
        for flags in (['stereo', *check], ['flat', *check, '--ray-queries', '70'],
                      ['flat', '--uhd', '--record-to', str(self.folder)],
                      ['flat', '--totals', '--ray-queries', '151'], ['flat', '--opening']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                measure.arguments(flags)


if __name__ == '__main__':
    unittest.main()
