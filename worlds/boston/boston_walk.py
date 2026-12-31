"""Walks one version of the Boston block in a private New Vegas and measures it. private_run.py starts it.

FC_BOSTON names the folder of the baked version, FC_BOSTON_ROUTE the way, FC_BOSTON_DRAWS the built draw counter, FC_BOSTON_OUT a folder for
the numbers and a few pictures. The walker's own forward key moves him. The test only turns his head, where a player has the mouse.
"""
import json
import math
import os
from pathlib import Path
import sys
import time

import psutil

import private_keys
import room
import wire
from graphics_wire import address_space, video_memory
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston.meter import Meter, summary

BUILD = Path(os.environ['FC_BOSTON'])
ROUTE = json.loads(Path(os.environ['FC_BOSTON_ROUTE']).read_text())
OUT = Path(os.environ['FC_BOSTON_OUT'])
BOARD = f'OpenNVDraws{os.getpid()}'
PLUGINS = ('FCBoston.esp',)
EXTRA_MODS = ()
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0), ('iPresentInterval', 0), ('iMultiSample', 4), ('iMaxAnisotropy', 16))
WORLD = 'FCBostonBlock'
FORWARD, NEAR = 0, 150                                    # the place is told four times a second: 80 units of running
LOOKS = 8                                                            # ways to look from each place that is measured standing still
REFERENCE = (('Goodsprings', 'cow WastelandNV -18 0'), ('Freeside', 'coc FreesideNorthGate'), ('The Strip', 'coc TheStripWorldNew01'))


def prepare(root):
    os.environ['OPENNV_DRAWS'] = BOARD
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': BUILD, 'Draws': Path(os.environ['FC_BOSTON_DRAWS']), 'Test keyboard': private_keys.adapter()}


def patient(ask):
    """Another program's heavy work can make Windows refuse a file for a moment (error 1450). The question is then asked once more."""
    def asked(*args, **more):
        for wait in (.1, .4, 1, 3, 6):
            try:
                return ask(*args, **more)
            except OSError as why:
                say('refused', error=repr(why)[:120])
                time.sleep(wait)
        return ask(*args, **more)
    return asked


wire.order, wire.state = patient(wire.order), patient(wire.state)
private_keys.set_key = patient(private_keys.set_key)


def say(what, **told):
    line = f'{what} {json.dumps(told)}'
    print('Boston', line, flush=True)
    with (OUT / f'{BUILD.name}.txt').open('a') as file:
        file.write(line + '\n')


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
            return time.monotonic() - begun
        time.sleep(.05)
    raise RuntimeError(f'Not there after {seconds} s: {now}')


def memory(what):
    space = address_space(int(wire.state()['process']))
    say(what, video_mb=video_memory(), **{k: v for k, v in space.items()})


def put(place):
    do(f'player.SetPos X {place[0]}', f'player.SetPos Y {place[1]}', f'player.SetPos Z {place[2] + 12}')


def looks(meter, name, picture=None):
    """Stands still and looks round: how much a view costs, without anything being loaded."""
    rows = []
    for k in range(LOOKS):
        do(f'player.SetAngle Z {k * 360 / LOOKS}', 'player.SetAngle X -4')
        time.sleep(.5)
        meter.start()
        time.sleep(1)
        rows.append(summary(meter.stop()))
        if picture is not None and k in picture:
            wire.sight(OUT / f'{name}-{k}.png')
    say('looks', name=name, cpu=psutil.cpu_percent(), median=[r['median'] for r in rows], draws=[r['draws'] for r in rows], triangles=[r['triangles'] for r in rows])
    return rows


def walk(meter, way):
    """Holds the forward key along the way. Whoever stands still for four seconds is stuck, and that is an answer too."""
    put(way[0])
    time.sleep(2)
    after, moved, stuck, best = 1, time.monotonic(), [], 1e9
    meter.start()
    psutil.cpu_percent()
    begun = time.monotonic()
    private_keys.set_key(private_keys.binding(FORWARD))
    try:
        while after < len(way):
            at = here()
            while after < len(way) and math.dist(at[:2], way[after][:2]) < NEAR:
                after += 1
            if after == len(way):
                break
            aim = way[after]
            do(f'player.SetAngle Z {math.degrees(math.atan2(aim[0] - at[0], aim[1] - at[1])) % 360:.2f}')
            left = len(way) - after + math.dist(at[:2], aim[:2]) / 1e4
            if left < best - .003:                                   # nearer to the end than ever before: walking in circles does not count
                best, moved = left, time.monotonic()
            elif time.monotonic() - moved > 4:
                stuck.append([round(a) for a in at])
                put(aim)
                moved = time.monotonic()
            if len(stuck) > 5:
                raise RuntimeError(f'Stuck at {stuck}')
            time.sleep(.05)
    finally:
        private_keys.set_key(0)
    return dict(walked_s=round(time.monotonic() - begun, 1), stuck=stuck, cpu=psutil.cpu_percent(), free_mb=psutil.virtual_memory().available >> 20, **summary(meter.stop()))


def run(profile):
    meter = Meter(BOARD)
    room.enter('FCVault')
    do('SetInCharGen 0', 'ToggleFirstPerson 1', 'set GameHour to 13', 'player.SetGhost 1')
    memory('memory before')
    begun = time.monotonic()
    x, y = (int(a // 4096) for a in ROUTE[0][:2])
    wire.order('console', f'cow {WORLD} {x} {y}')
    settled(ROUTE[0])
    say('load', kind=BUILD.name, seconds=round(time.monotonic() - begun, 2))
    put(ROUTE[0])
    time.sleep(4)
    memory('memory there')
    say('walk', kind=BUILD.name, lap='first', **walk(meter, ROUTE))
    say('walk', kind=BUILD.name, lap='back', **walk(meter, ROUTE[::-1]))
    memory('memory after')
    for k in range(4):
        place = ROUTE[(len(ROUTE) - 1) * k // 3]
        put(place)
        time.sleep(1.5)
        looks(meter, f'{BUILD.name}-{k}', (0, 3, 6))
    if os.environ.get('FC_BOSTON_REFERENCE') == '1':
        for name, line in REFERENCE:
            wire.order('console', line)
            time.sleep(3)
            settled()
            room.quiet()
            time.sleep(4)
            looks(meter, name, (0,))
    say('complete', kind=BUILD.name)
