"""Publish the 51 uncropped flat-game stills on two local inspection sheets.

Supply the completed coastgrid and routegrid logs, the private capture
directory, the built road's road.json, an output folder and a JSON index.
"""
import argparse
import io
import json
from pathlib import Path

import pymupdf
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from ..crosscountry.seaway import WAYPOINTS

INK, SMOKE, WHITE, BRASS, SLATE, MINT = map(
    HexColor, ('#0c252b', '#b0c5be', '#fffcf2', '#ffc663', '#15333a', '#8adeca'))
WIDTH, HEIGHT = 1672, 2700


def camera(log):
    result = {}
    lines = log.read_text('utf8').splitlines()
    if not lines or lines[-1] != 'ended 0':
        raise ValueError(f'Incomplete private run {log.name}')
    for row in lines:
        if row.startswith('Highway grid '):
            _, _, name, x, y, z, yaw, tilt, *_ = row.split()
            if name in result:
                raise ValueError(f'Duplicate diagnostic view {name}')
            result[name] = list(map(int, (x, y, z, yaw, tilt)))
    return result


def sheet(page, folder, log, kind, places):
    def rect(x, y, width, height, colour):
        page.setFillColor(colour)
        page.rect(x, HEIGHT-y-height, width, height, fill=1, stroke=0)

    def text(x, y, label, size=20, font='label', colour=WHITE, right=False):
        page.setFont(font, size)
        page.setFillColor(colour)
        paint = page.drawRightString if right else page.drawString
        paint(x, HEIGHT-y, label)

    views = camera(log)
    sea = kind == 'coastgrid'
    if sea:
        title, subhead = 'THE ATLANTIC', 'From Capital Pier to the Keys'
        keys = ['bow', 'sea', 'high']
        labels = ['Along the channel', 'Looking out to sea', 'Above the water']
    else:
        title, subhead = 'THE HIGHWAY', 'From Sandy Valley to the Capital'
        keys = ['0', '1', '2']
        labels = ['15% into the region', 'Halfway through', '85% looking back']
    if len(views) != len(places) * 3:
        raise ValueError(f'Incomplete survey {kind}')
    hot = MINT if sea else BRASS
    rect(0, 0, WIDTH, HEIGHT, INK)
    rect(0, 0, WIDTH, 10, hot)
    text(49, 57, 'T H E    L O N G    H A U L     /     F I E L D    P H O T O G R A P H S', 20, 'num', hot)
    text(WIDTH-50, 57, f'NEW VEGAS    /    FLAT     +     0{1 if sea else 2}  OF  02', 21, 'num', SMOKE, True)
    text(46, 163, title, 100, 'title')
    text(WIDTH-49, 121, subhead, 33, 'label', WHITE, True)
    text(WIDTH-49, 161, f'{len(views)} fixed views in the private game', 26, 'body', SMOKE, True)
    for col, label in enumerate(labels):
        text(286+col*450, 233, 'ABC'[col] + '    /    ' + label, 23, 'label', hot)
    cards = []
    for j, (key, label) in enumerate(places):
        y = 255 + j * (260 if sea else 294)
        if sea or not j % 2:
            rect(40, y, 231, 245, SLATE)
        text(56, y+45, f'{j+1:02}', 26, 'num', hot)
        for k, word in enumerate(label.split() if len(label) > 11 else [label]):
            text(56, y+107+35*k, word, 28)
        text(56, y+220, ('ROW ' if sea else 'REGION ') + str(key), 20, 'num', SMOKE)
        for col, suffix in enumerate(keys):
            code = f'{key:03}-{suffix}' if sea else f'{key:02}-{suffix}'
            file = folder / f'diagnostic-{kind}-{code}.png'
            stats, run = file.stat(), log.stat()
            if (file.is_symlink() or stats.st_mtime < run.st_ctime-5 or stats.st_mtime > run.st_mtime+5):
                raise ValueError(f'Photo and log disagree at {code}')
            page.drawImage(str(file), 286+col*450, HEIGHT-y-245, 435.56, 245)
            cards.append(dict(sheet=kind, name=label, view=labels[col], file=file.name, code=code,
                              position=views[code], source=[stats.st_size, stats.st_mtime_ns]))
    rect(50, 2610, 1573, 2, SLATE)
    text(50, 2654, 'Fixed cameras check sight lines and water coverage. Motion, collisions and mission outcomes '
                   'need separate tests.', 23, 'body', SMOKE)
    page.showPage()
    return cards


def build(args):
    for name, font in [('title', 'impact'), ('label', 'arialbd'), ('body', 'arial'), ('num', 'consolab')]:
        pdfmetrics.registerFont(TTFont(name, 'C:/Windows/Fonts/' + font + '.ttf'))
    buf = io.BytesIO()
    page = Canvas(buf, pagesize=(WIDTH, HEIGHT), pageCompression=1)
    page.setTitle('The Long Haul   /   51 field views')
    page.setAuthor('The Long Haul')
    coast = [(row, label) for label, row, _ in WAYPOINTS]
    highway = [(s['id'], s['name'].removeprefix('The ')) for s in json.loads(args.route.read_text())['sections']]
    cards = sheet(page, args.frames, args.coast, 'coastgrid', coast)
    cards.extend(sheet(page, args.frames, args.highway, 'routegrid', highway))
    page.save()
    with pymupdf.open(stream=buf.getvalue(), filetype='pdf') as pages:
        for index, name in enumerate(['atlantic', 'highway']):
            target = args.output / (name + '-grid.jpg')
            if target.resolve() != target.absolute() or args.output.name != 'asterisk':
                raise ValueError('Use the local asterisk folder')
            pages[index].get_pixmap().save(target, jpg_quality=91)
    if args.cards.suffix != '.json' or args.cards.is_symlink():
        raise ValueError('Expected a local JSON index')
    args.cards.write_text(json.dumps(cards), encoding='utf8')
    print(len(cards), 'views across the Atlantic and highway')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('coast', 'highway', 'frames', 'route', 'output', 'cards'):
        parser.add_argument('--' + key, type=Path, required=True)
    build(parser.parse_args())
