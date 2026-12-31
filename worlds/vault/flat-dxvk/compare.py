"""Compare complete private TTW routes, including the slow passes. Never capture frames."""
import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys

import measure
import OpenNVGraphics


@dataclass(frozen=True)
class Run:
    mode: str
    profile: str
    distance: float
    speed: float
    samples: tuple
    backend: str
    binaries: tuple
    clock: str
    inputs: str
    course: str = ''
    origin: tuple = ()


def movement(row):
    # Distances on foot are observations, not destinations. Match a real
    # starting pose and the requests, and keep any travel difference visible.
    sys.path.insert(0, str(measure.WIRE))
    try:
        import turn_walk
    finally:
        sys.path.pop(0)
    length = turn_walk.course()[-1][0]
    if (row.get('path') != 'turns' or row.get('clock') != 'wall' or
            not 235 <= row['left'] <= 345 or not 235 <= row['right'] <= 345 or
            not 0 < row['floor_pct'] <= 100 or not row['keyboard'] or not row['mouse'] or
            row['transitions'] < row['cells_seen'] - 1 or
            (row['returned'] and (row['cells_seen'] < 2 or row['transitions'] < row['cells_seen'])) or
            len(row['origin']) != 6 or not all(row['origin'][:2]) or
            not all(math.isfinite(v) for v in row['origin'][2:]) or
            row['course'] != turn_walk.signature() or not length <= row['elapsed_s'] < length + 4 or
            abs(row['achieved_kmh'] * row['elapsed_s'] - 3.6 * row['metres']) > .2):
        raise ValueError('Unverified on-foot measurements')
    parts = row['sections']
    if (set(parts) != {'steady', 'turning'} or
            any(sum(s[key] for s in parts.values()) != row[key]
                for key in ('frames', 'over25', 'over50', 'over100')) or
            abs(sum(s['elapsed_s'] for s in parts.values()) - row['elapsed_s']) > .002 or
            max(s['worst'] for s in parts.values()) != row['worst'] or
            any(not 0 < s['p99'] <= s['worst'] or not s['frames'] for s in parts.values())):
        raise ValueError('Unaccounted movement intervals')
    result = {k: row[k] for k in ('metres', 'left', 'right', 'floor_pct', 'keyboard', 'mouse', 'transitions', 'returned')}
    result.update({name + '_' + k: part[k] for name, part in parts.items()
                   for k in ('frames', 'p99', 'worst', 'over50')})
    return result


