"""Load a finished Fallout Tactics mission in the flat game, stand at several places in it and take a picture of each.

    python worlds/tests/walk-tactics-land.py D:/.../built-tactics --mission 2
    python worlds/tests/walk-tactics-land.py clean

Uses the private game of ``flat_game``: a folder of links, a profile and saves of its own, no key press and no focus.
"""
import argparse
import json
import sys
import threading
import time
from pathlib import Path

import flat_game as flat
from flat_game import HERE, REPORT, TICKS
from worlds.tactics.build import PLUGIN, TITLE
from worlds.tactics.play import FOLDER

JOURNEY = 24                              # steps, half a second each, that a new place gets to load and settle
SETTLE = 6
EVERY = 15                                # seconds between two pictures of a game that says nothing
VIEWS = {                                 # title, east, north, the way one looks, and how far down
  'mission01': (
    ('the bridge over the gorge', -3500, -3150, 88, 14),
    ('the town', 2300, -2300, 45, 8),
    ('the village', -3600, 2500, 60, 5),
    ('the south edge, looking out', 3200, -5600, 180, 0),
    ('the west edge, looking back', -7600, -2600, 80, 2),
  ),
  'mission02': (
    ('the crossroads', -1300, 560, 85, 4),
    ('the raiders\' yard', 1500, -2500, 300, 5),
    ('the dry river, looking at the town', -5600, 700, 80, 3),
    ('the north road, looking in', -2000, 6900, 175, 5),
    ('the south edge, looking out', -1800, -6300, 180, 0),
  ),
  'mission03': (
    ('the west gate', -3400, 200, 80, 3),
    ('the middle of the camp', 1100, 1500, 60, 4),
    ('the cliff in the east', 5000, 3200, 80, 0),
    ('the ruins in the south', 400, -3600, 20, 3),
    ('the south road, looking out', -5800, -7800, 185, 0),
  ),
}

SAY = f'''int fcNumber
int fcIn
int fcPeople
int fcBeasts
int fcThings
int fcWalking
int fcFighting
ref fcWho
float fcX
float fcY
float fcZ
begin function {{fcNumber}}
    let fcIn := player.GetInWorldspace WORLD
    let fcPeople := GetNumRefs 42 2
    let fcBeasts := GetNumRefs 43 2
    let fcThings := GetNumRefs 32 2
    let fcWho := GetFirstRef 42 2
    while eval IsReference fcWho
        if eval fcWho.IsMoving
            let fcWalking += 1
        endif
        if eval fcWho.IsInCombat
            let fcFighting += 1
        endif
        let fcWho := GetNextRef
    loop
    let fcX := player.GetPos X
    let fcY := player.GetPos Y
    let fcZ := player.GetPos Z
    WriteStringToFile "{REPORT}" 1 "%.0f in %.0f people %.0f walking %.0f fighting %.0f beasts %.0f things %.0f at %.0f %.0f %.0f" fcNumber fcIn fcPeople fcWalking fcFighting fcBeasts fcThings fcX fcY fcZ
end
'''


def watch(folder, over):
    """A picture every so many seconds, whether the game says anything or not, and whether its window still answers."""
    number = 0
    while not over.wait(EVERY):
        number += 1
        print(f'  {time.strftime("%H:%M:%S")} picture {number}:', 'taken' if flat.picture(folder / f'at-{number}.png') else 'the window does not answer', flush=True)


def steps(world, start, views):
    """Everything the game does, one line of report for each view."""
    say = lambda number: f'Call (CompileScript "{HERE}/Say.txt") {number}'
    at, rows = 2, []

    def do(wait, *lines):
        nonlocal at
        rows.append((at, *lines))
        at += wait
    do(1, 'player.SetActorValue Health 90000', f'set {world}State to 2', f'WriteStringToFile "{REPORT}" 1 "on the way"')
    do(JOURNEY, flat.travel(world, *start))
    do(4, f'Call (CompileScript "{FOLDER}/{world}Told2.txt") 0')            # the squad comes along, without the boxes that lead up to it
    do(SETTLE, say(0))
    for number, (_, east, north, yaw, down) in enumerate(views, 1):
        do(JOURNEY, flat.travel(world, east, north, 260), f'player.SetAngle Z {yaw}', f'player.SetAngle X {down}')
        do(SETTLE, say(number))
    do(1, flat.stop('Look'), f'WriteStringToFile "{REPORT}" 1 "{flat.DONE}"')
    return rows


def main():
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('built', type=Path)
    ask.add_argument('--minutes', type=float, default=5)
    ask.add_argument('--mission', type=int, default=1, help='which one of those in the build, from 1')
    ask = ask.parse_args()
    place, shots = json.loads((ask.built / 'built.json').read_text())[ask.mission - 1], ask.built / 'shots'
    views = VIEWS[place['mission']]
    shots.mkdir(exist_ok=True)
    titles = [f"the start in {place['title']}", *(title for title, *_ in views)]

    def told(line, number):
        if not line[0].isdigit(): return print(' ', line, flush=True)
        print(f'  {titles[int(line.split()[0])]}: {line}', flush=True)
        flat.picture(shots / f'{line.split()[0]}.png')
    over = threading.Event()
    try:
        begin, starts = flat.beginning('Look', TICKS)
        functions = {'Look': flat.timed('Look', steps(place['world'], place['start']['at'], views), quiet=0), 'Say': SAY.replace('WORLD', place['world']), **begin}
        flat.organizer('new-vegas', {TITLE: ask.built / 'Data'}, [PLUGIN], functions, starts)
        threading.Thread(target=watch, args=(shots, over), daemon=True).start()
        said = flat.play('new-vegas', ask.minutes, told)
    finally:
        over.set()
        flat.clean()
    seen = [line for line in said if line[0].isdigit()]
    print('views reached:', len(seen), 'of', len(titles))
    return len(seen) == len(titles) and all(' in 1 ' in line for line in seen)


if __name__ == '__main__':
    if sys.argv[1:2] == ['clean']: sys.exit(flat.clean())
    sys.exit(0 if main() else 1)
