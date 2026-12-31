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


@dataclass(frozen=True)
class Run:
    mode: str
    profile: str
    distance: float
    speed: float
    samples: tuple
    backend: str
    binaries: tuple


def parse(mode, output, flights, *, backend='flat'):
    def lines(prefix):
        return [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]

    profiles = lines('Fly profile ')
    rows = [json.loads(line) for line in lines('Fly result ')]
    traces = [json.loads(line) for line in lines('Fly trace ')]
    if (len(profiles) != 1 or len(rows) != flights or len(traces) != flights
            or output.splitlines().count('Fly complete') != 1):
        raise ValueError('Incomplete flight comparison')
    shared = lines('Fly shared ')
    graphics = lines('Fly graphics sha256 ')
    if len(shared) != int(mode == 'OpenNV'):
        raise ValueError('Unexpected Smooth Land selection')
    if len(graphics) != int(backend == 'flat'):
        raise ValueError('Unexpected flat DLL fingerprint')
    if backend == 'windows':
        if len(lines('Fly graphics Windows wrapped ')) != 1:
            raise ValueError('Expected private Windows 9Ex graphics')
    elif backend == 'stereo':
        if len(lines('Fly graphics TTWVR stereo ')) != 1 or len(lines('Fly view apart ')) != 1:
            raise ValueError('Missing TTWVR delivery check')
    elif backend != 'flat' or len([line for line in lines('Fly graphics ') if ' direct ' in line]) != 1:
        raise ValueError('Expected direct DXVK')
    samples = []
    for row, trace in zip(rows, traces, strict=True):
        if (row['path'] != 'straight' or row['metres'] != rows[0]['metres'] or row['kmh'] != rows[0]['kmh']
                or trace['counts'] or row['cells_seen'] < 2 or row['frames'] < 2
                or not row['metres'] > 0 or not row['kmh'] > 0 or not row['achieved_kmh'] > 0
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
        sample.update(cpu_ms=trace['cpu_ms'], read_ops=trace['read_ops'],
                      process_read_mib=round(trace['read_bytes'] / 2**20, 1),
                      host_read_mib=round(trace['host']['read_bytes'] / 2**20, 1),
                      available_mib=trace['host']['free_min_mib'], busy_pct=trace['host']['group_busy_pct'])
        if any(not math.isfinite(v) or v < 0 for v in sample.values()) or not sample['elapsed_s']:
            raise ValueError('Missing or invalid counts')
        samples.append(sample)
    return Run(mode, profiles[0], rows[0]['metres'], rows[0]['kmh'], tuple(samples), backend, tuple(graphics + shared))


def side_by_side(runs):
    if not runs or len({(r.profile, r.distance, r.speed, r.backend, len(r.samples)) for r in runs}) != 1:
        raise ValueError('Incompatible load orders, routes or pass counts')
    if len({row.get('refresh_hz') for r in runs for row in r.samples}) != 1:
        raise ValueError('Headset rate changed during comparison')
    groups = {}
    for run in runs:
        if any(r.mode == run.mode and r.binaries != run.binaries for r in runs):
            raise ValueError('Changed binaries within a comparison arm')
        groups.setdefault(run.mode, []).extend(run.samples)
    if 'OpenNV' not in groups or len(groups) < 2 or len({len(g) for g in groups.values()}) != 1:
        raise ValueError('Expected balanced control and OpenNV measurements')
    for key, samples in groups.items():
        print(key, json.dumps(dict(
            passes=len(samples), median_of_passes={field: median(row[field] for row in samples) for field in samples[0]},
            slowest_ms=max(row['worst'] for row in samples),
            total_over50=sum(row['over50'] for row in samples),
            total_over100=sum(row['over100'] for row in samples),
            total_excess50_ms=round(sum(row['excess50_ms'] for row in samples), 2),
            frames_per_second=round(sum(row['frames'] for row in samples) / sum(row['elapsed_s'] for row in samples), 2)
        ), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    control = parser.add_mutually_exclusive_group(required=True)
    control.add_argument('--reference', type=Path, help='unmodified 32-bit DXVK d3d9.dll')
    control.add_argument('--windows', action='store_true', help='private Windows D3D9Ex with and without Smooth Land')
    control.add_argument('--stereo', action='store_true', help='TTWVR in both runs, with and without Smooth Land')
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    parser.add_argument('--profile', choices=['OpenNV'])
    parser.add_argument('--rate', type=int, help='match a flat DXVK frame limit on both sides, default 90')
    parser.add_argument('--ground', action='store_true')
    parser.add_argument('--flights', type=int, default=3, choices=range(1, 6))
    args = parser.parse_args()
    if args.rate is not None and (not args.reference or args.rate < 0):
        parser.error('--rate requires --reference and a nonnegative limit')
    common = [sys.executable, '-B', '-u', str(measure.HERE / 'measure.py'), '--mod', str(args.mod.resolve(strict=True)),
              '--flights', str(args.flights), '--storage', '--totals']
    if args.profile:
        common.extend(['--profile', args.profile])
    if args.ground:
        common.append('--ground')
    if args.rate is not None:
        common.extend(['--rate', str(args.rate)])
    backend = 'flat' if args.reference else 'stereo' if args.stereo else 'windows'
    if args.reference:
        baseline = ('DXVK', ['reference', '--reference', str(args.reference.resolve(strict=True))])
    else:
        baseline = ('TTWVR', ['stereo']) if args.stereo else ('Windows 9Ex', ['windows'])
    ours = ('OpenNV', [backend])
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
        run = parse(mode, result.stdout, args.flights, backend=backend)
        runs.append(run)
        print(mode, run.distance, 'm at', run.speed, 'km/h', json.dumps(run.samples), flush=True)
    side_by_side(runs)


if __name__ == '__main__':
    main()