def parse(mode, output, flights, *, backend='flat', turns=False):
    def lines(prefix):
        return [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]

    profiles = lines('Fly profile ')
    rows = [json.loads(line) for line in lines('Fly result ')]
    traces = [json.loads(line) for line in lines('Fly trace ')]
    if (len(profiles) != 1 or len(rows) != flights or len(traces) != flights
            or output.splitlines().count('Fly complete') != 1):
        raise ValueError('Incomplete route comparison')
    if turns and (backend not in ('flat', 'system') or flights != 1):
        raise ValueError('Use one flat input course')
    shared = lines('Fly shared ')
    graphics = lines('Fly graphics sha256 ')
    inputs = lines('Fly inputs ')
    settings = lines('Fly settings ')
    if rows[0].get('clock') == 'wall' and (len(inputs) != 1 or len(settings) != int(mode == 'OpenNV')):
        raise ValueError('Missing comparison fingerprints')
    if len(shared) != int(mode == 'OpenNV'):
        raise ValueError('Unexpected Smooth Land selection')
    system = lines('Fly system 9Ex ')
    is_windows = backend == 'windows' or (backend == 'system' and mode == 'Windows 9Ex')
    if len(system) != int(backend == 'system' and is_windows):
        raise ValueError('Unexpected Windows control fingerprint')
    if len(graphics) != int(backend == 'flat' or (backend == 'system' and not is_windows)):
        raise ValueError('Unexpected flat DLL fingerprint')
    if is_windows:
        if len(lines('Fly graphics Windows wrapped ')) != 1:
            raise ValueError('Expected private Windows 9Ex graphics')
        if system:
            native, tag, wrapper = system[0].split()
            if tag != 'projector' or native == wrapper or len(native) != 64 or len(wrapper) != 64:
                raise ValueError('Invalid Windows or private display fingerprint')
            graphics.extend((native, wrapper))
    elif backend == 'stereo':
        if len(lines('Fly graphics TTWVR stereo ')) != 1 or len(lines('Fly view apart ')) != 1:
            raise ValueError('Missing TTWVR delivery check')
    elif backend not in ('flat', 'system') or len([line for line in lines('Fly graphics ') if ' direct ' in line]) != 1:
        raise ValueError('Expected direct DXVK')
    samples = []
    for row, trace in zip(rows, traces, strict=True):
        if not turns and (row['path'] != 'straight' or row['metres'] != rows[0]['metres'] or
                          row['kmh'] != rows[0]['kmh'] or not row['kmh'] > 0):
            raise ValueError('Mismatched flight')
        if (row.get('clock') != rows[0].get('clock')
                or trace['counts'] or row['cells_seen'] < (1 if turns else 2) or row['frames'] < 2
                or not row['metres'] > 0 or not row['achieved_kmh'] > 0
                or not 0 < row['p50'] <= row['p95'] <= row['p99'] <= row['worst']
                or not max(0., row['worst'] - 50) - .01 <= row['excess50_ms'] <= row['elapsed_s'] * 1000 + .5
                or (backend == 'stereo') != ('layered' in row)
                or (backend == 'stereo' and (not row['layered'] or row['ray_tracing']))
                or not 0 <= row['over100'] <= row['over50'] <= row['over25'] <= row['frames']):
            raise ValueError('Invalid route, frame counts or asymmetric instrumentation')
        sample = {key: row[key] for key in ('frames', 'elapsed_s', 'cells_seen', 'achieved_kmh', 'p50', 'p95',
                                            'p99', 'worst', 'over25', 'over50', 'over100', 'excess50_ms')}
        if backend == 'stereo':
            sample.update(layered=row['layered'], refresh_hz=row['sim_refresh'])
        if turns:
            sample.update(movement(row))
        elif row.get('clock') == 'wall':
            if (not 0 < row['driven_s'] <= row['elapsed_s'] + .003 or not row['game_s'] > 0 or
                    abs(row['achieved_kmh'] * row['elapsed_s'] - 3.6 * row['metres']) > 1 + .06 * row['elapsed_s']):
                raise ValueError('Inconsistent elapsed-time movement')
            sample.update(game_s=row['game_s'], driven_s=row['driven_s'])
        sample.update(cpu_ms=trace['cpu_ms'], read_ops=trace['read_ops'],
                      process_read_mib=round(trace['read_bytes'] / 2**20, 1),
                      host_read_mib=round(trace['host']['read_bytes'] / 2**20, 1),
                      available_mib=trace['host']['free_min_mib'], busy_pct=trace['host']['group_busy_pct'])
        if any(not math.isfinite(v) or v < 0 for v in sample.values()) or not sample['elapsed_s']:
            raise ValueError('Missing or invalid counts')
        samples.append(sample)
    return Run(mode, profiles[0], rows[0]['metres'], rows[0]['achieved_kmh' if turns else 'kmh'], tuple(samples), backend,
               tuple(graphics + shared + settings), rows[0].get('clock', 'game'), inputs[0] if inputs else '',
               rows[0]['course'] if turns else '', tuple(rows[0]['origin']) if turns else ())


