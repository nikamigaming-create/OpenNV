"""The melded block in the VR edition with a simulated headset: what it costs there, and a film of a walk with both hands.

private_run.py starts it, vr.cmd starts that. Everything lies in a throwaway folder: the renderer comes out of the player's own archive,
and the installed VR edition is not touched. The hands and the head move by the test kit's own idea of a person (human.py).
"""
import json
import math
import os
import shutil
import subprocess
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
from worlds.boston.block import LIFT
from worlds.boston.person import do, here, put, settled

KIT = Path(os.environ.get('FC_VR_KIT', 'D:/code/ttwvr-seated-controls'))
sys.path.append(str(KIT / 'tests'))
OUT = Path(os.environ['FC_BOSTON_OUT'])
FILM = os.environ.get('FC_BOSTON_FILM', '').split()                # which takes
QUICK = bool(FILM) and FILM[0] == 'quick'                 # films only, without the measurements
FILM = FILM[QUICK:]
HUNT = os.environ.get('FC_BOSTON_QUEST')                  # the four cells have one, a larger area has none
FOLK = os.environ.get('FC_BOSTON_FOLK')                  # people.py's folder
PLUGINS, EXTRA_MODS = ('FCBoston.esp', *(('FCBostonHunt.esp',) if HUNT else ()), *(('FCBostonFolk.esp',) if FOLK else ())), ()
NAME = os.environ.get('FC_BOSTON_NAME', 'vr')
RENDERER, DISPLAY = True, rt_trial.DISPLAY
WISHES = (*rt_trial.renderer.WISHES, ('fDefaultMasterVolume', .5 if FILM else 0), ('fDefaultMusicVolume', 0), ('fMainMenuMusicVolume', 0))
launch_environment, report_worker = rt_trial.launch_environment, rt_trial.report_worker
START_SECONDS = 150
LENS = ('spectator off', 'capture layers off', 'capture size 1920 1440', 'capture lens 40 32.18', 'fov eye l -51 51 40 -40', 'fov eye r -51 51 40 -40')
EYES = 1.65                                             # metres above the floor
REST_L, REST_R = (-.20, 1.27, -.41, 10, 30, -14), (.20, 1.27, -.41, -10, 30, 14)      # hands of somebody who walks, high enough to be seen
STREET, ALONG = (31264, -11296, LIFT + 495), 165              # 39 clear metres down the middle of the block, past the truck
SQUARE, TO_FIRE = (31650, -13420, LIFT + 580), 339             # four metres from the fire, and towards it
READY = 2.7                                             # he looks at his hands first, then he walks
MACHINE, BEFORE = (27008, -13590, LIFT + 507), (27008, -13800, LIFT + 505)     # the front of the cigarette machine at the street, and three metres before it
ARM = 72                                                # so far from its front he lets go of the stick, and comes to rest an arm's length away
UNIT = 70                                               # units in a metre


def controls(root):
    """Our own controls module. Without its copy of the finished picture the headset keeps showing the first one."""
    plugins = root / 'controls/NVSE/Plugins'
    plugins.mkdir(parents=True)
    shutil.copyfile(KIT / 'build/SeatedControls.dll', plugins / 'SeatedControls.dll')
    return root / 'controls'


BEGUN = time.time()


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': Path(os.environ['FC_BOSTON']), **({'Hunt': Path(HUNT)} if HUNT else {}), **({'Folk': Path(FOLK)} if FOLK else {}), 'Controls': controls(root), **rt_trial.prepare(root)}


def report_worker(_):
    """The headset's simulator outlives the game, and its room grew to 38 GB in four hours. Only one that began with this run is stopped.
    private_run.py calls this at the end, also after a failure, just before it closes the game."""
    names = "Name='MetaXRSimulator.exe' or Name='synth_env_server.exe'"
    since = f"([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds() -ge {int(BEGUN)}"
    subprocess.run(['powershell', '-NoProfile', '-Command', f'Get-CimInstance Win32_Process -Filter "{names}" | Where-Object {{ {since} }} | '
                    'ForEach-Object { Stop-Process -Id $_.ProcessId -Force }'], timeout=60, check=False)


