"""Assemble a private offline field guide from local evidence.

All images and clips stay in the local output tree. Only the generator and
the blank template belong in source control. Browser playback uses file
URLs relative to the report. A build count never assigns motion coverage.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import subprocess

from .scene_grid import CELL, HEAD


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def encode(data):
    return json.dumps(data, separators=(',', ':'), ensure_ascii=False, allow_nan=False).replace('<', r'\u003c')


def preview(path, at=None):
    seek = [] if at is None else ['-ss', str(at)]
    frame = subprocess.check_output(
        ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '2', *seek, '-i', str(path),
         '-an', '-frames:v', '1', '-q:v', '2', '-c:v', 'mjpeg', '-f', 'image2pipe', 'pipe:1'], timeout=20)
    if not frame.startswith(b'\xff\xd8') or not frame.endswith(b'\xff\xd9'):
        raise ValueError(f'Could not decode {path.name}')
    return 'data:image/jpeg;base64,' + base64.b64encode(frame).decode('ascii')


def photograph(folder, row):
    file = row['file']
    if not re.fullmatch(r'diagnostic-(coastgrid|routegrid)-[0-9]{2,3}-[a-z0-9]+\.png', file):
        raise ValueError(f'Unexpected frame {file}')
    if file != f'diagnostic-{row["sheet"]}-{row["code"]}.png':
        raise ValueError(f'Wrong sheet for {file}')
    # One uncropped frame at capture resolution. A JPEG thumbnail is not
    # suitable for the subpixel comparison. That uses the original PNGs.
    src = folder / file
    status = src.stat()
    if src.is_symlink() or [status.st_size, status.st_mtime_ns] != row.get('source'):
        raise ValueError(f'Rebuild sheets for {file}')
    return preview(src)


def cells(grid):
    if grid['fields'] != HEAD:
        raise ValueError('Unknown survey fields')
    mapped = {}
    for area in grid['areas'].values():
        for group in area['worlds'].values():
            for row in group['cells']:
                if len(row) != len(HEAD):
                    raise ValueError('Incomplete cell')
                if row[-1] is not None and sum(row[-1]) != row[3] + row[4]:
                    raise ValueError('Incomplete placement bins')
    for row in grid['areas']['road']['worlds']['FCHighway']['cells']:
        mapped[tuple(row[:2])] = row[2]
    return mapped


def claims(root, archive, edit):
    chapters = edit['timeline']
    if edit['film'] != archive['asterisk/open-road.mp4']['source']:
        raise ValueError('Chapter index belongs to a different film')
    for relative, record in archive.items():
        file = root / relative
        if not file.resolve().is_relative_to(root) or file.is_symlink() or file.suffix.lower() != '.mp4':
            raise ValueError(f'Unexpected media path {relative}')
        if [file.stat().st_size, file.stat().st_mtime_ns] != record.get('source'):
            raise ValueError(f'Rescan changed footage {relative}')
    at = 0.
    for start, source, offset, length, _, _ in chapters:
        if (edit['sources'].get(source + '.mp4') != archive[source + '.mp4']['source'] or
                abs(at - start) > .04 or length <= 0 or offset < 0 or
                offset + length > archive[source + '.mp4']['seconds'] + .04):
            raise ValueError(f'Unverified chapter {source}')
        at += length
    if abs(at - archive['asterisk/open-road.mp4']['seconds']) > .04:
        raise ValueError('Chapter lengths disagree with the file')
    return chapters


def thin(traces, archive):
    checked = []
    for data in traces:
        name = 'asterisk/' + data['clip']
        v = archive[name]
        if (not v.get('source') or data.get('source') != v['source']
                or abs(data['frames'] / data['fps'] - v['seconds']) > .08
                or list(data['size']) != v['size']):
            raise ValueError(f'Remeasure {name}')
        n = data['cols'] * data['rows']
        for parts in data['seconds'].values():
            if len(parts) != len(data['fields']) or any(len(part) != n for part in parts):
                raise ValueError(f'Incomplete motion grid in {name}')
        checked.append(data)
    return checked


def build(args):
    grid = read(args.grid)
    highway = cells(grid)
    archive = read(args.reels)
    selections = read(args.cards)
    route = read(args.route)
    if (args.output.parent.name != 'asterisk' or args.output.suffix != '.html'
            or args.output.is_symlink() or args.output.resolve() != args.output.absolute()):
        raise ValueError('Use a local outputs/asterisk HTML document')
    chapters = claims(args.output.parent.parent.resolve(), archive, read(args.chapters))
    sample = thin([read(path) for path in args.motion], archive)
    if not sample:
        raise ValueError('Missing measured footage')
    seen = set()
    for row in selections:
        x, y, z, yaw, pitch = row['position']
        if row['file'] in seen:
            raise ValueError('Duplicate observation')
        seen.add(row['file'])
        row['cell'] = highway[(x // CELL, y // CELL)]
        row['src'] = photograph(args.frames, row)
    if len(seen) != 3 * (9 + len(route['sections'])):
        raise ValueError('Partial field sheets')
    model = dict(areas=grid['areas'], sections=route['sections'], shots=selections, reels=archive,
                 timeline=chapters, motion=sample)
    base = Path(__file__).with_name('field_guide.html').read_text(encoding='utf8')
    if base.count('__LOCAL_EVIDENCE__') != 1:
        raise ValueError('Bad template')
    poster = preview(args.output.parent / 'open-road.mp4', at=52.8)
    report = base.replace('__LOCAL_POSTER__', poster).replace('__LOCAL_EVIDENCE__', encode(model))
    args.output.write_text(report, encoding='utf8')
    print(len(highway), 'road cells,', len(seen), 'photos in', len({r["cell"] for r in selections}),
          'camera cells,', len(archive), 'local reels,', len(sample), 'motion grids,',
          args.output.stat().st_size, 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('grid', 'reels', 'chapters', 'cards', 'route', 'frames', 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--motion', type=Path, nargs='+', required=True)
    build(parser.parse_args())
