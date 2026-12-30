"""Plays a scene in the running New Vegas and takes a picture of it twice a second.

    bash local/bench/lane.sh 2 4 python -B -u worlds/cast/trial.py <scene> <finished Data folder> <our Data folder> <pictures> [skip]

Start it from a terminal. With ``skip`` a key is pressed after a few seconds, and only the end counts.
"""
import importlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'worlds/tests')]
import meet_old_worlds as meeting
from worlds.cast import scene as playing
from worlds.cast.see import Sitting

TICK, SKIPS_AFTER, SPACE = .5, 6, 57
PART = 'player.AuxVarGetFlt "*FCCast{}"'


def told(game, what):
    return game.ask(PART.format(what))


def ended(game, scene):
    """Whether the player has everything back, and how far they stand from where the story goes on."""
    place = scene.PLACES[-1]
    x, y, _ = place.around(*place.stand)
    away = [round(game.number(f'player.GetPos {axis}') - goal) for axis, goal in (('X', x), ('Y', y), ('Z', place.middle[2]))]
    before = game.number('player.GetPos Y')
    game.press(meeting.FORWARD, 1)
    print('ends', game.state().get('cell'), 'off by', away, 'walks', round(abs(game.number('player.GetPos Y') - before)), flush=True)


def main(name, land, ours, pictures, *more):
    scene, land, pictures = importlib.import_module(f'worlds.cast.{name}'), Path(land).resolve(), Path(pictures)
    with Sitting(land, Path(ours).resolve(), playing.PLUGIN) as game:
        game.begin()
        game.run('RunBatchScript "Data/NVSE/plugins/scripts/ln_CastScene.txt"')
        game.answer('let rCall := CompileScript "FCCast/Change.txt"\nCall rCall 1', 'ref rCall')
        started, length = time.time(), sum(place.seconds for place in scene.PLACES) + 25
        while time.time() - started < length and told(game, 'Place') != '0':
            at = f'{told(game, "Place")}-{float(told(game, "Time")):05.1f}'
            game.picture(pictures/f'{at}.jpg')
            if more and time.time() - started > SKIPS_AFTER:
                game.press(SPACE)
            time.sleep(TICK)
        print('worn', told(game, 'Worn'), 'took', round(time.time() - started, 1), flush=True)
        game.picture(pictures/'end.jpg')
        ended(game, scene)
        faults = meeting.WIRE/'faults.txt'
        print('faults:', faults.read_text() if faults.exists() else 'none', flush=True)
    (meeting.flat.GAME/meeting.HELD).unlink(missing_ok=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