def say(what, **told):
    player.write(OUT / f'{NAME}.txt', what, told)


def headset(*lines):
    said = wire.headset(*lines)
    if said is not True:
        raise RuntimeError(f'The headset refused {lines}: {said}')


def face(heading):
    """Turns him with the right stick, as a player does. The game does not turn a player who wears a headset."""
    for _ in range(12):
        off = (heading - float(wire.script('player.GetAngle Z')) + 180) % 360 - 180
        if abs(off) < 4:
            return
        headset(f'stick r {math.copysign(1, off):.0f} 0')
        time.sleep(max(.046, (abs(off) - 3) / 120))
        headset('stick r 0 0')
        time.sleep(.4)
    say('turn', wanted=heading, left=round(off, 1))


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
    for side, way in (('l', -1), ('r', 1)):                                      # his own two hands, one side and then the other
        p.reach(side, .35, (way * .14, 1.40, -.40, -way * 12, 34, way * 30), .7)
        p.reach(side, 1.25, (way * .15, 1.41, -.39, -way * 16, 30, way * 118), .6)
    p.glance(.3, (0, -26, 0), .5)
    p.glance(2.0, (0, -4, 0), .5)
    step, t = .56, 2.1
    while t < seconds:
        for side, rest, way in (('l', REST_L, 1), ('r', REST_R, -1)):
            fore = way * (.075 if int(t / step) % 2 else -.075)
            p.reach(side, t, (rest[0], rest[1] + abs(fore) * .25, rest[2] - fore, rest[3], rest[4] + fore * 60, rest[5]), step * 1.1, lean=0.)
        t += step
    for at, angles, take in ((3.6, (24, 3, 1), .7), (5.2, (-6, -9, 0), .6), (6.7, (-31, 12, -2), .8), (8.6, (3, -3, 0), .7), (10.2, (14, 20, 2), .9), (12.2, (0, -5, 0), .7)):
        if at + take < seconds:
            p.glance(at, angles, take)
    return p


def approach(seconds, seed=5):
    """The last steps up to something that caught his eye."""
    p = person(seed=seed)
    step, t = .58, .15
    while t < seconds - .5:
        for side, rest, way in (('l', REST_L, 1), ('r', REST_R, -1)):
            fore = way * (.06 if int(t / step) % 2 else -.06)
            p.reach(side, t, (rest[0], rest[1] + abs(fore) * .25, rest[2] - fore, rest[3], rest[4] + fore * 60, rest[5]), step * 1.1, lean=0.)
        t += step
    return p.glance(.6, (7, -9, 1), .7).glance(1.9, (-4, -14, 0), .8)


def knock(target, seed=3):
    """He looks down at it, taps on it twice with a finger, listens, taps once more, and lays his flat hand on it. ``target`` in metres."""
    x, y, z = target
    p = person(seed=seed)
    p.glance(.2, (2, -16, 0), .6)                                                # looks it up and down first
    p.glance(1.1, (3, -33, 1), .7)
    p.reach('r', 1.4, (x + .04, y + .06, z + .12, -4, 4, 20), .8, arc=(.03, .03, 0))
    p.touch('r', 1.5, 5.6, 'secondary', 'stick').squeeze('r', 1.5, .75, .25)     # a pointing finger: the others are closed
    for at in (2.5, 3.0, 4.6):
        p.reach('r', at, (x, y, z, -3, 1, 14), .16, lean=.5)
        p.reach('r', at + .2, (x + .02, y + .05, z + .10, -4, 5, 18), .24)
    p.glance(3.6, (-7, -27, 6), .5)                                              # did that sound hollow?
    p.glance(4.4, (3, -33, 1), .4)
    p.squeeze('r', 5.4, 0, .3)
    p.reach('r', 5.5, (x + .02, y + .02, z - .02, -6, 42, 6), .6)                # the flat hand stays on it
    return p.glance(5.8, (1, -31, 0), .5)


