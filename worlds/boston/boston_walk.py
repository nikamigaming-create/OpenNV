"""Walks one version of the Boston block in a private New Vegas and measures it. private_run.py starts it.

FC_BOSTON names the folder of the baked version, FC_BOSTON_ROUTE the way, FC_BOSTON_DRAWS the built draw counter, FC_BOSTON_OUT a folder for
the numbers and a few pictures, FC_BOSTON_FOLK the people who live there, if any. FC_BOSTON_GRAPHICS names a folder with a graphics layer of our own
(OpenNV/Graphics/d3d9.dll); without it the game draws through Windows. FC_BOSTON_SMOOTH=1 adds that folder's Smooth Land, as players have it. FC_BOSTON_LOOK=1 only looks round
from four places on the way, for a question about the picture. The walker's own forward key moves him. The test only turns his head, where a player has the mouse.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from PIL import Image
import psutil

import private_keys
import room
import wire
from graphics_wire import address_space, video_memory
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person
from worlds.boston.meter import Meter, stutters, summary
from worlds.boston.person import do, follow, here, put, settled, toward

BUILD = Path(os.environ['FC_BOSTON'])
GRAPHICS = os.environ.get('FC_BOSTON_GRAPHICS')
SMOOTH = bool(GRAPHICS) and os.environ.get('FC_BOSTON_SMOOTH') == '1'
NAME = BUILD.name + '-layer' * bool(GRAPHICS) + '-smooth' * SMOOTH     # the same version in each way to draw it: kept apart
ROUTE = json.loads(Path(os.environ['FC_BOSTON_ROUTE']).read_text())
OUT = Path(os.environ['FC_BOSTON_OUT'])
LAYER = Path(__file__).resolve().parents[2] / 'local/flat-capture/build/d3d9.dll'     # tools/OpenNV.FlatCapture/build.cmd makes it
BOARD = f'OpenNVDraws{os.getpid()}'
FOLK = os.environ.get('FC_BOSTON_FOLK')                               # people.py's folder
CROWDS = [int(n) for n in os.environ.get('FC_BOSTON_CROWDS', '').split()]     # also walk with only so many people, largest number first
PLUGINS = ('FCBoston.esp', *(('FCBostonFolk.esp',) if FOLK else ()))
EXTRA_MODS = ()
DISPLAY = (1920, 1080)
LOOK_ONLY = os.environ.get('FC_BOSTON_LOOK') == '1'
WATER = (('bUseWaterShader', 1), ('bUseWaterDepth', 1), ('bUseWaterDisplacements', 1), ('bUseWaterReflections', 1), ('bUseWaterRefractions', 1),
         ('bUseWaterHiRes', 1), ('bUseWaterLOD', 1))                  # as players have it: without these the harbour is a flat green sheet
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0), ('iPresentInterval', 0), ('iMultiSample', 4), ('iMaxAnisotropy', 16),
          ('bDisableAutoVanityMode', 1), *WATER)
WORLD = 'FCBostonBlock'
PACE = 1000 / 60                                                     # the walk: at 150 pictures a second the game's own physics stood still
MOMENTS = .1, .5, 1, 2, 6                                             # seconds after a step over a border at which a picture is taken
BEFORE, BEHIND = 8, 10                                                # points of the way before and behind a border: about 15 and 20 metres
BORDERS = 3                                                          # so many of them, both ways
LOOKS = 8                                                            # ways to look from each place that is measured standing still
REFERENCE = (('Goodsprings', 'cow WastelandNV -18 0'), ('Freeside', 'coc FreesideNorthGate'), ('The Strip', 'coc TheStripWorldNew01'))


def prepare(root):
    os.environ['OPENNV_DRAWS'] = BOARD
    os.environ['FC_UNPACED'] = '1'                                    # the private display otherwise hands out 60 pictures a second at most
    shutil.copyfile(LAYER, root / 'game/d3d9.dll')
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ.pop('FC_DIRECT3D', None)
    if GRAPHICS:
        layer = root / 'game/FCGraphics.dll'
        shutil.copyfile(Path(GRAPHICS) / 'OpenNV/Graphics/d3d9.dll', layer)
        os.environ['FC_DIRECT3D'] = str(layer)                        # the private display hands the game's calls on to it
        shaders = OUT.parent / 'shaders'                              # kept from run to run, as a player's copy keeps them
        kept = sum(f.stat().st_size for f in shaders.rglob('*') if f.is_file()) if shaders.is_dir() else 0
        shaders.mkdir(exist_ok=True)
        os.environ['DXVK_SHADER_CACHE_PATH'] = str(shaders)
        say('layer', sha256=hashlib.sha256(layer.read_bytes()).hexdigest(), shaders_kb=kept >> 10)
    people = {'Folk': Path(FOLK)} if FOLK else {}
    smooth = {'Smooth Land': Path(GRAPHICS)} if SMOOTH else {}
    return {'Boston': BUILD, **people, **smooth, 'Draws': Path(os.environ['FC_BOSTON_DRAWS']), 'Test keyboard': private_keys.adapter()}


def say(what, **told):
    person.write(OUT / f'{NAME}.txt', what, told)


def memory(what):
    space = address_space(int(wire.state()['process']))
    say(what, video_mb=video_memory(), **{k: v for k, v in space.items()})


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
    meter.pace(PACE)
    put(way[0])
    time.sleep(2)
    meter.start()
    psutil.cpu_percent()
    begun = time.monotonic()
    stuck = follow(way)
    rows = meter.stop()
    told = summary(rows)
    meter.pace(0)
    return dict(walked_s=round(time.monotonic() - begun, 1), stuck=stuck, cpu=psutil.cpu_percent(), free_mb=psutil.virtual_memory().available >> 20, long=stutters(rows), **told)


def feel(what, drop=0):
    """Whether his feet work here: how far a second of the forward key takes him, and whether he comes down after being lifted."""
    at = here()
    if drop:
        do(f'player.SetPos Z {at[2] + drop}')
        time.sleep(2)
    down = here()
    private_keys.press(private_keys.binding(person.FORWARD), 1)
    after = here()
    walked = round(((after[0] - down[0]) ** 2 + (after[1] - down[1]) ** 2) ** .5)
    say('feet', where=what, lifted=drop, stands=round(down[2] - at[2]), walked=walked, menu=wire.script('GetActiveMenuMode'))
    if walked < 30:
        wire.sight(OUT / f'{NAME}-feet.png')
        say('stands still', loading=wire.script('MenuMode 1007'), paused=wire.script('MenuMode 1013'), any=wire.script('MenuMode'),
            controls=wire.script('GetPlayerControlsDisabled'), moving=wire.script('player.IsMoving'), state=wire.state())
        raise RuntimeError(f'He does not walk in the {what}')


def thinned(crowd):
    """Sends people away until so many are left, evenly over the block. They lose their shape and their mind, as if they had never been there."""
    who = [number for number, *_ in json.loads((Path(FOLK) / 'about-folk.json').read_text())['who']]
    stay = {who[k * len(who) // crowd] for k in range(crowd)}
    for number in who:
        if number not in stay:
            wire.script(f'ref rWho\nbegin function {{}}\nlet rWho := GetFormFromMod "FCBostonFolk.esp" "{number:06X}"\nrWho.Disable\nSetFunctionValue 1\nend')
    time.sleep(5)


def stand(place):
    """Puts him on a place so that the game loads the cells round it. A plain jump would leave it with those of the place he came from."""
    wire.order('console', f'cow {WORLD} {int(place[0] // 4096)} {int(place[1] // 4096)}')
    settled(place)
    put(place)


def crossings(way):
    """The pieces of the way that lead well over a border between two cells. There the game loads a row of cells and drops another."""
    cell = lambda p: (p[0] // 4096, p[1] // 4096)
    return [way[max(0, k - BEFORE):k + BEHIND] for k in range(1, len(way)) if cell(way[k - 1]) != cell(way[k])]


def border(name, way):
    """Walks over a border, stops and looks on ahead. What a picture still differs from the last one came in late, for everybody to see."""
    stand(way[0])
    time.sleep(4)
    follow(way)
    at = here()
    do(f'player.SetAngle Z {toward(way[-2], way[-1])}', 'player.SetAngle X -4')
    begun, pictures = time.monotonic(), []
    for wait in MOMENTS:
        time.sleep(max(0, begun + wait - time.monotonic()))
        pictures.append((round(time.monotonic() - begun, 2), OUT / f'{name}-{wait}.png'))
        wire.sight(pictures[-1][1])
    seen = [np.asarray(Image.open(p).convert('L').resize((480, 270)), float) for _, p in pictures]
    say('border', name=name, cells=[[int(p[0] // 4096), int(p[1] // 4096)] for p in (way[0], at)],
        late={f'{at}': round(float((np.abs(a - seen[-1]) > 24).mean() * 100), 2) for (at, _), a in zip(pictures, seen)})


def run(profile):
    meter = Meter(BOARD)
    room.enter('FCVault')
    do('SetInCharGen 0', 'ToggleFirstPerson 1', 'set GameHour to 13', 'player.SetGhost 1', person.NO_FALLS)
    memory('memory before')
    feel('hall')
    begun = time.monotonic()
    x, y = (int(a // 4096) for a in ROUTE[0][:2])
    wire.order('console', f'cow {WORLD} {x} {y}')
    settled(ROUTE[0])
    say('load', kind=NAME, seconds=round(time.monotonic() - begun, 2))
    put(ROUTE[0])
    time.sleep(4)
    memory('memory there')
    feel('block', 200)
    put(ROUTE[0])
    if not LOOK_ONLY:
        say('walk', kind=NAME, lap='first', **walk(meter, ROUTE))
        say('walk', kind=NAME, lap='back', **walk(meter, ROUTE[::-1]))
        memory('memory after')
        for k, way in enumerate(crossings(ROUTE)[:BORDERS]):
            border(f'{NAME}-border{k}', way)
            border(f'{NAME}-border{k}-back', way[::-1])
    for crowd in CROWDS:
        thinned(crowd)
        say('crowd', people=crowd)
        say('walk', kind=NAME, lap='first', **walk(meter, ROUTE))
        say('walk', kind=NAME, lap='back', **walk(meter, ROUTE[::-1]))
    for k in range(4):
        place = ROUTE[(len(ROUTE) - 1) * k // 3]
        stand(place)
        time.sleep(1.5)
        looks(meter, f'{NAME}-{k}', (0, 3, 6))
    if os.environ.get('FC_BOSTON_REFERENCE') == '1':
        for name, line in REFERENCE:
            wire.order('console', line)
            time.sleep(3)
            settled()
            room.quiet()
            time.sleep(4)
            looks(meter, name, (0,))
    say('complete', kind=NAME)
