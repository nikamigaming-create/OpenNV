"""Everybody who has a part in High Water, one after the other in the morning light on the hotel's terrace: the whole person, and the face.

python portraits.py [numbers of people, from 0]...        while hold.py holds the game. The sheet is look/portraits.jpg.
"""
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path[:0] = [str(Path(__file__).parents[1])]
import company
from game import SCRATCH, said
from wild import UNIT, Wild

STAGE, MORNING = (-10.5, 26.), '000806'                                      # metres; where they stand, looking south
WHOLE, FACE = (2.6, 1.0, 1.05, 420), (.72, 1.66, 1.66, 520)                  # how far the eye is, how high, what it looks at, and how much of the picture is kept
WIDE, TALL = 330, 520


def picture(c, at, view, tall):
    far, high, towards, kept = view
    x, y, z = at
    for _ in range(2): c.do(f'player.SetPosEx {x * UNIT} {(y - far) * UNIT} {(z + high * tall) * UNIT - 118}\nplayer.SetAngle Z 0\nplayer.SetAngle X {(high - towards) * 40}')
    time.sleep(.8)
    whole = Image.open(c.game.picture(SCRATCH / 'look/one.jpg'))
    across = kept * WIDE / TALL
    return whole.crop((int(960 - across), 540 - kept, int(960 + across), 540 + kept)).resize((WIDE, TALL), Image.LANCZOS)


def main(numbers):
    c = Wild('portraits')
    c.arrive('HWMiami', STAGE[0] * UNIT, (STAGE[1] - 3) * UNIT, 160)
    c.do('player.AuxVarSetFlt "*HWEyeLasts" 0\nplayer.AuxVarErase "*HWEyeAt"\n' + c.find(MORNING, 'rMod') + 'ForceWeather rMod 1')
    people = list(company.EVERYBODY.items())
    numbers = numbers or range(len(people))
    sheet = Image.new('RGB', (WIDE * len(numbers), 2 * TALL))
    for column, n in enumerate(numbers):
        form, person = people[n]
        c.do(c.find(f'{form & 0xffffff:06X}', 'rMod') + f'let rIt := player.PlaceAtMe rMod 1 100\nrIt.SetRestrained 1\nrIt.SetAV Aggression 0\nplayer.AuxVarSetRef "*HWSits" rIt')
        time.sleep(1.5)
        c.do(f'let rIt := player.AuxVarGetRef "*HWSits"\nrIt.SetPosEx {STAGE[0] * UNIT} {STAGE[1] * UNIT} 112\nrIt.SetAngleEx 0 0 180')
        time.sleep(1.2)
        z = float(c.game.answer('let rIt := player.AuxVarGetRef "*HWSits"\nSetFunctionValue (rIt.GetPos Z)', 'ref rIt')) / UNIT
        for row, view in enumerate((WHOLE, FACE)): sheet.paste(picture(c, (*STAGE, z), view, person.face.tall), (column * WIDE, row * TALL))
        ImageDraw.Draw(sheet).text((column * WIDE + 8, 6), person.title, fill=(255, 255, 255), font_size=20)
        c.do('let rIt := player.AuxVarGetRef "*HWSits"\nrIt.Disable 0\nrIt.MarkForDelete')
        said(person.title, f'stands at {z:.2f} m')
    sheet.save(SCRATCH / 'look/portraits.jpg', quality=90)


if __name__ == '__main__': main([int(n) for n in sys.argv[1:]])
