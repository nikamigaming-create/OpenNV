"""The melded block in the VR edition with a simulated headset: what it costs there, and a film of a walk with both hands.

private_run.py starts it, vr.cmd starts that. Everything lies in a throwaway folder: the renderer comes out of the player's own archive,
and the installed VR edition is not touched. The hands and the head move by the test kit's own idea of a person (human.py).
"""
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageChops, ImageStat

import room
import rt_trial
import wire
from graphics_wire import VIEW_APART, address_space, restored
from stream_wire import WIRE_MOD, stereo                             # noqa: F401  (private_run reads the first)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person as player
from worlds.boston.person import do, here, put, settled

KIT = Path(os.environ.get('FC_VR_KIT', 'D:/code/ttwvr-seated-controls'))
sys.path.append(str(KIT / 'tests'))
OUT = Path(os.environ['FC_BOSTON_OUT'])
FILM = os.environ.get('FC_BOSTON_FILM') == '1'
HUNT = os.environ.get('FC_BOSTON_QUEST')                  # the four cells have one, a larger area has none
PLUGINS, EXTRA_MODS = ('FCBoston.esp', *(('FCBostonHunt.esp',) if HUNT else ())), ()
NAME = os.environ.get('FC_BOSTON_NAME', 'vr')
RENDERER, DISPLAY = True, rt_trial.DISPLAY
WISHES = (*rt_trial.renderer.WISHES, ('fDefaultMasterVolume', .5 if FILM else 0), ('fDefaultMusicVolume', 0), ('fMainMenuMusicVolume', 0))
launch_environment, report_worker = rt_trial.launch_environment, rt_trial.report_worker
START_SECONDS = 150
LENS = ('spectator off', 'capture layers off', 'capture size 1920 1440', 'capture lens 40 32.18', 'fov eye l -51 51 40 -40', 'fov eye r -51 51 40 -40')
EYES = 1.65                                             # metres above the floor
REST_L, REST_R = (-.24, 1.02, -.22, 14, 38, -18), (.24, 1.02, -.22, -14, 38, 18)      # hands of somebody who walks
STREET, NORTH = (24776, -12984, 540), 0                 # a straight stretch with the wrecks and the arch ahead
SUITCASE, BESIDE = (28245, -11491, 588), (28256, -11552, 580)
UNIT = 70                                               # units in a metre


def controls(root):
    """Our own controls module. Without its copy of the finished picture the headset keeps showing the first one."""
    plugins = root / 'controls/NVSE/Plugins'
    plugins.mkdir(parents=True)
    shutil.copyfile(KIT / 'build/SeatedControls.dll', plugins / 'SeatedControls.dll')
    return root / 'controls'


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': Path(os.environ['FC_BOSTON']), **({'Hunt': Path(HUNT)} if HUNT else {}), 'Controls': controls(root), **rt_trial.prepare(root)}


def say(what, **told):
    player.write(OUT / f'{NAME}.txt', what, told)


def headset(*lines):
    said = wire.headset(*lines)
    if said is not True:
        raise RuntimeError(f'The headset refused {lines}: {said}')


def face(heading):
    do(f'player.SetAngle Z {heading}', 'player.SetAngle X 0')


def memory(what):
    say(what, **address_space(int(wire.state()['process'])))


def frames(seconds=2.):
    """Pictures in a second: what the game drew, and what reached the headset."""
    a, drawn = stereo(), int(wire.state()['frame'])
    time.sleep(seconds)
    b, after = stereo(), int(wire.state()['frame'])
    return round((after - drawn) / (b[0] - a[0]), 1), round((b[1] - a[1]) / (b[0] - a[0]), 1)


def act(person, name, tail=.4):
    """Plays a performance of the head and both hands."""
    headset(person.write(wire.WIRE / f'xr/{name}.act.txt', tail))


def person(head=(0, EYES, 0, 0, -4, 0), left=REST_L, right=REST_R, seed=1):
    from human import Person
    return Person(head, left, right, seed)


def stroll(seconds, seed=1):
    """Walking and looking about: the arms swing against the steps, the eyes wander from one thing to the next."""
    p = person(seed=seed)
    step, t = .56, .2
    while t < seconds:
        for side, rest, way in (('l', REST_L, 1), ('r', REST_R, -1)):
            fore = way * (.075 if int(t / step) % 2 else -.075)
            p.reach(side, t, (rest[0], rest[1] + abs(fore) * .25, rest[2] - fore, rest[3], rest[4] + fore * 60, rest[5]), step * 1.1, lean=0.)
        t += step
    for at, angles, take in ((.9, (24, 3, 1), .7), (2.6, (-6, -9, 0), .6), (4.1, (-31, 12, -2), .8), (6.0, (3, -3, 0), .7), (7.6, (14, 20, 2), .9), (9.6, (0, -5, 0), .7)):
        if at + take < seconds:
            p.glance(at, angles, take)
    return p