def side_by_side(runs):
    if not runs or len({(r.profile, r.course or (r.distance, r.speed), r.backend, len(r.samples)) for r in runs}) != 1:
        raise ValueError('Incompatible load orders, routes or pass counts')
    if runs[0].course:
        start = runs[0].origin
        if any(r.origin[:2] != start[:2] or abs(math.remainder(r.origin[2] - start[2], 360.)) > 2 or
               math.dist(r.origin[3:], start[3:]) > 20 for r in runs):
            raise ValueError('On-foot starting position or heading changed')
    if any(run.clock != 'wall' for run in runs):
        raise ValueError('Comparison requires an elapsed-time pilot on both sides')
    if len({run.inputs for run in runs}) != 1 or not runs[0].inputs:
        raise ValueError('Comparison settings, controller or active mods changed')
    if len({row.get('refresh_hz') for r in runs for row in r.samples}) != 1:
        raise ValueError('Headset rate changed during comparison')
    groups = {}
    for run in runs:
        if any(r.mode == run.mode and r.binaries != run.binaries for r in runs):
            raise ValueError('Changed binaries within a comparison arm')
        groups.setdefault(run.mode, []).extend(run.samples)
    if 'OpenNV' not in groups or len(groups) < 2 or len({len(g) for g in groups.values()}) != 1:
        raise ValueError('Expected balanced control and OpenNV measurements')
    if runs[0].backend in ('flat', 'system') and len({r.binaries[0] for r in runs}) != len(groups):
        raise ValueError('The flat control must use a separate DXVK binary')
    for key, samples in groups.items():
        print(key, json.dumps(dict(
            passes=len(samples), median_of_passes={field: median(row[field] for row in samples) for field in samples[0]},
            slowest_ms=max(row['worst'] for row in samples),
            total_over50=sum(row['over50'] for row in samples),
            total_over100=sum(row['over100'] for row in samples),
            total_excess50_ms=round(sum(row['excess50_ms'] for row in samples), 2),
            achieved_kmh_range=[min(row['achieved_kmh'] for row in samples),
                                max(row['achieved_kmh'] for row in samples)],
            frames_per_second=round(sum(row['frames'] for row in samples) / sum(row['elapsed_s'] for row in samples), 2)
        ), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    control = parser.add_mutually_exclusive_group(required=True)
    control.add_argument('--reference', type=Path, help='unmodified 32-bit DXVK d3d9.dll')
    control.add_argument('--windows', action='store_true', help='private Windows D3D9Ex with and without Smooth Land')
    control.add_argument('--no-dxvk', action='store_true', help='Windows 9Ex alone versus the combined mod at 60 FPS')
    control.add_argument('--stereo', action='store_true', help='TTWVR in both runs, with and without Smooth Land')
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    parser.add_argument('--profile', choices=['OpenNV'])
    parser.add_argument('--headset-parts', type=Path)
    parser.add_argument('--rate', type=int, help='match a flat DXVK frame limit on both sides, default 90')
    route = parser.add_mutually_exclusive_group()
    route.add_argument('--ground', action='store_true')
    route.add_argument('--turns', action='store_true', help='one 60 FPS on-foot course per process')
    parser.add_argument('--turn-cell', nargs=2, type=int, metavar=('X', 'Y'))
    parser.add_argument('--flights', type=int, choices=range(1, 6))
    args = parser.parse_args()
    if args.rate is not None and (not args.reference or args.rate < 0):
        parser.error('--rate requires --reference and a nonnegative limit')
    if args.turn_cell and not args.turns:
        parser.error('Use --turn-cell only with --turns')
    if args.turns:
        if not (args.reference or args.no_dxvk) or args.rate not in (None, 60) or args.flights not in (None, 1):
            parser.error('Use --turns with one pass of --reference or --no-dxvk at 60 FPS')
        if args.reference:
            args.rate = 60
    args.flights = args.flights or (1 if args.turns else 3)
    common = [sys.executable, '-B', '-u', str(measure.HERE / 'measure.py'), '--mod', str(args.mod.resolve(strict=True)),
              '--flights', str(args.flights), '--storage', '--totals']
    if args.profile:
        common.extend(['--profile', args.profile])
    if args.headset_parts:
        common.extend(['--headset-parts', str(args.headset_parts.resolve(strict=True))])
    if args.ground:
        common.append('--ground')
    if args.turns:
        common.append('--turns')
        if args.turn_cell:
            common.extend(['--turn-cell', *map(str, args.turn_cell)])
    if args.rate is not None:
        common.extend(['--rate', str(args.rate)])
    backend = 'flat' if args.reference else 'stereo' if args.stereo else 'windows'
    if args.reference:
        if OpenNVGraphics.digest(args.reference) == OpenNVGraphics.digest(args.mod / OpenNVGraphics.FLAT):
            parser.error('The reference must be an independent stock DXVK binary')
        baseline = ('DXVK', ['reference', '--reference', str(args.reference.resolve(strict=True))])
    else:
        baseline = ('TTWVR', ['stereo']) if args.stereo else ('Windows 9Ex', ['windows'])
    if args.no_dxvk:
        common.extend(['--system-pair', '--rate', '60'])
        backend = 'system'
    ours = ('OpenNV', ['flat' if args.no_dxvk else backend])
    runs = []
    # Reverse the order for the second pair. Retain every pass and expose
    # memory pressure. A fresh process does not imply a cold OS file cache.
    for mode, flags in (baseline, ours, ours, baseline):
        command = [*common, *flags]
        if mode != 'OpenNV':
            command.append('--stock-game')
        print('Starting', mode, flush=True)
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                env={**os.environ, 'PYTHONUTF8': '1'})
        if result.returncode:
            raise RuntimeError((result.stdout + result.stderr)[-1600:])
        run = parse(mode, result.stdout, args.flights, backend=backend, turns=args.turns)
        if args.reference or args.no_dxvk:
            expected = args.mod / OpenNVGraphics.FLAT if mode == 'OpenNV' else args.reference
            if not expected:
                expected = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll'
            if run.binaries[0] != OpenNVGraphics.digest(expected):
                raise ValueError('The loaded renderer differs from the requested file')
        runs.append(run)
        print(mode, run.distance, 'm at', run.speed, 'km/h', json.dumps(run.samples), flush=True)
    side_by_side(runs)


if __name__ == '__main__':
    main()