def wrist(seed=7):
    """He lifts his left wrist to his face and reads TTWVR's Wrist-Boy. Then he taps the left trigger: the whole Pip-Boy opens on his map."""
    p = person(seed=seed)
    p.glance(.4, (6, -27, 0), .7)
    p.reach('l', .5, (.13, EYES - .07, -.37, -138, 20, -167), 1.0, arc=(0, .02, 0))
    p.glance(2.2, (9, -24, 2), .5)
    p.pull('l', 4.0, .99, .05).pull('l', 4.3, 0, .05)
    p.glance(5.6, (4, -25, -1), .6, (0, 0, -.04))                                # where am I?
    p.glance(7.6, (8, -21, 1), .7)
    p.pull('l', 9.8, .99, .05).pull('l', 10.1, 0, .05)
    p.reach('l', 11.4, REST_L, .9)
    return p.glance(11.5, (0, -5, 0), .7)


def film(name, seconds, motion, sound=True):
    """One take of the right eye by the test kit's own recorder, with the game's sound where it makes any."""
    import waste_film
    waste_film.WORK, waste_film.BIN = OUT.parent / 'film', OUT.parent / 'film/shots'
    waste_film.BIN.mkdir(parents=True, exist_ok=True)
    (waste_film.BIN / f'{name}.mp4').unlink(missing_ok=True)
    q = SimpleNamespace(root=KIT, session=wire.WIRE / 'xr', pid=int(wire.state()['process']), xr=headset, encoder='h264_nvenc', kbps=28000,
                        silence_ok=True, video_mode='mono')
    waste_film.shot(q, name, seconds, motion, rate=24, sound=sound)
    say('take', name=name, seconds=seconds)


def measure():
    put(STREET)
    face(ALONG)
    time.sleep(5)
    memory('vr there')
    looks = []
    for k in range(8):
        face(k * 45)
        time.sleep(1)
        looks.append(frames())
    say('vr looks', drawn=[a for a, _ in looks], headset=[b for _, b in looks])
    face(ALONG)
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


def people(rest=15, looks=5):
    """Where everybody is, and again a little later: who walks, who sits or leans, and whether anybody fell through the ground."""
    who = json.loads((Path(FOLK) / 'about-folk.json').read_text())['who']

    def asked(number):
        told = wire.script('\n'.join(['ref rWho', 'begin function {}', f'let rWho := GetFormFromMod "FCBostonFolk.esp" "{number:06X}"',
                                      'SetFunctionValue ($(rWho.GetPos X) + " " + $(rWho.GetPos Y) + " " + $(rWho.GetPos Z) + " " + $(rWho.GetSitting) + " " + $(rWho.GetDead) + " " + $(rWho.GetCurrentAIPackage))', 'end']))
        return [float(v) for v in str(told).split()]

    first = then = [asked(number) for number, *_ in who]
    went = [0] * len(who)
    for _ in range(looks):                                  # somebody on a round also stops and looks about
        time.sleep(rest)
        then = [asked(number) for number, *_ in who]
        went = [max(far, math.dist(a[:3], b[:3])) for far, a, b in zip(went, first, then)]
    kinds = {}
    for (_, what, place), a, b, far in zip(who, first, then, went):
        row = kinds.setdefault(what, [0, 0, 0, 0])
        for k, yes in enumerate((True, far > 60, b[3] > 0, b[4] > 0 or abs(b[2] - place[2]) > 400)):
            row[k] += yes
    say('people', all=len(who), walked=sum(far > 60 for far in went), seated=sum(b[3] > 0 for b in then), lost=sum(row[3] for row in kinds.values()),
        by_kind={what: dict(zip(('all', 'walked', 'seated', 'lost'), row)) for what, row in kinds.items()})


