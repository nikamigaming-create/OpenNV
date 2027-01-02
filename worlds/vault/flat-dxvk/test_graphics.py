import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import OpenNVGraphics as graphics
import build
import compare
import measure


class Graphics(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.game, self.mod = self.root / 'game', self.root / 'mod'
        self.game.mkdir()
        (self.game / 'FalloutNV.exe').touch()
        self.target = self.game / 'd3d9.dll'
        self.binary = self.mod / graphics.FLAT
        self.land = self.mod / graphics.LAND
        self.vr = self.mod / graphics.VR
        for file in (self.binary, self.land):
            file.parent.mkdir(parents=True)
            file.write_bytes(file.name.encode())
        self.binary.with_name('build.json').write_text(json.dumps(
            {graphics.FLAT: graphics.digest(self.binary), graphics.LAND: graphics.digest(self.land)}))
        self.launch = graphics.Launch()

    def resolve(self, path):
        return str(self.mod / path) if (self.mod / path).is_file() else ''

    def test_atomic_lighting_pair_only_on_explicit_flat_request(self):
        lighting = self.mod / 'optional'
        lighting.mkdir()
        for name in graphics.RAY_FILES:
            (lighting / name).write_bytes(('lit ' + name).encode())
        (lighting / 'ray.json').write_text(json.dumps({
            key: graphics.digest(lighting / key) for key in graphics.RAY_FILES}))
        self.assertEqual(self.launch.begin(self.game, self.resolve, lighting), 'flat')
        for name in graphics.RAY_FILES:
            self.assertTrue((self.game / name).samefile(lighting / name))
        self.launch.finish()
        peer = self.game / 'OpenNVRay.exe'
        self.assertFalse(peer.exists())
        self.assertFalse(self.target.exists())
        peer.write_bytes(b'unrelated')
        with self.assertRaises(FileExistsError):
            self.launch.begin(self.game, self.resolve, lighting)
        self.assertFalse(self.target.exists())
        self.assertEqual(peer.read_bytes(), b'unrelated')
        peer.unlink()
        self.vr.touch()
        with self.assertRaises(RuntimeError):
            self.launch.begin(self.game, self.resolve, lighting)
        self.vr.unlink()
        (lighting / peer.name).write_bytes(b'incompatible')
        with self.assertRaises(RuntimeError):
            self.launch.begin(self.game, self.resolve, lighting)
        self.assertFalse(self.target.exists())

    def test_toggle_between_launches(self):
        for stereo in (False, True, False):
            if stereo:
                self.vr.touch()
            else:
                self.vr.unlink(missing_ok=True)
            self.assertEqual(self.launch.begin(self.game, self.resolve), 'TTWVR' if stereo else 'flat')
            self.assertEqual(self.target.is_file(), not stereo)
            if not stereo:
                self.assertTrue(self.binary.samefile(self.target))
            with self.assertRaises(RuntimeError):
                self.launch.begin(self.game, self.resolve)
            self.launch.finish()
            self.launch.finish()
            self.assertFalse(self.target.exists())
            self.assertTrue(self.binary.exists())

    def test_do_not_claim_existing_or_replaced_file(self):
        self.target.write_bytes(b'player file')
        with self.assertRaises(RuntimeError):
            self.launch.begin(self.game, self.resolve)
        self.launch.finish()
        self.assertEqual(self.target.read_bytes(), b'player file')
        self.target.unlink()
        self.launch.begin(self.game, self.resolve)
        self.target.unlink()
        self.target.write_bytes(b'changed while running')
        with self.assertRaises(RuntimeError):
            self.launch.finish()
        self.assertEqual(self.target.read_bytes(), b'changed while running')

    def test_unrelated_profile_and_mismatched_pair(self):
        self.assertEqual(self.launch.begin(self.game, lambda name: None), 'inactive')
        self.land.write_bytes(b'new version')
        with self.assertRaises(RuntimeError):
            self.launch.begin(self.game, self.resolve)
        self.assertFalse(self.target.exists())

    def test_organizer_callbacks(self):
        callbacks = {}
        organizer = SimpleNamespace(
            onAboutToRun=lambda handler: callbacks.setdefault('start', handler) is handler,
            onFinishedRun=lambda handler: callbacks.setdefault('end', handler) is handler,
            managedGame=lambda: SimpleNamespace(gameDirectory=lambda: SimpleNamespace(absolutePath=lambda: str(self.game))),
            resolvePath=self.resolve)
        with patch.dict('sys.modules', mobase=SimpleNamespace(IPlugin=object)):
            plugin = graphics.createPlugin()
        self.assertTrue(plugin.init(organizer))
        self.assertTrue(callbacks['start'](str(self.game / 'other.exe')))
        self.assertFalse(self.target.exists())
        for name in ('nvse_loader.exe', 'FalloutNV.exe'):
            app = str(self.game / name)
            self.assertTrue(callbacks['start'](app))
            callbacks['end']('unrelated.exe', 0)
            self.assertTrue(self.target.samefile(self.binary))
            callbacks['end'](app, 1)
            self.assertFalse(self.target.exists())
        self.assertTrue(callbacks['start']('FalloutNV.exe', object(), '-test'))
        self.assertTrue(self.target.samefile(self.binary))
        callbacks['end']('FalloutNV.exe', 0)
        self.assertFalse(self.target.exists())
        self.assertTrue(callbacks['start'](str(self.root / 'FalloutNV.exe'), object(), ''))
        self.assertFalse(self.target.exists())
        self.vr.touch()
        self.assertTrue(callbacks['start'](app))
        self.assertFalse(self.target.exists())
        callbacks['end'](app, 0)
        self.vr.unlink()
        self.assertTrue(callbacks['start'](app))
        self.assertTrue(self.target.samefile(self.binary))
        callbacks['end'](app, 0)
        self.assertFalse(self.target.exists())

    def test_full_profile_keeps_the_same_selector(self):
        for mode in ('flat', 'stereo'):
            args = measure.arguments([mode, '--profile', 'OpenNV', '--mod', str(self.mod), '--trace', '--storage'])
            _, env, _ = measure.trial(args)
            self.assertEqual(env['FC_HOST_STORAGE'], '1')
            self.assertEqual(env['FC_PLAYER_LOADOUT'], 'OpenNV')
            self.assertEqual(env['FC_GRAPHICS_MOD'], str(self.mod))
            self.assertEqual(env['FC_TRAVERSAL_XR'], str(int(mode == 'stereo')))

    def test_walk_only_in_disposable_switch(self):
        for flags in ([], ['--walk']):
            args = measure.arguments(['switch', '--mod', str(self.mod), *flags])
            _, env, _ = measure.trial(args)
            self.assertEqual(env.get('FC_SWITCH_WALK'), '1' if flags else None)
            self.assertNotIn('FC_FILM', env)
        with patch('sys.stderr'), self.assertRaises(SystemExit):
            measure.arguments(['flat', '--walk'])

    def test_same_counters_without_any_engine_or_graphics_spans(self):
        for mode in ('flat', 'stereo', 'windows', 'reference'):
            argv = [mode, '--mod', str(self.mod), '--totals', '--storage', '--stock-game']
            if mode == 'reference':
                argv += ['--reference', str(self.binary)]
            _, env, _ = measure.trial(measure.arguments(argv))
            self.assertNotIn('FC_GRAPHICS_MOD', env)
            self.assertEqual(env['FC_ROUTE_TOTALS'], '1')
            self.assertEqual(env['FC_ROUTE_CLOCK'], '1')
            self.assertEqual(env['FC_SMOOTH'], '0')
            self.assertEqual(env['FC_FLIGHT_TRACE'], '0')
            self.assertEqual(env.get('FC_GRAPHICS_DIRECT') == '1', mode in ('flat', 'reference'))
            self.assertEqual('FC_GRAPHICS' in env, mode in ('flat', 'reference'))

    def test_no_dxvk_is_a_real_system_control(self):
        args = ['--system-pair', '--rate', '60', '--mod', str(self.mod), '--totals']
        with patch.dict(os.environ, FC_DIRECT3D='foreign', FC_UNPACED='1', DXVK_CONFIG='foreign'):
            _, native, _ = measure.trial(measure.arguments([*args, 'windows', '--stock-game']))
            _, modified, _ = measure.trial(measure.arguments([*args, 'flat']))
        self.assertFalse({'FC_DIRECT3D', 'FC_GRAPHICS_MOD', 'FC_GRAPHICS', 'DXVK_CONFIG', 'FC_UNPACED'} & native.keys())
        self.assertEqual(native['FC_SMOOTH'], '0')
        self.assertEqual(modified['FC_GRAPHICS_MOD'], str(self.mod))
        self.assertEqual(modified['DXVK_CONFIG'], 'd3d9.maxFrameRate = 60')
        self.assertEqual(native['FC_SYSTEM_PAIR'], modified['FC_SYSTEM_PAIR'])

    def test_racing_existing_target(self):
        def raced(binary, path):
            path.write_bytes(b'new file')
            raise FileExistsError(path)

        with patch.object(os, 'link', raced), self.assertRaises(FileExistsError):
            self.launch.begin(self.game, self.resolve)
        self.launch.finish()
        self.assertEqual(self.target.read_bytes(), b'new file')

    def test_private_launch_does_not_inherit_diagnostics(self):
        for mode in ('flat', 'stereo', 'switch', 'windows'):
            args = measure.arguments([mode, '--mod', str(self.mod)])
            with patch.dict(os.environ, FC_FILM='on', FC_DIRECT3D='foreign', DXVK_CONFIG='other'):
                command, env, minutes = measure.trial(args)
            self.assertNotIn('FC_FILM', env)
            self.assertNotIn('FC_DIRECT3D', env)
            self.assertEqual('DXVK_CONFIG' in env, mode == 'flat')
            self.assertEqual('FC_GRAPHICS_MOD' in env, mode in ('flat', 'stereo'))
            self.assertEqual(command[3].name, 'round_trip.py' if mode == 'switch' else 'private_run.py')
            self.assertGreater(minutes, 0)


class Comparison(unittest.TestCase):
    def test_missing_or_mixed_evidence_never_counts(self):
        row = dict(path='straight', frames=1100, elapsed_s=13.52, p50=12, p95=31, p99=99, worst=101,
                   over25=2, over50=1, over100=1, excess50_ms=51, metres=1543., kmh=411.5, achieved_kmh=410.9,
                   cells_seen=28, clock='wall', driven_s=13.51, game_s=14.73)
        trace = dict(counts={}, read_ops=1, read_bytes=12345, cpu_ms=964,
                     host=dict(read_bytes=1024, free_min_mib=2200, group_busy_pct=65.9))
        log = ('Fly profile same\nFly inputs common\nFly graphics sha256 check\nFly graphics test direct []\nFly result ' + json.dumps(row)
               + '\nFly trace ' + json.dumps(trace) + '\nFly complete')
        control = compare.parse('DXVK', log, 1)
        enabled = '\nFly shared plugin\nFly settings settings'
        ours = compare.parse('OpenNV', log.replace('check', 'custom') + enabled, 1)
        original = log.replace('Fly graphics sha256 check', 'Fly system 9Ex ' + 'a' * 64 + ' projector ' + 'b' * 64)
        original = original.replace('Fly graphics test direct', 'Fly graphics Windows wrapped')
        native = compare.parse('Windows 9Ex', original, 1, backend='system')
        direct = compare.parse('OpenNV', log.replace('check', 'custom') + enabled, 1, backend='system')
        with patch('builtins.print'):
            compare.side_by_side([native, direct, direct, native])
        with self.assertRaises(ValueError):
            compare.parse('Windows 9Ex', log, 1, backend='system')
        with patch('builtins.print') as report:
            compare.side_by_side([control, ours, ours, control])
            self.assertEqual(json.loads(report.call_args.args[1])['total_over50'], 2)
        with self.assertRaises(ValueError):
            compare.parse('OpenNV', log, 1)
        with self.assertRaises(ValueError):
            compare.parse('DXVK', log, 2)
        with self.assertRaises(ValueError):
            compare.parse('DXVK', log.replace('410.9', '490.7'), 1)
        with self.assertRaises(ValueError):
            compare.side_by_side([ours, compare.parse('DXVK', log.replace('wall', 'game'), 1)])
        with self.assertRaises(ValueError):
            compare.side_by_side([control, ours, control])
        with self.assertRaises(ValueError):
            compare.side_by_side([ours, compare.parse('DXVK', log.replace('same', 'other'), 1)])
        with self.assertRaises(ValueError):
            compare.side_by_side([ours, compare.parse('DXVK', log.replace('common', 'changed'), 1)])
        with self.assertRaises(ValueError):
            compare.side_by_side([control, compare.parse('OpenNV', log + enabled, 1)])
        with self.assertRaises(ValueError):
            compare.side_by_side([control, ours, ours, compare.parse('DXVK', log.replace('check', 'other'), 1)])
        windows = log.replace('sha256 check\nFly graphics test direct', 'Windows wrapped')
        compare.parse('Windows 9Ex', windows, 1, backend='windows')
        with self.assertRaises(ValueError):
            compare.parse('DXVK', windows, 1)
        stereo = windows.replace('Windows wrapped', 'TTWVR stereo').replace(
            json.dumps(row), json.dumps(dict(row, layered=85, sim_refresh=90, ray_tracing=False)))
        with self.assertRaises(ValueError):
            compare.parse('TTWVR', stereo, 1, backend='stereo')
        stereo += '\nFly view apart 20'
        control = compare.parse('TTWVR', stereo, 1, backend='stereo')
        ours = compare.parse('OpenNV', stereo + enabled, 1, backend='stereo')
        with patch('builtins.print'):
            compare.side_by_side([control, ours])

    def test_doors_keep_every_leg_and_the_state_of_the_files(self):
        leg = dict(index=1, direction='entry', name='NCR', worst=570., elapsed_s=.67, arrival_ms=619., control_ms=666.,
                   menu_frames=0, cpu_ms=1600., read_bytes=2**26, host=dict(read_bytes=2**20))
        back = dict(leg, direction='return', worst=80.)
        tail = '\nFly complete'
        ours = ('Fly profile same\nFly inputs common\nFly shared plugin\nFly settings s\nFly graphics sha256 own\n'
                'Fly graphics x direct []' + ''.join('\nFly door result ' + json.dumps(r) for r in (leg, back)) + tail)
        plain = ours.replace('\nFly shared plugin\nFly settings s\nFly graphics sha256 own\nFly graphics x direct',
                             '\nFly system 9Ex ' + 'a' * 64 + ' projector ' + 'b' * 64 + '\nFly graphics Windows wrapped')
        a, b = compare.parse_doors('OpenNV', ours, 2), compare.parse_doors('Windows 9Ex', plain, 2)
        with patch('builtins.print') as report:
            compare.doors_side_by_side([b, a, a, b])
        self.assertIn('570.0, 570.0', report.call_args_list[0].args[-1])
        for text, asked in ((ours, 3), (ours.replace(tail, ''), 2), (ours + '\nFly door rejected 1 return', 2),
                            (ours.replace('"return"', '"entry"'), 2), (ours.replace('"menu_frames": 0', '"menu_frames": 1'), 2)):
            with self.subTest(text=text[-60:]), self.assertRaises(ValueError):
                compare.parse_doors('OpenNV', text, asked)
        for other in (compare.parse_doors('Windows 9Ex', plain.replace('common', 'changed'), 2),
                      compare.parse_doors('Windows 9Ex', plain.replace('same', 'else'), 2), a):
            with self.assertRaises(ValueError):
                compare.doors_side_by_side([a, other])

    def test_only_the_unused_shell_may_be_absent(self):
        checks = {name: True for name in 'pwsh ffmpeg ffprobe python inputSeparate gate organizer build observer game'.split()}
        self.assertEqual(measure.missing(dict(checks=dict(checks, pwsh=False))), [])
        self.assertEqual(measure.missing(dict(checks=dict(checks, pwsh=False, game=False))), ['game'])
        with self.assertRaises(ValueError):
            measure.missing(dict(checks={}))

    def test_shared_line_place_and_time(self):
        common = ['windows', '--mod', '.', '--stock-game', '--totals', '--system-pair', '--rate', '60', '--flights', '1']
        args = measure.arguments([*common, '--doors', 'TheStripWorldNew', '--door-range', '0', '32', '--one-way', '4'])
        _, env, minutes = measure.trial(args)
        self.assertEqual((measure.PLACE, minutes, env['FC_DOOR_ONE_WAY']), ('17', 9, '[4]'))
        self.assertNotIn('FC_DOOR_WHY', env)
        with patch('sys.stderr'), self.assertRaises(SystemExit):
            measure.arguments([*common, '--one-way', '4'])


class Recipe(unittest.TestCase):
    def test_play_limit_applies_only_to_the_flat_new_vegas_profile(self):
        upstream = r'    { R"(\\Fallout( -)? New Vegas.*\\(FalloutNV)?(Launcher)?\.exe$)", {{'
        profile = build.overlay('src/util/config/config.cpp', upstream)
        self.assertIn(r'\\FalloutNV(Launcher)?\.exe$', profile)
        self.assertIn('"d3d9.maxFrameRate",', profile)
        self.assertIn('"60"', profile)
        self.assertIn('"d3d9.openNvTexturePacking",', profile)

    def test_refuse_wrong_or_missing_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'd3d9.dll'
            path.write_bytes(b'not an x86 DLL')
            with self.assertRaises(ValueError):
                build.verify(path)
            with self.assertRaises(ValueError):
                build.check_source(path.parent)
        for text in ('', 'xx'):
            with self.assertRaises(ValueError):
                build.replace_once(text, 'x', 'y')

    def test_anchors_require_the_expected_revision(self):
        with self.assertRaises(ValueError):
            build.overlay('src/d3d9/d3d9_device.cpp', 'other source')
        self.assertIn('OpenNV flat', build.overlay('version.h.in', '"@VCS_TAG@"'))
        portable = build.overlay('src/util/config/config.cpp',
                                 r'    { R"(\\Fallout( -)? New Vegas.*\\(FalloutNV)?(Launcher)?\.exe$)", {{')
        self.assertIn(r'\\FalloutNV(Launcher)?\.exe$', portable)
        self.assertNotIn('d3d9.openNvWaitOutsideLock', portable)
        self.assertIn('d3d9.openNvTexturePacking', portable)
        options = build.overlay('src/d3d9/d3d9_options.cpp', '    this->extraFrontbuffer = false;')
        self.assertIn('config.getOption<bool>("d3d9.openNvWaitOutsideLock", false)', options)
        device = build.overlay('src/util/util_unmap.h', '    MemoryFilePool();\nreturn m_allocation > 0;;')
        self.assertIn('MemoryFilePool(bool pack = false)', device)
        self.assertIn('return m_allocation >= 0;', device)

    def test_fence_lifetime_and_rotation_order(self):
        sample = """    m_parent->SetMostRecentlyUsedSwapchain(this);
      PresentImage(presentInterval);
      return D3D_OK;
      return D3DERR_DEVICEREMOVED;
#endif
    }
  }
    SyncFrameLatency();"""
        source = build.overlay_swapchain(sample)
        names = ('m_openNvPending.synchronize()', 'PresentImage(presentInterval)',
                 'sync::SyncPoint point(', 'm_openNvPending = point', 'lock = D3D9DeviceLock{}',
                 'point.synchronize()')
        order = [source.index(name) for name in names]
        self.assertEqual(order, sorted(order))
        self.assertEqual(source.count('SyncFrameLatency();'), 1)
        self.assertNotIn('m_wctx', source.split('lock = D3D9DeviceLock{}')[1])


if __name__ == '__main__':
    unittest.main()
