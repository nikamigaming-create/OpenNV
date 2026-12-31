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


def parse(mode, output, flights):
    def lines(prefix):
        return [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]

    profiles = lines('Fly profile ')
    rows = [json.loads(line) for line in lines('Fly result ')]
    traces = [json.loads(line) for line in lines('Fly trace ')]
    if (len(profiles) != 1 or len(rows) != flights or len(traces) != flights
            or output.splitlines().count('Fly complete') != 1):
        raise ValueError('Incomplete flight comparison')
    expected = mode == 'OpenNV'
    if len(lines('Fly shared ')) != int(expected):
        raise ValueError('Unexpected Smooth Land selection')
    if mode in ('OpenNV', 'DXVK') and len(lines('Fly graphics sha256 ')) != 1:
        raise ValueError('Missing flat DLL fingerprint')
    if mode == 'Windows' and len(lines('Fly graphics Windows direct ')) != 1:
        raise ValueError('Expected direct Windows graphics')
    samples = []
    for row, trace in zip(rows, traces, strict=True):
        if (row['path'] != 'straight' or row['metres'] != rows[0]['metres'] or row['kmh'] != rows[0]['kmh']
                or trace['counts'] or row['cells_seen'] < 2 or row['frames'] < 2
                or not 0 < row['p50'] <= row['p95'] <= row['p99'] <= row['worst']
                or not 0 <= row['over100'] <= row['over50'] <= row['over25'] <= row['frames']):
            raise ValueError('Invalid route, frame counts or asymmetric instrumentation')
        sample = {key: row[key] for key in ('frames', 'elapsed_s', 'cells_seen', 'achieved_kmh', 'p50', 'p95',
                                            'p99', 'worst', 'over25', 'over50', 'over100')}
        sample.update(cpu_ms=trace['cpu_ms'], read_ops=trace['read_ops'],
                      process_read_mib=round(trace['read_bytes'] / 2**20, 1),
                      host_read_mib=round(trace['host']['read_bytes'] / 2**20, 1),
                      available_mib=trace['host']['free_min_mib'], busy_pct=trace['host']['group_busy_pct'])
        if any(not math.isfinite(v) or v < 0 for v in sample.values()) or not sample['elapsed_s']:
            raise ValueError('Missing or invalid counts')
        samples.append(sample)
    return Run(mode, profiles[0], rows[0]['metres'], rows[0]['kmh'], tuple(samples))


def side_by_side(runs):
    if not runs or len({(r.profile, r.distance, r.speed, len(r.samples)) for r in runs}) != 1:
        raise ValueError('Incompatible load orders, routes or pass counts')
    groups = {}
    for run in runs:
        groups.setdefault(run.mode, []).extend(run.samples)
    if 'OpenNV' not in groups or len(groups) < 2 or len({len(g) for g in groups.values()}) != 1:
        raise ValueError('Expected balanced control and OpenNV measurements')
    for key, samples in groups.items():
        print(key, json.dumps(dict(
            passes=len(samples), median_of_passes={field: median(row[field] for row in samples) for field in samples[0]},
            slowest_ms=max(row['worst'] for row in samples),
            total_over50=sum(row['over50'] for row in samples),
            frames_per_second=round(sum(row['frames'] for row in samples) / sum(row['elapsed_s'] for row in samples), 2)
        ), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    control = parser.add_mutually_exclusive_group(required=True)
    control.add_argument('--reference', type=Path, help='unmodified 32-bit DXVK d3d9.dll')
    control.add_argument('--windows', action='store_true', help='native D3D9 without a graphics override')
    control.add_argument('--stereo', action='store_true', help='TTWVR in both runs, with and without Smooth Land')
    parser.add_argument('--mod', type=Path, default=measure.DEFAULT)
    parser.add_argument('--profile', choices=['OpenNV'])
    parser.add_argument('--ground', action='store_true')
    parser.add_argument('--flights', type=int, default=3, choices=range(1, 6))
    args = parser.parse_args()
    common = [sys.executable, '-B', '-u', str(measure.HERE / 'measure.py'), '--mod', str(args.mod.resolve(strict=True)),
              '--flights', str(args.flights), '--storage', '--totals']
    if args.profile:
        common.extend(['--profile', args.profile])
    if args.ground:
        common.append('--ground')
    if args.reference:
        baseline = ('DXVK', ['reference', '--reference', str(args.reference.resolve(strict=True))])
    else:
        baseline = ('TTWVR', ['stereo']) if args.stereo else ('Windows', ['windows'])
    ours = ('OpenNV', ['stereo' if args.stereo else 'flat'])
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
        run = parse(mode, result.stdout, args.flights)
        runs.append(run)
        print(mode, run.distance, 'm at', run.speed, 'km/h', json.dumps(run.samples), flush=True)
    side_by_side(runs)


if __name__ == '__main__':
    main()