def tap(target, seed=3):
    """Bends down to a thing on the ground, knocks on it twice with a finger, waits a moment, and rests the hand on it. ``target`` in metres."""
    x, y, z = target
    p = person(seed=seed)
    side = -math.degrees(math.atan2(x, -z))
    p.glance(.3, (side, -38, 0), .55)
    p.look(1.2, (x * .35, 1.08, -.27, side, -44, 2), 1.1)                     # down on one knee
    p.reach('l', 1.3, (-.22, .72, -.34, 10, 42, -20), 1.0)
    p.reach('r', 1.7, (x + .03, y + .16, z + .16, side, -28, 4), .75, arc=(.03, .05, 0))
    p.touch('r', 2.2, 5.6, 'secondary', 'stick').squeeze('r', 2.0, .75, .25)        # a pointing finger: the others are closed
    for at in (2.75, 3.15):
        p.reach('r', at, (x, y + .04, z + .10, side, -38, 4), .13, lean=.6)
        p.reach('r', at + .16, (x + .02, y + .11, z + .13, side, -30, 4), .20)
    p.glance(3.7, (side + 9, -30, 3), .45)                                       # did that sound hollow?
    p.reach('r', 4.3, (x, y + .05, z + .10, side, -40, 2), .5)
    return p


def film(name, seconds, motion):
    """One take of the right eye by the test kit's own recorder, with the game's sound."""
    import waste_film
    waste_film.WORK, waste_film.BIN = OUT.parent / 'film', OUT.parent / 'film/shots'
    waste_film.BIN.mkdir(parents=True, exist_ok=True)
    (waste_film.BIN / f'{name}.mp4').unlink(missing_ok=True)
    q = SimpleNamespace(root=KIT, session=wire.WIRE / 'xr', pid=int(wire.state()['process']), xr=headset, encoder='h264_nvenc', kbps=28000,
                        silence_ok=True, video_mode='mono')
    waste_film.shot(q, name, seconds, motion, rate=24, sound=True)
    say('take', name=name, seconds=seconds)


def measure():
    put(STREET)
    face(NORTH)
    time.sleep(5)
    memory('vr there')
    looks = []
    for k in range(8):
        face(k * 45)
        time.sleep(1)
        looks.append(frames())
    say('vr looks', drawn=[a for a, _ in looks], headset=[b for _, b in looks])
    face(NORTH)
    a = here()
    headset('stick l 0 1')
    walked = frames(8)
    headset('stick l 0 0')
    say('vr walk', drawn=walked[0], headset=walked[1], metres=round(math.dist(a, here()) / UNIT, 1))
    memory('vr after')
    put(STREET)
    seen = []
    for k in (0, 3):
        face(k * 45)
        time.sleep(1.5)
        say('picture', angle=k * 45, came=wire.eyes(OUT / f'{NAME}-{k}.png'))
        seen.append(Image.open(OUT / f'{NAME}-{k}-left.png').convert('L').resize((64, 64)))
    apart = ImageStat.Stat(ImageChops.difference(*seen)).mean[0]
    say('view apart', apart=round(apart, 1))
    if apart < VIEW_APART:
        raise RuntimeError('The headset shows the same picture in two directions. These numbers do not count.')


def takes():
    long = 11
    walk = stroll(long)
    say('acted', **{k: float(v) for k, v in walk.check(.4).items()})
    put(STREET)
    face(NORTH)
    time.sleep(3)

    def go():
        act(walk, 'stroll')
        time.sleep(.5)
        headset('stick l 0 .55')
        time.sleep(long - 2.2)
        headset('stick l 0 0')

    try:
        film('street', long, go)
        put(BESIDE)
        face(math.degrees(math.atan2(SUITCASE[0] - BESIDE[0], SUITCASE[1] - BESIDE[1])))
        time.sleep(3)
        x, y, z = here()
        far = math.hypot(SUITCASE[0] - x, SUITCASE[1] - y) / UNIT
        hand = tap((0, max(.12, (SUITCASE[2] - z) / UNIT + .1), -far))
        say('suitcase', metres=round(far, 2), above_the_floor=round((SUITCASE[2] - z) / UNIT, 2))

        def knock():
            act(hand, 'tap')
            time.sleep(5.)
            say('seen by the hand', ref=wire.script('GetCrosshairRef'))
            headset('btn a press 160')
            time.sleep(1.2)
            say('opened', menu=wire.script('GetActiveMenuMode'))

        film('suitcase', 9, knock)
    finally:
        wire.headset('act stop', 'input clear', 'spectator off')


def run(profile):
    (OUT / f'{NAME}.txt').unlink(missing_ok=True)
    root = wire.WIRE.parent
    rt_trial.settled_title(root)
    if rt_trial.TRACING:
        rt_trial.wait_for_renderer(root, root / 'renderer' / rt_trial.renderer.INI)
        log = (root / 'game/SeatedControls.log').read_text(errors='replace')
        if 'alternate DLSS output copy installed' not in log:
            raise RuntimeError('The headset would show a still picture: ' + log[-400:])
    room.enter('FCVault')
    do('SetInCharGen 0', 'set GameHour to 13', 'player.SetGhost 1', player.NO_FALLS)
    headset(*LENS, f'head pose 0 {EYES} 0 0 -4 0')
    memory('vr before')
    begun = time.monotonic()
    x, y = (int(a // 4096) for a in STREET[:2])
    wire.order('console', f'cow FCBostonBlock {x} {y}')
    settled(STREET)
    say('vr load', tracing=rt_trial.TRACING, seconds=round(time.monotonic() - begun, 2))
    put(STREET)
    time.sleep(3)
    restored(profile, int(wire.state()['process']))                   # the headset shows only the world that a save was loaded in
    do('player.SetGhost 1', player.NO_FALLS, 'set GameHour to 13')
    headset(*LENS, f'head pose 0 {EYES} 0 0 -4 0')
    measure()
    if FILM:
        takes()
    say('complete')
