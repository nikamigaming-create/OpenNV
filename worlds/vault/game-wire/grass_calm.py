"""Does the grass flicker? The same spot and the same walk over it, filmed at full size with the light off and on.

The camera goes by the game's own pictures, so every film shows the same way. Each picture is compared with the one before and the one
after, both moved onto it by the motion between them. What is brighter, or darker, than both of them blinks.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import mmap
import os
import struct
import subprocess
import threading
import time

import cv2
import numpy as np

import flight_film
import light_steps
import light_views
import room
import stream_wire
import wire

PICTURES = 150
CUT = 1408, 1060, 1024, 768                             # left, top, width and height in the 4K picture: the ground a few steps ahead
DOWN, PACE = 28, 300                                    # degrees, and units a second: the player's run
SPOTS = (-73160, 1000), (-72150, 643), (-70000, 2500), (-75000, -1500), (-71000, -2500), (-68500, 1000), (-74500, 3500)
PLACES = {'field': ((-75000, -1500), 0, DOWN), 'hill': ((-74500, 3500), 180, DOWN), 'far': ((-75000, -1500), 0, 8)}    # where, which way, how far down
ALL = 'off', 'steadied'
MOVES = {'stand': (0, 0), 'walk': (PACE, 0), 'turn': (0, 30)}              # units a second ahead, and degrees of a slow swing to both sides
VISIBLE = 8                                             # of 255
OFF, LIGHT = light_views.OFF, light_views.LIGHT
# What is drawn: the light, the steadying, and one tuft of grass on each square of this size. The game's own is 80, none leaves the grass out.
TAKES = {'off': (OFF, 1, 50), 'light': (LIGHT, 0, 50), 'steadied': (LIGHT, 1, 50), 'thin': (LIGHT, 1, 80), 'bare': (LIGHT, 1, None),
         'bare-off': (OFF, 1, None)}


class Camera(threading.Thread):
    """Keeps a part of every picture the game draws, for as many as asked."""
    def __init__(self, count):
        super().__init__(daemon=True)
        name = f'FCGrass{time.time_ns()}'
        width, height, *_ = map(int, wire.order('film', name, 12).split())
        if (width, height) != (3840, 2160):
            raise RuntimeError(f'Not a 4K picture: {width} x {height}')
        self.slots, self.slot, self.count, self.cut, self.lost = flight_film.SLOTS, 8 + width * height * 4, count, [], 0
        self.shared = mmap.mmap(-1, flight_film.RING + self.slots * self.slot, tagname=name)
        self.width, self.height = width, height
        self.start()

    def run(self):
        left, top, wide, tall = CUT
        newest = lambda: struct.unpack_from('<q', self.shared, 16)[0]
        at = newest()
        until = time.monotonic() + 30
        while len(self.cut) < self.count and time.monotonic() < until:
            if newest() <= at:
                time.sleep(.0005)
                continue
            if newest() - at > self.slots - 2:
                self.lost += 1
                at = newest() - 2
            whole = np.frombuffer(self.shared, np.uint8, self.slot - 8, flight_film.RING + at % self.slots * self.slot + 8)
            self.cut.append(whole.reshape(self.height, self.width, 4)[top:top + tall, left:left + wide, :3].copy())
            del whole
            if newest() - at >= self.slots:
                self.lost += 1
            at += 1

    def end(self):
        self.join()
        said = wire.order('end film', '', 5)
        missed = struct.unpack_from('<I', self.shared, 12)[0]
        self.shared.close()
        if said != 'ended' or len(self.cut) < self.count or self.lost or missed:
            raise RuntimeError(f'A film with holes: {said}, {len(self.cut)} pictures, {self.lost} and {missed} lost')
        return self.cut


def onto(here, there):
    """The other picture, moved to where this one shows the same things."""
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(here, there, None)
    y, x = np.mgrid[:here.shape[0], :here.shape[1]].astype(np.float32)
    return cv2.remap(there, x + flow[..., 0], y + flow[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def blink(three, still):
    """How far each pixel stands out from both its neighbours in time, of 255."""
    before, here, after = three
    if not still:
        before, after = onto(here, before), onto(here, after)
    a, b = here.astype(np.int16) - before, here.astype(np.int16) - after
    return np.where(a * b > 0, np.minimum(abs(a), abs(b)), 0)[32:-32, 32:-32]


def calmness(pictures, still):
    grey = [cv2.cvtColor(p, cv2.COLOR_BGR2GRAY) for p in pictures]
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(lambda i: blink(grey[i - 1:i + 2], still), range(1, len(grey) - 1)))
    return dict(blink=round(float(np.mean([r.mean() for r in rows])), 3),
                seen_pct=round(float(np.mean([(r > VISIBLE).mean() for r in rows])) * 100, 3),
                bright=round(float(np.mean([g.mean() for g in grey[::15]])), 1))


def keep(pictures, path):
    out = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{CUT[2]}x{CUT[3]}', '-r', '60', '-i', '-',
                            '-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '17', '-b:v', '0', '-pix_fmt', 'yuv420p', str(path)],
                           stdin=subprocess.PIPE, **flight_film.QUIET)
    for picture in pictures:
        out.stdin.write(picture.tobytes())
    out.stdin.close()
    if out.wait(60):
        raise RuntimeError('The film was not written')


def show(take):
    mode, steady, tufts = TAKES[take]
    (wire.WIRE.parent / 'game/rays.txt').write_text(f'{mode} 0 {steady}')
    if tufts:
        stream_wire.checked(f'SetNumericINISetting "iMinGrassSize:Grass" {tufts}')
        for _ in range(2):                                   # off and on again: the game sows it anew
            wire.order('console', 'tg')
            time.sleep(1)
    time.sleep(2.5)


def hold(at, yaw, pace=0., down=DOWN, swing=0):
    """The camera stands on the ground at this place, or sets off from it. Without a pace it is held there all the same."""
    stream_wire.checked(*(f'player.AuxVarSetFlt "*FC{key}" {value}' for key, value in (
        ('ShineRide', pace or .001), ('RideX', at[0]), ('RideY', at[1]), ('RideUp', 0), ('ShineYaw', yaw), ('SweepYaw', swing),
        ('ShineDown', down), ('SweepDown', 0), ('ShineAt', 0))))


def sight(folder):
    shot = folder / 'look.png'
    try:
        if wire.sight(shot) is not True:
            raise RuntimeError('No picture')
        left, top, wide, tall = CUT
        return cv2.imread(str(shot))[top:top + tall, left:left + wide]
    finally:
        shot.unlink(missing_ok=True)


def scout(folder):
    """Where the grass is: what goes from the picture when the game leaves its grass out."""
    views, pictures = [(at, yaw) for at in SPOTS for yaw in range(0, 360, 90)], {}
    for grass in (True, False):
        for at, yaw in views:
            hold(at, yaw)
            time.sleep(.6)
            pictures[at, yaw, grass] = sight(folder)
        wire.order('console', 'tg')
    sheet = []
    for at, yaw in views:
        there, gone = pictures[at, yaw, True], pictures[at, yaw, False]
        share = float((cv2.absdiff(there, gone).max(axis=2) > 12).mean())
        small = cv2.resize(there, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA)
        cv2.putText(small, f'{at[0]} {at[1]} {yaw} {share:.2f}', (8, 24), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
        sheet.append(small)
        print('Grass share', *at, yaw, round(share, 3), flush=True)
    cv2.imwrite(str(folder / 'scout.jpg'), np.vstack([np.hstack(sheet[i:i + 4]) for i in range(0, len(sheet), 4)]))


def film(folder, name, take, at, yaw, down, move):
    pace, swing = MOVES[move]
    hold(at, yaw, 0, down)
    show(take)
    bare = TAKES[take][2] is None
    if bare:
        wire.order('console', 'tg')
        time.sleep(1)
    hold(at, yaw, pace, down, swing)
    try:
        pictures = Camera(PICTURES + 30).end()[30:]              # the jump back to the start is over by then
    finally:
        stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1')
        if bare:
            wire.order('console', 'tg')
    still = move == 'stand'
    if still:
        ends = [cv2.cvtColor(pictures[i], cv2.COLOR_BGR2GRAY).astype(np.float32) for i in (0, -1)]
        if math.hypot(*cv2.phaseCorrelate(*ends)[0]) > 3:
            raise RuntimeError(f'The camera did not stand still in {name} {take}')
    result = calmness(pictures, still)
    keep(pictures, folder / f'{name}-{move}-{take}.mp4')
    print('Grass film', name, move, take, json.dumps(result), flush=True)
    return result


def run(folder, pid, trial):
    takes = os.environ.get('GRASS_TAKES', '').split() or ALL
    stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'if IsPC1stPerson == 0', 'ToggleFirstPerson 1', 'endif')
    stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1', 'let rShine := CompileScript "FCStream/Shine.txt"',
                        'SetGameMainLoopCallback rShine 1 1 1', refs='ref rShine\n')
    wire.order('console', 'tcai')
    wire.order('console', 'coc Goodsprings', 60)
    time.sleep(1)
    wire.wait('loading', '0', 60)
    time.sleep(4)
    room.quiet()
    light_steps.eyes(1)
    # Without this the game's idle camera soon circles the player who touches nothing.
    stream_wire.checked('DisablePlayerControls 1 1 1 1 1 1 1', 'SetNumericINISetting "bDisableAutoVanityMode:General" 1')
    stream_wire.clock_to(10)
    stream_wire.checked(f'ForceWeather {trial.CLEAR} 1')
    if os.environ.get('GRASS_SCOUT') == '1':
        show('off')
        scout(folder)
        return
    if os.environ.get('SPEED_TABLE') == '1':
        import speed_table
        speed_table.run()
        trial.say('complete')
        return
    if os.environ.get('GRASS_POP') == '1':
        import grass_pop
        grass_pop.run(folder)
        trial.say('complete')
        return
    wanted = os.environ.get('GRASS_PLACES', '').split() or PLACES
    for first in (1, 0):
        light_steps.eyes(first)
        for place in wanted:
            at, yaw, down = PLACES[place]
            for move in os.environ.get('GRASS_MOVES', '').split() or MOVES:
                for take in takes:
                    film(folder, f'{place}-{"first" if first else "third"}', take, at, yaw, down, move)
    trial.say('complete')
