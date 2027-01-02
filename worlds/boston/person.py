"""What the trials let the player do in a private New Vegas: he holds his own forward key, and the trial turns his head where a player has the mouse."""
import json
import math
import os
import time

import private_keys
import room
import wire

FORWARD, NEAR = 0, 150                                    # the place is told four times a second: 80 units of running
# On arrival he hangs in the air until the block is there. Without this he falls to his death, and with no save the game goes back to its title.
NO_FALLS = 'setgs fJumpFallHeightMin 1000000'


def write(path, what, told):
    line = f'{what} {json.dumps(told)}'
    print('Boston', line, flush=True)
    with path.open('a') as file:
        file.write(line + '\n')


def patient(ask):
    """Another program's heavy work can make Windows refuse a file for a moment (error 1450). The question is then asked once more."""
    def asked(*args, **more):
        for wait in (.1, .4, 1, 3, 6):
            try:
                return ask(*args, **more)
            except OSError as why:
                print('Boston refused', repr(why)[:120], flush=True)
                time.sleep(wait)
        return ask(*args, **more)
    return asked


wire.order, wire.state = patient(wire.order), patient(wire.state)
private_keys.set_key = patient(private_keys.set_key)


def do(*lines):
    if room.do(*lines) != '1':
        raise RuntimeError(f'Refused: {lines}')


def here():
    now = wire.state()
    return [float(now.get(k, 'nan')) for k in 'xyz']


def settled(near=None, seconds=120):
    """Waits until the game shows the place: nothing loads, no menu, and three heartbeats one after the other. Says how long that took."""
    begun, steady = time.monotonic(), 0
    while time.monotonic() - begun < seconds:
        now = wire.state()
        good = wire.alive() and now.get('loading') == '0' and now.get('any_menu') == '0' and (near is None or math.dist(here()[:2], near[:2]) < 6000)
        steady = steady + 1 if good else 0
        if steady >= 3:
            taken = time.monotonic() - begun
            playing()
            return taken
        time.sleep(.05)
    raise RuntimeError(f'Not there after {seconds} s: {now}')


def playing():
    """Says so at once if the game has gone back to its title. It would answer on, with the last place it knew."""
    if wire.script('MenuMode 1013') in ('1', '1.0'):
        raise RuntimeError('The game is back at its title')


def put(place):
    do(f'player.SetPos X {place[0]}', f'player.SetPos Y {place[1]}', f'player.SetPos Z {place[2] + 12}')


def toward(at, aim):
    return math.degrees(math.atan2(aim[0] - at[0], aim[1] - at[1])) % 360


def follow(way, near=NEAR, helped=True):
    """Holds the forward key along the way. Whoever comes no nearer for four seconds is stuck, and that is an answer too: where it was.
    ``helped``: he is then put on the next point. Otherwise that is the end."""
    after, moved, stuck, best = 0, time.monotonic(), [], 1e9
    private_keys.set_key(private_keys.binding(FORWARD))
    try:
        while after < len(way):
            at = here()
            while after < len(way) and math.dist(at[:2], way[after][:2]) < near:
                after += 1
            if after == len(way):
                break
            aim = way[after]
            do(f'player.SetAngle Z {toward(at, aim):.2f}')
            left = len(way) - after + math.dist(at[:2], aim[:2]) / 1e4
            if left < best - .003:                       # nearer to the end than ever before: walking in circles does not count
                best, moved = left, time.monotonic()
            elif time.monotonic() - moved > 4:
                playing()
                stuck.append([round(a) for a in at])
                if not helped or len(stuck) > 5:
                    raise RuntimeError(f'Stuck at {stuck}')
                put(aim)
                moved = time.monotonic()
            time.sleep(.05)
    finally:
        private_keys.set_key(0)
    return stuck


def asked_about(play, folder, minutes=5):
    """Plays. With FC_BOSTON_ASK a failed game stays open for questions: one script in ask.txt at a time, its answer in told.txt.
    `picture <name>` takes one, and `end` stops."""
    try:
        return play()
    except Exception as why:
        print('Boston failed', why, flush=True)
        if not os.environ.get('FC_BOSTON_ASK'):
            raise
        asked, end = folder / 'ask.txt', time.monotonic() + 60 * minutes
        asked.unlink(missing_ok=True)
        (folder / 'told.txt').write_text(f'open for questions: {why}')            # the log comes only at the end
        while time.monotonic() < end:
            time.sleep(.1)
            if asked.exists():
                text = asked.read_text()
                asked.unlink()
                if text.strip() == 'end':
                    break
                word, _, name = text.strip().partition(' ')
                said = wire.sight(folder / f'{name}.png') if word == 'picture' else wire.script(text)
                (folder / 'told.txt').write_text(str(said))
        raise
