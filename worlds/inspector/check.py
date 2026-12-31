"""Rerun rays against a test copy without opening the game or changing existing reports.

Run through lane2.sh and alone.sh since this compiles a private copy of the ray library.
Use --data for the test copy's Data directory and --plugin for an alternate build.
For the second room layout use --disable 001021 --enable 001022 own-room.
For a new interior use --plugin <file> --cell <editor ID> --start <x> <y> <z>.
Add --master <file> before the primary mod or --overlay <file> after it, in
load order. Each file's folder also contributes loose meshes and textures.
To prepare one private room survey, add --view-slot <fresh-name>.
An exit code of 1 means findings remain. A clean scan does not prove gameplay.
"""
import argparse
import hashlib
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import scene
import survey
from lands import LANDS, Land
from notes import Notes


def _local_number(text):
    number = int(text, 16)
    if not 0 < number <= 0xFFFFFF:
        raise argparse.ArgumentTypeError('Use the local six-digit hexadecimal form number')
    return number


def _report(folder, data, lands, requested, masters=(), overlays=(), views=False):
    book = scene.Book(lands[0].plugin, data=data, masters=masters, overlays=overlays)
    prefix = book.slots[book.main.name.casefold()] << 24
    switches = {prefix | number: enabled for number, enabled in requested.items()}
    builds = {plugin.name: hashlib.sha256(plugin.raw).hexdigest()[:16] for plugin in book.active}
    build = builds[book.main.name]
    reports = [f'{name} ({digest})' for name, digest in builds.items()]
    total = 0
    for index, land in enumerate(lands):
        result = folder / str(index)
        plan = survey.survey(land, result, book=book, switches=switches, capture=views)
        if plan['build'] != build:
            raise RuntimeError('The plugin changed during the check. Run it again.')
        count = len(plan['faults'])
        total += count
        reports.append(f'{land.title} ({build}), {len(plan["squares"])} squares, {count} ray findings')
        for name, drawn in plan['sources'].items():
            reports.append(f'  {name} contributes {drawn} drawn references')
        for source in plan['arrivals']:
            reports.append(f'  Door arrival from {source}')
        if count:
            reports.append(Notes(result).list(include_warnings=False))
    for plugin in book.active:
        path = plugin.path
        if hashlib.sha256(path.read_bytes()).hexdigest()[:16] != builds[path.name]:
            raise RuntimeError(f'{path.name} changed during the check. Run it again.')
    for message in book.warnings:
        reports.append(f'Warning: {message}')
        total += 1
    return total, '\n'.join(reports)


def _places(parser, args):
    if args.cell is not None:
        if args.lands or not args.plugin or not args.start or not args.cell.strip():
            parser.error('Use --cell with --plugin and --start X Y Z instead of registered places')
        if not all(math.isfinite(value) for start in args.start for value in start):
            parser.error('The starting coordinates must be finite')
        starts = tuple(tuple(start) for start in args.start)
        return [Land(args.cell, args.plugin, args.cell, starts, 336, 'Local inspection', day=False)]
    if args.start:
        parser.error('--start requires --cell')
    if not args.lands or any(name not in LANDS or LANDS[name].also for name in args.lands):
        parser.error('Choose one or more standalone places or specify --cell')
    lands = [LANDS[name] for name in args.lands]
    if len({land.plugin for land in lands}) != 1:
        parser.error('Choose places from one plugin at a time')
    if args.plugin:
        lands = [replace(land, plugin=args.plugin) for land in lands]
    return lands


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    places = ', '.join(name for name, land in LANDS.items() if not land.also)
    parser.add_argument('lands', nargs='*', help=f'Registered places: {places}')
    parser.add_argument('--data', required=True, type=Path)
    parser.add_argument('--plugin', type=Path)
    parser.add_argument('--master', type=Path, action='append', default=[], help='Load before --plugin, repeatable')
    parser.add_argument('--overlay', type=Path, action='append', default=[], help='Load after --plugin, repeatable')
    parser.add_argument('--cell', help='Editor ID of one unregistered interior')
    parser.add_argument('--start', nargs=3, type=float, action='append', metavar=('X', 'Y', 'Z'),
                        help='A walkable point, repeat for disconnected entrances')
    parser.add_argument('--enable', action='append', type=_local_number, default=[])
    parser.add_argument('--disable', action='append', type=_local_number, default=[])
    parser.add_argument('--view-slot', help='Prepare one room for inspection in a private flat worker')
    args = parser.parse_args(argv)
    if not args.data.is_dir():
        parser.error('The test Data directory does not exist')
    lands = _places(parser, args)
    if not lands[0].plugin.is_file():
        parser.error('The requested plugin does not exist')
    if set(args.enable) & set(args.disable):
        parser.error('Cannot both enable and disable a reference')
    switches = {**dict.fromkeys(args.enable, True), **dict.fromkeys(args.disable, False)}
    if switches and len(lands) != 1:
        parser.error('Test one place at a time with explicit switch settings')
    destination = None
    if args.view_slot is not None:
        from private_views import slot, supported
        if (len(lands) != 1 or not supported(lands[0]) or args.cell or switches
                or args.master or args.overlay):
            parser.error('A private view slot requires one registered hall room without overrides')
        try:
            destination = slot(args.view_slot)
        except ValueError as error:
            parser.error(str(error))
        if destination.exists():
            parser.error('Choose a fresh view slot')
    print('Static geometry only. Gameplay not proven.', flush=True)
    for number, enabled in switches.items():
        print(f'Assuming {number:06X} is {"enabled" if enabled else "disabled"}', flush=True)
    # A loaded DLL stays locked on Windows. Let the worker exit before cleanup.
    with TemporaryDirectory(prefix='opennv-rays-') as scratch:
        with ProcessPoolExecutor(max_workers=1) as worker:
            job = worker.submit(_report, Path(scratch), args.data, lands, switches,
                                args.master, args.overlay, destination is not None)
            try:
                total, report = job.result()
            except (Exception, SystemExit) as error:
                parser.error(f'Inspection could not finish: {error}')
        if destination is not None:
            source = Path(scratch) / '0/plan.json'
            destination.mkdir(parents=True)
            with (destination / 'plan.json').open('xb') as output:
                output.write(source.read_bytes())
            print('Prepared private view slot', args.view_slot)
    print(report)
    return int(total != 0)


if __name__ == '__main__':
    raise SystemExit(main())
