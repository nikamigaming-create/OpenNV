"""Cuts a land into squares and takes a sheet of pictures of every one, so that somebody can go through all of it, piece by piece.

python grid.py swamp|city [squares, as C4, or C4.b2 for a part of one]...        while hold.py holds the game

Columns A to F run from west to east, rows 1 to 6 from south to north. A square has nine parts, a to c and 1 to 3 in the same way.
A sheet shows the square from above with north on top, from its middle to the north, east, south and west, and the ground at one's feet.
"""
import sys
import time

from PIL import Image, ImageDraw

from clip import UNIT, Camera
from game import SCRATCH, said

LANDS = {'swamp': ('HWGlades', 117.), 'city': ('HWMiami', 150.)}         # and metres from the middle to the edge
MANY, PARTS, EYES = 6, 3, 1.8
WIDE, TALL = 960, 540


def squares():
    """All of them, each beside the last: a long way in one jump leaves the ground undrawn."""
    return [f'{"ABCDEF"[column]}{row + 1}' for row in range(MANY) for column in (range(MANY) if row % 2 == 0 else reversed(range(MANY)))]


def middle(name, half):
    """Where a square or its part lies, and how wide it is."""
    whole, _, part = name.partition('.')
    wide = 2 * half / MANY
    x, y = -half + ('ABCDEF'.index(whole[0]) + .5) * wide, -half + (int(whole[1]) - .5) * wide
    if not part: return x, y, wide
    wide /= PARTS
    return x + ('abc'.index(part[0]) - 1) * wide, y + (int(part[1]) - 2) * wide, wide


def main(land, names):
    camera = Camera()
    game, one, (world, half) = camera.game, SCRATCH / 'look/one.jpg', LANDS[land]
    camera.take()
    camera.do('player.AuxVarErase "*HWEyeAt"\nplayer.AuxVarSetFlt "*HWEyeLasts" 0\nplayer.AuxVarSetFlt "_HWBeat" 8')
    if not game.move(world, 0, 0, 5 * UNIT): raise SystemExit('Never arrived')
    at = 0., 0.
    for name in names or squares():
        x, y, wide = middle(name, half)
        far = max(abs(x - at[0]), abs(y - at[1]))
        if far > 60:
            camera.eye((*at, 5), (x, y, 5), far / 14)
            time.sleep(far / 14 + 1)
            camera.do('player.AuxVarSetFlt "*HWEyeLasts" 0')
        at = x, y
        sheet = Image.new('RGB', (2 * WIDE, 3 * TALL))
        views = [(wide * 1.18, 0, 89), *((EYES, way, 3) for way in (0, 90, 180, 270)), (EYES, 45, 42)]
        for n, (z, way, down) in enumerate(views):
            for _ in range(2): camera.do(f'player.SetPosEx {x * UNIT} {y * UNIT} {z * UNIT}\nplayer.SetAngle Z {way}\nplayer.SetAngle X {down}')
            time.sleep(.6 if n == 1 else .35)                              # a quick turn leaves a blur
            sheet.paste(Image.open(game.picture(one)).resize((WIDE, TALL)), (n % 2 * WIDE, n // 2 * TALL))
        ImageDraw.Draw(sheet).text((12, 8), f'{land} {name}', fill=(255, 255, 255), font_size=30)
        sheet.save(SCRATCH / f'look/{land}-{name}.jpg', quality=88)
    one.unlink()
    said(land, f'{len(names or squares())} squares, {game.state()["fps"]} pictures a second')


if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])
