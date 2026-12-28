"""Looks all round from many places of both lands, for gaps and edges: eight directions from one place on one sheet.

python around.py [names of places]        while hold.py holds the game
"""
import sys
import time

from PIL import Image

from clip import UNIT, Camera
from game import SCRATCH, said

# Places in metres. The corners are as far out as the cells go.
PLACES = {'swamp-high': ('HWGlades', 4, -8, 14), 'swamp-low': ('HWGlades', 4, -10, 1.8), 'swamp-north-west': ('HWGlades', -100, 100, 4), 'swamp-south-east': ('HWGlades', 100, -100, 4),
          'city-high': ('HWMiami', 0, 0, 12), 'city-low': ('HWMiami', 2, -20, 2), 'city-north-west': ('HWMiami', -150, 150, 4), 'city-south-east': ('HWMiami', 150, -150, 4)}
ON_FOOT = {'swamp-north-west': 10, 'city-south-east': 14}                # seconds that the way takes
WIDE, TALL = 960, 540


def main(names=PLACES):
    camera = Camera()
    game, picture = camera.game, SCRATCH / 'look/direction.jpg'
    camera.take()
    camera.do('player.AuxVarErase "*HWEyeAt"\nplayer.AuxVarSetFlt "*HWEyeLasts" 0\nplayer.AuxVarSetFlt "*HWBeat" 8')       # the story keeps still
    for name in names:
        world, *at = PLACES[name]
        x, y, z = (v * UNIT for v in at)
        if name in ON_FOOT:                                                # as a player comes there: all the way from the middle
            if not game.move(world, 0, 0, 5 * UNIT): raise SystemExit(f'Never arrived: {name}')
            camera.eye((0, 0, 5), at, ON_FOOT[name])
            time.sleep(ON_FOOT[name] + 1)
            camera.do('player.AuxVarSetFlt "*HWEyeLasts" 0')
        elif not game.move(world, x, y, z): raise SystemExit(f'Never arrived: {name}')
        game.run('CloseAllMenus')
        time.sleep(1)
        sheet = Image.new('RGB', (2 * WIDE, 4 * TALL))
        for n in range(8):
            camera.do(f'player.SetPosEx {x} {y} {z}\nplayer.SetAngle Z {n * 45}\nplayer.SetAngle X {8 if at[2] > 8 else 2}')
            time.sleep(.3)
            sheet.paste(Image.open(game.picture(picture)).resize((WIDE, TALL)), (n % 2 * WIDE, n // 2 * TALL))
        sheet.save(picture.with_name(f'around-{name}.jpg'), quality=88)
        said(name, f'{game.state()["fps"]} pictures a second')
    picture.unlink()


if __name__ == '__main__': main(sys.argv[1:] or PLACES)
