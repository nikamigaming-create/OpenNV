"""Does the skin hold when an animal dies? Films it from close by, one death after the other, and measures how far its bones are pulled apart.

python deaths.py [gecko|gator|pelican|flamingo]...        while hold.py holds the game. The sheet is clip/deaths.jpg: a row for each death, its moments from left to right.
"""
import importlib
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

OURS = Path(__file__).parents[1]
sys.path[:0] = [str(OURS)]
from clip import HERE
from squad_orders import WORLD_MOD
from water_world import GECKO
from game import said
from play import Player
from wild import UNIT, Wild

PLACE, FLOOR = (-12.5, 27.), 105.
# The gecko is the game's own: whatever it does not do is the fault of the trial.
ANIMALS = {'gecko': ('', ''), 'gator': ('000940', '000908'), 'pelican': ('000910', '00091C'), 'flamingo': ('000920', '000921')}       # and what it does when it dies in the middle of it
SECONDS, MOMENTS = 4., 8
# What happens to it. rIt: the animal. rMod: a movement of its own.
WAYS = {'killed where it stands': 'rIt.Kill player', 'hit hard': 'rIt.Kill player\nrIt.PushActorAway rIt 12', 'killed in a movement': 'rIt.Kill player'}


def solid(animal):
    """The bones of an animal that something can hit, each with the one it hangs on."""
    if animal == 'gecko': return [('Bip01 Neck1', 'Bip01 Spine4'), ('Bip01 Head', 'Bip01 Neck1'), ('Bip01 L Calf', 'Bip01 L Thigh'), ('Bip01 L UpperArm', 'Bip01 Spine4')]
    sys.path.insert(0, str(OURS / 'animals' / animal))
    for name in ('move', 'shape', 'extras'): sys.modules.pop(name, None)
    bones = {b.name: b for b in importlib.import_module('move').bones() if b.to}
    sys.path.pop(0)
    return [(b.name, b.parent) for b in bones.values() if b.parent in bones]


FIND = 'let rIt := player.AuxVarGetRef "*HWDies"\n'
DECLARED = 'ref rMod\nref rIt\nfloat fX\nfloat fY\nfloat fZ\nfloat fA\narray_var aA\narray_var aB\nstring_var sAll'


def apart(game, links):
    """The length of each link now, in units."""
    lines = ''.join(f'''let aA := rIt.GetNifBlockTranslation "{one}" 1 0
let aB := rIt.GetNifBlockTranslation "{other}" 1 0
let fX := aA[0] - aB[0]
let fY := aA[1] - aB[1]
let fZ := aA[2] - aB[2]
let fA := sqrt (fX * fX + fY * fY + fZ * fZ)
let sAll := sAll + $fA + " "
''' for one, other in links)
    return [float(v) for v in game.answer(FIND + 'let sAll := ""\n' + lines + 'SetFunctionValue sAll', DECLARED).split()]


def high(game):
    """How high its head is, in units over the terrace."""
    return float(game.answer(FIND + 'let aA := rIt.GetNifBlockTranslation "Bip01 Head" 1 0\nlet fZ := aA[2]\nSetFunctionValue fZ', DECLARED)) - FLOOR


def main(animals):
    c = Wild('deaths')
    game, do = c.game, lambda lines: c.game.run(FIND + lines, DECLARED)
    # An ordinary player stands there and looks. The flying camera has no collisions, and without them the game lets nobody fall, not
    # even its own gecko: a dead body stops half way, and its skin is pulled long.
    c.do('player.AuxVarSetFlt "_HWBeat" 8')
    said('there', game.move('HWMiami', (PLACE[0] - 4.2) * UNIT, (PLACE[1] - 1.5) * UNIT, 120))
    c.do('player.AuxVarSetFlt "_HWBeat" 8\nSetNumericGameSetting fVanityModeAutoDelay 1000000')
    Player(game).look(70, 22)
    do(c.find('000806', 'rMod') + 'ForceWeather rMod 1')
    x, y = (v * UNIT for v in PLACE)
    rows = []
    for animal in animals:
        form, movement = ANIMALS[animal]
        links = solid(animal)
        for name, act in WAYS.items():
            game.awake()
            do((c.find(form, 'rMod') if form else f'let rMod := GetFormFromMod "{WORLD_MOD}" "{GECKO & 0xffffff:06X}"\n') + 'let rIt := player.PlaceAtMe rMod 1 200\nplayer.AuxVarSetRef "*HWDies" rIt\nrIt.SetAV Aggression 0\nrIt.SetRestrained 1')
            time.sleep(2)
            do(f'rIt.SetPosEx {x} {y} 106\nrIt.SetAngleEx 0 0 0')
            time.sleep(1.2)
            rest = apart(game, links)
            do('rIt.SetRestrained 0')
            time.sleep(.5)
            if 'movement' in name and movement:
                do(c.find(movement, 'rMod') + 'rIt.PlayIdleEx rMod')
                time.sleep(1.2)
            before = high(game)
            c.film('deaths', SECONDS)
            do(act)
            time.sleep(.3)
            most, end = [1.] * len(links), time.time() + SECONDS
            while time.time() < end:
                now = [a / r for a, r in zip(apart(game, links), rest)]
                most = [max(a, b) for a, b in zip(most, now)]
            c.taped()
            worst = max(range(len(links)), key=most.__getitem__)
            said(f'{animal}, {name}', f'head {before:.0f} units high, then {high(game):.0f}; longest link {links[worst][0]}: {most[worst]:.2f} times its length, at the end {max(now):.2f}; over 1.1 were {sum(v > 1.1 for v in most)} of {len(links)}')
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(HERE / 'deaths.mp4'), '-vf', f'fps={MOMENTS / SECONDS:.3f},scale=480:-1,crop=360:270,tile={MOMENTS}x1', '-frames:v', '1', str(HERE / 'row.jpg')])
            row = Image.open(HERE / 'row.jpg')
            ImageDraw.Draw(row).text((8, 6), f'{animal}, {name}', fill=(255, 255, 255), font_size=22)
            rows.append(row.copy())
            do('rIt.Disable 0\nrIt.MarkForDelete')
    sheet = Image.new('RGB', (rows[0].width, sum(row.height for row in rows)))
    for n, row in enumerate(rows): sheet.paste(row, (0, n * row.height))
    sheet.save(HERE / 'deaths.jpg', quality=88)
    for name in ('row.jpg', 'deaths.mp4'): (HERE / name).unlink(missing_ok=True)


if __name__ == '__main__': main(sys.argv[1:] or ANIMALS)
