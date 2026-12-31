"""Record one bounded 4K player demonstration. The camera costs time."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import measure


def capture(folder, opts, mod, parts, rays, look):
    if (not (measure.LOCAL / 'bench/lane.running/pid').is_file() or folder.parent != measure.LOCAL
            or not folder.name.startswith('opennv-reel-') or any(folder.iterdir())):
        raise RuntimeError('Expected a private queued recording with fresh storage')
    flags = ['flat', '--uhd', '--profile', 'OpenNV', '--look', look, '--mod', str(mod),
             '--headset-parts', str(parts), '--flights', '1', '--rate', '60', '--totals',
             '--reel-to', str(folder), *opts]
    flags.extend(['--ray-queries', str(rays)] if rays else ['--system-pair'])
    command, env, _ = measure.trial(measure.arguments(flags))
    measure.preflight(env)
    print('Camera ready for the full 4K profile', flush=True)
    subprocess.run(command, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mod', type=Path, required=True)
    parser.add_argument('--headset-parts', type=Path, required=True)
    parser.add_argument('--look', default='quality', choices=['profile', 'quality', 'performance'])
    parser.add_argument('--rays', type=int, default=0)
    parser.add_argument('--corner', type=int, nargs=6, action='append')
    parser.add_argument('--door', type=int)
    parser.add_argument('--name', action='append', help='one short caption per place')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    group.add_argument('--output', type=Path)
    args = parser.parse_args()
    mod, parts = [p.resolve(strict=True) for p in (args.mod, args.headset_parts)]
    if bool(args.corner) == (args.door is not None) or not 0 <= args.rays <= 150:
        parser.error('Choose a doorway or up to two intersections and a valid lighting option')
    if args.corner:
        opts = [value for site in args.corner for value in ('--corner', *map(str, site))]
    else:
        opts = ['--door', str(args.door)]
    if args.worker:
        if not args.corner:
            opts = ['--doors', 'TheStripWorldNew', '--door-range', str(args.door), '1']
        capture(args.worker.resolve(strict=True), opts, mod, parts, args.rays, args.look)
        return
    output = args.output.resolve()
    if (output.parent != measure.LOCAL / 'dxvk' or output.suffix.lower() != '.mp4'
            or os.path.lexists(output) or not args.name or len(args.name) != len(args.corner or [args.door])
            or any(len(n) > 32 for n in args.name)):
        parser.error('Use a new local dxvk MP4 and one caption per destination')
    with tempfile.TemporaryDirectory(dir=measure.LOCAL, prefix='opennv-reel-') as root:
        folder = Path(root)
        command = [Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe', measure.LANE.as_posix(), '17', '9',
                   Path(sys.executable).as_posix(), '-B', '-u', Path(__file__).resolve().as_posix(),
                   '--worker', folder.as_posix(), '--mod', mod.as_posix(), '--headset-parts', parts.as_posix(),
                   '--rays', str(args.rays), '--look', args.look, *opts]
        subprocess.run(command, check=True, cwd=measure.HERE.parents[2])
        import reel_export
        reel_export.compose(folder, output, args, mod)


if __name__ == '__main__':
    main()