def brightest(hours=(8, 10, 12, 14, 16, 18)):
    """Sets the hour at which the sun reaches what he looks at."""
    found = {}
    for hour in hours:
        do(f'set GameHour to {hour}')
        time.sleep(2.5)
        wire.eyes(OUT / f'{NAME}-hour.png')
        seen = Image.open(OUT / f'{NAME}-hour-left.png').convert('L')
        w, h = seen.size
        found[hour] = ImageStat.Stat(seen.crop((w // 4, h // 3, w * 3 // 4, h))).mean[0]
    best = max(found, key=found.get)
    do(f'set GameHour to {best}')
    say('light', hour=best, by_hour={k: round(v) for k, v in found.items()})
    time.sleep(2)


def square():
    """He comes to the fire in the square and looks round at who is there."""
    put(SQUARE)
    face(TO_FIRE)
    time.sleep(4)
    p = person(seed=11)
    for at, angles, take in ((.5, (10, -5, 1), .8), (2.4, (-22, -4, -1), .9), (4.6, (-46, -2, -2), 1.), (6.6, (-8, -6, 0), 1.), (8.6, (34, -3, 2), 1.1), (11.0, (52, -2, 1), .9), (13.0, (6, -6, 0), 1.1)):
        p.glance(at, angles, take)
    p.reach('r', 9.2, (.24, 1.36, -.42, -6, 30, 20), .8)

    def go():
        act(p, 'square')
        headset('stick l 0 .32')
        time.sleep(1.6)
        headset('stick l 0 0')

    film('square', 16, go)


def guest():
    """He walks up to one of Fallout 4's own people and has a good look at her, and she at him."""
    number, _, _ = next(w for w in json.loads((Path(FOLK) / 'about-folk.json').read_text())['who'] if w[1] == 'guest')

    def told(line):
        return wire.script('\n'.join(['ref rWho', 'begin function {}', f'let rWho := GetFormFromMod "FCBostonFolk.esp" "{number:06X}"', line, 'end']))

    def asked(what):
        return float(told(f'SetFunctionValue (rWho.{what})'))

    put(SQUARE)
    time.sleep(6)
    brightest()
    told('rWho.Look player\nSetFunctionValue 1')
    for _ in range(5):                                                           # she may turn round while he comes
        x, y, z, turn = (asked(what) for what in ('GetPos X', 'GetPos Y', 'GetPos Z', 'GetAngle Z'))
        way = math.radians(turn)
        put((x + 3.6 * UNIT * math.sin(way), y + 3.6 * UNIT * math.cos(way), z + 12))
        face((turn + 180) % 360)
        time.sleep(4)
        if abs((asked('GetAngle Z') - turn + 180) % 360 - 180) < 25:
            break
    say('guest', place=[round(v) for v in (x, y, z)], turn=round(turn), now=round(asked('GetAngle Z')), loaded=asked('HasLoaded3D'),
        came=wire.eyes(OUT / f'{NAME}-guest.png'))
    p = person(seed=17)
    for at, angles, take in ((1.0, (4, -7, 1), .8), (3.4, (0, -1, 0), .9), (5.8, (3, -24, -2), 1.1), (8.2, (-2, 0, 1), 1.0), (11.5, (-16, 1, -4), 1.1), (14.0, (1, 0, 0), 1.0)):
        p.glance(at, angles, take)

    def go():
        act(p, 'guest')
        time.sleep(.8)
        headset('stick l 0 .4')
        for _ in range(28):
            time.sleep(.15)
            a, b, _ = here()
            if math.dist((a, b), (x, y)) < 1.15 * UNIT:
                break
        headset('stick l 0 0')
        time.sleep(.4)
        a, b, _ = here()
        say('before the guest', metres=round(math.dist((a, b), (x, y)) / UNIT, 2))

    film('guest', 17, go)


def street():
    """He looks at his hands and walks down the street."""
    long = 14
    walk = stroll(long)
    put(STREET)
    face(ALONG)
    time.sleep(3)

    def go():
        act(walk, 'stroll')
        time.sleep(READY)
        headset('stick l 0 .5')
        time.sleep(long - READY - 1.6)
        headset('stick l 0 0')

    film('street', long, go)


MAP_SHOWN = 'GetUIFloat "MapMenu/GLOW_BRANCH/MM_MainRect/MM_WorldMap_ClipWindow/visible"'


def page():
    return wire.script('GetActiveMenuMode').split('.')[0]


def map_page():
    """Leaves the Pip-Boy on the map of the world, which it remembers. The right trigger held, the right grip turns the page; alone, it turns the leaf."""
    wire.script('TogglePipBoy 1002')
    time.sleep(2.5)
    for _ in range(4):
        if page() in ('0', '1023'):
            break
        headset('trigger r .99')
        time.sleep(.3)
        headset('grip r 1')
        time.sleep(.24)
        headset('grip r 0')
        time.sleep(.4)
        headset('trigger r 0')
        time.sleep(.8)
    for _ in range(6):
        if wire.script(MAP_SHOWN) in ('1', '1.0'):
            break
        headset('grip r 1')
        time.sleep(.27)
        headset('grip r 0')
        time.sleep(.8)
    say('map page', menu=page(), world_map=wire.script(MAP_SHOWN), came=wire.eyes(OUT / f'{NAME}-map.png'))
    for _ in range(3):                                                          # the left trigger closes it, as a player does
        if page() == '0':
            return
        headset('trigger l .99')
        time.sleep(.25)
        headset('trigger l 0')
        time.sleep(1.5)
    raise RuntimeError('The Pip-Boy stays open')


def wristboy():
    put(STREET)
    face(ALONG)
    time.sleep(2)
    map_page()

    def go():
        act(wrist(), 'wrist', 1.2)
        time.sleep(5.2)
        tapped = page()
        if tapped == '0':
            wire.script('TogglePipBoy 1002')                            # the film shows the map either way, and the numbers say how it came
        time.sleep(2)
        say('wrist', by_the_trigger=tapped != '0', menu=page(), world_map=wire.script(MAP_SHOWN))
        time.sleep(2.6)
        if page() != '0':
            wire.script('TogglePipBoy 1002')

    film('wrist', 13, go, sound=False)                                          # the open Pip-Boy stops the game, and with it the sound


def machine():
    """He walks up to the cigarette machine and taps on it."""
    put(BEFORE)
    face(0)
    brightest()

    def go():
        act(approach(4), 'approach')
        time.sleep(.4)
        headset('stick l 0 .42')
        until = time.monotonic() + 5
        while MACHINE[1] - here()[1] > ARM and time.monotonic() < until:
            time.sleep(.02)
        headset('stick l 0 0')
        time.sleep(.5)
        x, y, _ = here()
        face(math.degrees(math.atan2(MACHINE[0] - x, MACHINE[1] + 20 - y)))             # he turns to it, wherever he came to rest
        turned = math.radians(float(wire.script('player.GetAngle Z')))
        aside, ahead = (MACHINE[0] - x) / UNIT, (MACHINE[1] - y) / UNIT
        say('at the machine', metres=round(ahead, 2), aside=round(aside, 2))
        act(knock((aside * math.cos(turned) - ahead * math.sin(turned) + .08, 1.18, -ahead)), 'knock', 4)
        time.sleep(6.6)
        say('seen by the hand', ref=wire.script('GetCrosshairRef'))

    film('machine', 15, go)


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
    if not QUICK:
        measure()
        if FOLK:
            people()
    try:
        for take in FILM:
            memory(f'before the take {take}')
            {'street': street, 'square': square, 'guest': guest, 'wrist': wristboy, 'machine': machine}[take]()
    finally:
        wire.headset('act stop', 'input clear', 'spectator off')
    say('complete')
