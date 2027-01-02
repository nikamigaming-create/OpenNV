import tempfile
import struct
import unittest
from pathlib import Path
from unittest.mock import patch

import graphics_wire
from flight_trace import EVENT, HEADER, LIMIT, Span, peak_work, read, report, summary
from graphics_wire import verified_modules
from heap_route import route
import storage_trace


class Trace(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / 'dxvk.events'
        self.window = self.folder / 'flight.window'
        self.window.write_text('100 7 1 1.04 100000 8 512\n1 90000 50000 125000 7 512')

    def test_publication_and_requested_audit_must_be_observed(self):
        on = '[Smooth Land]\nbIndexCells=1\n'
        off = on.replace('=1', '=0')
        note = 'cell index: checked tables 2 cells 121 bytes 980 ms 4 existing 0 unavailable 0 unpublished 0'
        graphics_wire.check_index(on, [note])
        graphics_wire.check_index(on, [note + ' audit written lookups 8/8'], audit=True)
        graphics_wire.check_index(on, [], skipped=True)
        graphics_wire.check_index(off, [])
        for ini, entries, audit in [(on, [], False), (on, [note], True), (off, [note], False),
                                    (on, [note, note], False), (on, [note.replace('tables 2', 'tables 0')], False),
                                    (on, [note.replace('unpublished 0', 'unpublished 1')], False)]:
            with self.subTest(notes=entries), self.assertRaises(RuntimeError):
                graphics_wire.check_index(ini, entries, audit=audit)

    def test_comparison_ignores_only_the_selected_plugin(self):
        for name in ('loadorder.txt', 'plugins.txt', 'Fallout.ini'):
            (self.folder / name).write_text('same')
        dll = self.folder / 'NVSE/Plugins/OpenNVWire.dll'
        dll.parent.mkdir(parents=True)
        dll.write_bytes(b'controller')
        listing = self.folder / 'modlist.txt'
        with patch.object(graphics_wire, 'WIRE_MOD', self.folder):
            listing.write_text('+Wire\n+Stream\n+Far land\n')
            with patch.object(graphics_wire, 'SMOOTH', None):
                reference = graphics_wire.comparison_inputs(self.folder)
            with patch.object(graphics_wire, 'SMOOTH', self.folder):
                with self.assertRaises(RuntimeError):
                    graphics_wire.comparison_inputs(self.folder)
                listing.write_text('+Wire\n+Stream\n+Smooth Land\n+Far land\n')
                self.assertEqual(graphics_wire.comparison_inputs(self.folder), reference)
                (self.folder / 'Fallout.ini').write_text('different')
                self.assertNotEqual(graphics_wire.comparison_inputs(self.folder), reference)
                (self.folder / 'Fallout.ini').write_text('same')
                listing.write_text('+Wire\n+Stream\n+Smooth Land\n+Extra\n+Far land\n')
                self.assertNotEqual(graphics_wire.comparison_inputs(self.folder), reference)

    def log(self, *, pid=100, rate=1000, count=1, version=2, seq=1, capacity=LIMIT, thread=7, end=1040):
        with self.path.open('wb') as file:
            file.write(HEADER.pack(version, pid, rate, count, capacity))
            file.write(EVENT.pack(seq, thread, 1010, end, b'Present', 9))
            file.truncate(HEADER.size + EVENT.size * LIMIT)

    def test_wire_clock_owner_and_interval(self):
        self.log()
        self.window.write_text('100 7 1 1.04 100000 8 512\n2 90000 50000 125000 7 512\n1 10000 0 10 1 0')
        self.assertEqual(list(read(self.path, 100, 0, 1)), [])
        diag = report(self.folder, 100, [10, 30], land=False, dxvk=True)
        self.assertEqual(diag['counts'], {'Present': 1})
        self.assertEqual((diag['cpu_ms'], diag['read_ops'], diag['read_bytes']), (10., 8, 512))
        self.assertEqual(diag['late'], [[.01, 30]])
        self.assertEqual(diag['frames'], [dict(frame=2, at_s=.01, ms=30, main=[['Present', 30, 9]], worker=[],
                                              work=dict(main_cpu_ms=5., process_cpu_ms=9., main_cycles=125000,
                                                        reads=7, read_bytes=512))])
        for pid, values in [(101, [10, 30]), (100, [20]), (100, [0, 40]), (100, [float('nan')])]:
            with self.subTest(pid=pid, values=values), self.assertRaises(ValueError):
                report(self.folder, pid, values, land=False, dxvk=True)

    def test_aligned_peak_samples_and_matched_totals(self):
        values = [1, 44, 55, 44, 2, 55, 4]
        rows = [f'{index} 10 10 123 5 24' for index in (3, 6, 2, 4, 7)]
        totals = (50, 25, 120)
        self.assertEqual(list(peak_work(rows, values, totals)), [3, 6, 2, 4, 7])
        for bad in (rows[:4], rows[::-1], [*rows, rows[0]], ['3 10 10 123 5 25', *rows[1:]],
                    ['3 10 10 123 -1 24', *rows[1:]]):
            with self.assertRaises(ValueError):
                peak_work(bad, values, totals)
        with self.assertRaises(ValueError):
            report(self.folder, 100, [40], land=False, dxvk=False)
        self.window.write_text('100 7 1 1.04 100000 8 512')
        self.assertEqual(report(self.folder, 100, [40], land=False, dxvk=False)['counts'], {})

    def test_line_alignment_and_little_endian_fields(self):
        self.assertEqual((HEADER.size, EVENT.size), (128, 64))
        raw = HEADER.pack(2, 100, 10_000_000, 0x12345678, LIMIT)
        self.assertEqual(raw[64:68], b'\x78\x56\x34\x12')
        row = EVENT.pack(1, 7, 1010, 1040, b'Present', 0x0102030405060708)
        self.assertEqual(row[56:64], bytes(range(8, 0, -1)))

    def test_host_reads_are_bracketed_and_distinct_from_process_io(self):
        point = storage_trace.Sample
        samples = [point(.89, .9, 200, 2000, 12, 6000, 0, 50), point(.99, 1, 210, 3000, 14, 5900, 10, 100),
                   point(1.01, 1.02, 212, 3400, 15, 5800, 20, 150), point(1.05, 1.06, 213, 3800, 17, 6000, 35, 200)]
        self.log()
        result = report(self.folder, 100, [40], land=False, dxvk=True, host=samples)
        self.assertEqual(result['read_bytes'], 512)
        self.assertEqual(result['frames'][0]['host'], result['host'])
        self.assertEqual(result['host'], dict(reads=3, read_bytes=800, page_ins=3, free_min_mib=5800,
                                              group_busy_pct=75., before_ms=10., after_ms=20., largest_gap_ms=50.))
        backwards = [*samples[:2], point(1.01, 1.02, 209, 3400, 15, 5800, 20, 150), samples[3]]
        no_clock = [*samples[:3], point(1.05, 1.06, 213, 3800, 17, 6000, 35, 100)]
        for invalid in (samples[2:], samples[:-1], backwards, no_clock):
            with self.assertRaises(ValueError):
                storage_trace.select(invalid, 1., 1.04)
        with storage_trace.collect(False) as disabled:
            self.assertIsNone(disabled)

    def test_missing_overflow_and_unpublished_fail(self):
        for bad in (dict(count=LIMIT + 1), dict(capacity=1), dict(pid=7), dict(version=1), dict(rate=0),
                    dict(seq=0), dict(seq=2), dict(thread=0), dict(end=1000), dict(count=0)):
            self.log(**bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                report(self.folder, 100, [40], land=False, dxvk=True)
        self.path.write_bytes(b'partial')
        with self.assertRaises(ValueError):
            report(self.folder, 100, [40], land=False, dxvk=True)

    def test_x86_texture_backing_is_separate_from_mapped_bytes(self):
        events = [Span(1, 1., 1.02, 'Present', 0)]
        for label, size in [('Allocated', 6 << 30), ('Used', 5 << 30), ('Mapped', 80 << 20), ('Views', 83 << 20)]:
            events.append(Span(1, 1.01, 1.01, 'Texture' + label, size))
        stats = summary([20], 1, 1., 1.02, events, dxvk=True)['texture_backing']
        self.assertEqual(stats, dict(samples=1, allocated_peak_bytes=6 << 30, used_peak_bytes=5 << 30,
                                     mapped_peak_bytes=80 << 20, views_peak_bytes=83 << 20))
        with self.assertRaises(ValueError):
            summary([20], 1, 1., 1.02, events[:3] + events[4:], dxvk=True)

    def test_queue_samples_must_belong_to_all_polls(self):
        events = [Span(1, .9, .9, 'LoadTasks', 8), Span(1, 1., 1.05, 'CellWait', 0),
                  Span(1, 1.02, 1.021, 'CellNap', 1)]
        for label in ('CellTasks', 'Urgent', 'FinishQueue', 'QueuedCells', 'NearbyCritical'):
            for t, n in ((1.001, 5), (1.019, 2), (1.049, 0)):
                events.append(Span(1, t, t, label, n))
        row, = summary([100], 1, 1, 1.1, events, dxvk=False)['cell_waits']
        self.assertEqual((row['before'], row['queue']['Urgent']), ([8], [5, 2, 0]))
        for broken in (events[:-1], events[:6], [*events, Span(1, 1.012, 1.012, 'UnknownLoader', 0)]):
            with self.assertRaises(ValueError):
                summary([100], 1, 1, 1.1, broken, dxvk=False)

    def test_terrain_advances_once_on_main_even_at_wrap(self):
        first = Span(1, 1.001, 1.001, 'LandFrame', 2**32 - 1)
        second = Span(1, 1.011, 1.011, 'LandFrame', 0)
        summary([10, 10], 1, 1, 1.02, [first, second], dxvk=False)
        for bad in ([first], [first, first], [first, Span(2, 1.011, 1.011, 'LandFrame', 0)]):
            with self.assertRaises(ValueError):
                summary([10, 10], 1, 1, 1.02, bad, dxvk=False)

    def test_overlapping_and_cross_frame_work(self):
        events = [Span(1, .9, 1.04, 'CellWait', 0), Span(2, 1.01, 1.032, 'Texture', 512),
                  Span(2, 1.012, 1.02, 'Allocate', 32)]
        diag = summary([30, 50], 1, 1, 1.08, events, dxvk=False)
        self.assertEqual(diag['frames'][0], dict(frame=2, at_s=.03, ms=50, main=[['CellWait', 10, 0]], worker=[['Texture', 2, 512]]))
        self.assertEqual(diag['late'], [[0, 30], [.03, 50]])
        self.assertEqual(diag['longest_ms'], {'main/CellWait': 40., 'worker/Texture': 22., 'worker/Allocate': 8.})

    def test_naps_belong_to_their_wait_and_thread(self):
        events = [Span(1, 1.01, 1.04, 'CellWait', 3), Span(1, 1.011, 1.013, 'CellNap', 1),
                  Span(1, 1.017, 1.019, 'CellNap', 1), Span(2, 1.01, 1.04, 'CellNap', 1),
                  Span(1, 1.08, 1.082, 'CellNap', 1)]
        row, = summary([100], 1, 1, 1.1, events, dxvk=False)['cell_waits']
        self.assertEqual(row, dict(at_s=.01, ms=30, priority=3, naps=2, asleep_ms=4, longest_nap_ms=2))

    def test_cell_process_reads_are_deltas_across_all_polls(self):
        events = [Span(1, 1., 1.05, 'CellWait', 0), Span(1, 1.02, 1.021, 'CellNap', 1)]
        for t, n, size in [(1.001, 300, 500), (1.019, 300, 500), (1.049, 305, 700)]:
            events.extend([Span(1, t, t, 'CellReads', n), Span(1, t, t, 'CellBytes', size)])
        row, = summary([100], 1, 1, 1.1, events, dxvk=False)['cell_waits']
        self.assertEqual((row['reads'], row['bytes'], row['polls_with_reads']), (5, 200, 1))
        with self.assertRaises(ValueError):
            summary([100], 1, 1, 1.1, events[:-1], dxvk=False)
        with self.assertRaises(ValueError):
            summary([100], 1, 1, 1.1, events[:-1] + [Span(1, 1.05, 1.05, 'CellBytes', 0)], dxvk=False)
        with self.assertRaises(ValueError):
            summary([100], 1, 1, 1.1, [Span(2, 1.01, 1.02, 'Present', 0)], dxvk=True)

    def test_lock_overlap_counts_waiting_threads(self):
        events = [Span(1, 1.01, 1.04, 'SyncFrameLatency', 0), Span(1, 1.00, 1.02, 'lockContested', 0),
                  Span(2, 1.005, 1.015, 'lockContested', 0), Span(3, 1.008, 1.05, 'lockContested', 0)]
        row = summary([40], 1, 1, 1.04, events, dxvk=False)
        self.assertEqual((row['worker_lock_ms'], row['worker_lock_during_pacing_ms']), (42., 35.))

    def test_observe_only_the_game_side_of_a_public_heap_call(self):
        modules = [dict(name='FalloutNV.exe', base=1000, size=500), dict(name='TTWVR.dll', base=2000, size=50)]
        memory = {1000: b'\xe8' + struct.pack('<i', 95) + b'\xc3' + bytes(42),
                  1100: b'\xe9' + struct.pack('<i', 895)}
        def read(address, size):
            self.assertIn(address, memory)
            return memory[address][:size]
        self.assertEqual(route(modules, 1000, read), ['ttwvr.dll'])
        memory[1100] = b'\xc3' + bytes(4)
        self.assertEqual(route(modules, 1000, read), [])


class GraphicsModules(unittest.TestCase):
    game = Path('test-game')
    base = ('FalloutNV.exe', 'nvse_1_4.dll', 'usvfs_x86.dll', 'OpenNVSmoothLand.dll', 'vulkan-1.dll')

    def check(self, *names, renderer=False, direct=False, chosen=True):
        loaded = [{'name': n, 'path': str(self.game/n)} for n in (*self.base, *names)]
        return verified_modules(loaded, self.game, renderer=renderer, chosen=chosen, direct=direct, smooth=True)

    def test_native_control_needs_both_windows_and_private_display(self):
        env = {'SystemRoot': 'Windows'}
        log = '1234 D3D9Ex windowed 00000000'
        modules = [dict(name='d3d9.dll', path=str(self.game / 'd3d9.dll')),
                   dict(name='d3d9.dll', path='Windows/SysWOW64/d3d9.dll')]
        with patch.dict('os.environ', env):
            graphics_wire.windows_control(modules, self.game, log, 1234)
            for wrong in ('ttwvr.dll', 'vulkan-1.dll', 'FCGraphics.dll', 'OpenNVSmoothLand.dll', 'dxvk.dll'):
                with self.assertRaises(RuntimeError):
                    graphics_wire.windows_control([*modules, dict(name=wrong)], self.game, log, 1234)
            for missing, report in ((modules[:1], log), (modules[1:], log), (modules, ''), (modules, '9' + log)):
                with self.assertRaises(RuntimeError):
                    graphics_wire.windows_control(missing, self.game, report, 1234)

    def test_flat_and_stereo_owners(self):
        self.assertIn('fcgraphics.dll', self.check('FCGraphics.dll'))
        self.assertIn('d3d9.dll', self.check('d3d9.dll', direct=True))
        self.assertIn('ttwvr.dll', self.check('TTWVR.dll', 'ttwvr_dxvk_d3d9.dll', renderer=True, chosen=False))
        with self.assertRaises(RuntimeError):
            self.check('TTWVR.dll', renderer=True, chosen=False)
        with self.assertRaises(RuntimeError):
            self.check('d3d9.dll')
        with self.assertRaises(RuntimeError):
            self.check('ttwvr_dxvk_d3d9.dll', 'FCGraphics.dll')
        with self.assertRaises(RuntimeError):
            self.check('TTWVR.dll', 'FCGraphics.dll', renderer=True, chosen=False)
        with self.assertRaises(RuntimeError):
            self.check('TTWVR.dll', renderer=False, chosen=False)
        with self.assertRaises(RuntimeError):
            self.check('TTWVR.dll', 'OpenNVFlat.dll', renderer=True, chosen=False)


if __name__ == '__main__':
    unittest.main()
