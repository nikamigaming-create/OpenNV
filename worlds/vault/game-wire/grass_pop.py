"""Does grass pop in, or anything else? The same level flight low over open land, past the border of a cell, with the grass fading out at different distances.

New land comes in two cells ahead, 8192 units at the least. Grass that is still drawn there at full strength appears all at once.
One flight leaves the grass out. What another shows beyond that one, picture for picture, is its grass.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import time

import cv2
import numpy as np

import grass_calm
import room
import stream_wire
import wire

CELL = 4096
SECONDS, BEFORE = 6, 1800                               # units to go to the border at the start
ABOVE, DOWN = 200, 4                                    # units over the highest ground on the way, and degrees
CUT = 896, 900, 2048, 640                               # left, top, width and height in the 4K picture: the land up to the horizon
APART, AREA, VISIBLE = 6, 8, 12                         # pictures, pixels, and of 255
STEP, BLOCK, JUMP, QUIET = 3, 16, 7, 3                   # pictures, pixels, and of 255
SLACK = 45                                              # pictures one film may begin later than another
# The cell to start from, going north, and units a second: 300 is a run.
ROUTES = {'novac': (0, -22, 600), 'dry': (-14, -22, 600), 'hills': (-6, -20, 600), 'fast': (-10, -22, 1100),
          'goodsprings': (-18, -2, 600), 'east': (4, -16, 600),
          'capital-west': (-16, -8, 600), 'capital-vault': (-6, -6, 600), 'capital-north': (-4, 8, 600), 'capital-south': (-10, -16, 600),
          'capital-fast': (-12, 2, 1100)}
# Where the grass begins to fade and over how far. None leaves the grass out.
TAKES = {'bare': None, 'late': (11200, 1000), 'early': (7000, 1000), 'soft': (4600, 3400)}

TRIES, AWAY = 4, 'coc Goodsprings'


class Boxed(RuntimeError):
    pass


def world(route):
    return 'Wasteland' if route.startswith('capital') else 'WastelandNV'


def start(route):
    x, y, _ = ROUTES[route]
    return (x + .5) * CELL, (y + 1) * CELL - BEFORE


def height(at, pace):
    """Just over the highest ground on the way. Asked for from the start, with the land around loaded."""
    return ABOVE + max(float(wire.script(f'GetTerrainHeight {at[0]} {at[1] + far}')) for far in range(0, pace * (SECONDS + 1), 200))


def later(film, bare):
    """How many pictures the film began after the other one."""
    here = bare[len(bare) // 2].astype(np.int16)
    def apart(shift):
        return float(np.median(abs(film[len(bare) // 2 - shift].astype(np.int16) - here)))
    return min(range(-SLACK, SLACK + 1), key=apart)


def grassy(picture, bare):
    """Share of each small area that grass covers."""
    return cv2.resize((cv2.absdiff(picture, bare) > VISIBLE).astype(np.float32), None, fx=1 / AREA, fy=1 / AREA, interpolation=cv2.INTER_AREA)


def came(film, bare, at):
    """Percent of the picture where grass stands now and none stood a tenth of a second ago."""
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(bare[at], bare[at - APART], None)
    small = cv2.resize(flow, None, fx=1 / AREA, fy=1 / AREA, interpolation=cv2.INTER_AREA) / AREA
    now, before = grassy(film[at], bare[at]), cv2.dilate(grassy(film[at - APART], bare[at - APART]), np.ones((3, 3)))
    y, x = np.mgrid[:now.shape[0], :now.shape[1]].astype(np.float32)
    before = cv2.remap(before, x + small[..., 0], y + small[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return float(((now > .25) & (before < .05))[3:-3, 3:-3].mean()) * 100


def change(film, at):
    """How much each small area differs from a moment ago, beyond the motion. Where something near slid over it, nobody can say: that counts as unquiet."""
    here, before = film[at], film[at - STEP]
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    there, back = flow.calc(here, before, None), flow.calc(before, here, None)
    y, x = np.mgrid[:here.shape[0], :here.shape[1]].astype(np.float32)
    to = x + there[..., 0], y + there[..., 1]
    moved = cv2.remap(before, *to, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    lost = np.linalg.norm(there + cv2.remap(back, *to, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(99, 99)), axis=2) > 2
    small = lambda image: cv2.resize(image.astype(np.float32), None, fx=1 / BLOCK, fy=1 / BLOCK, interpolation=cv2.INTER_AREA)
    return small(cv2.absdiff(here, moved)), cv2.dilate(small(lost), np.ones((5, 5))) > .1


def sprang(changes):
    """Areas that changed all at once and were quiet before and after, for each picture. What walks or sways is never quiet."""
    return [(here > JUMP) & (cv2.dilate(before, np.ones((3, 3))) < QUIET) & (after < QUIET) & ~slid_before & ~slid_after
            for (before, slid_before), (here, _), (after, slid_after) in zip(changes, changes[STEP + 1:], changes[2 * STEP + 2:])]


def fade(take):
    far = TAKES[take] or TAKES['late']
    stream_wire.checked(f'SetNumericINISetting "fGrassStartFadeDistance:Grass" {far[0]}', f'SetNumericINISetting "fGrassFadeRange:Grass" {far[1]}')


def glide(route, take):
    """The flight with this grass, and its height."""
    at, pace = start(route), ROUTES[route][2]
    fade(take)
    if TAKES[take] is None:
        wire.order('console', 'tg')
    try:
        grass_calm.hold(at, 0, 0, DOWN)
        time.sleep(3)
        stream_wire.checked(f'player.AuxVarSetFlt "*FCRideLevel" {height(at, pace)}')
        grass_calm.hold(at, 0, pace, DOWN)
        pictures = grass_calm.Camera(SECONDS * 60).end()
        if wire.script('MenuMode') not in ('0', '0.0'):
            raise Boxed(f'A message box stands before the land of {route}')
        return pictures
    finally:
        stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1', 'player.AuxVarSetFlt "*FCRideLevel" 0')
        if TAKES[take] is None:
            wire.order('console', 'tg')


def arrive(route):
    # Set down far away by a script, the player would stand on land without its fine ground and its grass.
    wire.order('console', 'cow %s %d %d' % (world(route), *ROUTES[route][:2]), 60)
    time.sleep(1)
    wire.wait('loading', '0', 60)
    time.sleep(3)
    if wire.script(f'player.GetInWorldspace {world(route)}') not in ('1', '1.0'):
        raise RuntimeError(f'Not in {world(route)}')
    room.quiet()


def fly(route):
    """Every flight of this route. The add-ons greet a new arrival with boxes, each in its own time: then from the start, with the land new again."""
    takes = *(os.environ.get('GRASS_TAKES', '').split() or ['late']), 'bare'      # with grass first: only then does the land come in for the first time
    for left in reversed(range(TRIES)):
        arrive(route)
        try:
            return {take: glide(route, take) for take in takes}
        except Boxed:
            if not left:
                raise
            print('Again', route, 'after a message box', flush=True)
            room.quiet()
            wire.order('console', AWAY, 60)


def run(folder):
    grass_calm.CUT = CUT
    grass_calm.show(os.environ.get('GRASS_LIGHT') or 'steadied')
    for route in os.environ.get('GRASS_PLACES', '').split() or ROUTES:
        flights = fly(route)
        bare = [cv2.cvtColor(p, cv2.COLOR_BGR2GRAY) for p in flights.pop('bare')]
        for take, pictures in flights.items():
            film = [cv2.cvtColor(p, cv2.COLOR_BGR2GRAY) for p in pictures]
            with ThreadPoolExecutor(8) as pool:
                jumps = sprang(list(pool.map(lambda i: change(film, i), range(STEP, len(film)))))
            areas = [int(j.sum()) for j in jumps]
            top = sorted(range(len(areas)), key=lambda i: -areas[i])[:3]
            print('Scenery pop', route, take, 'areas', sum(areas), 'at', *(f'{i + 2 * STEP + 1}:{areas[i]}' for i in top), flush=True)
            here = top[0] + 2 * STEP + 1
            marked = pictures[here].copy()
            for y, x in zip(*np.nonzero(jumps[top[0]])):
                cv2.rectangle(marked, (x * BLOCK, y * BLOCK), ((x + 1) * BLOCK, (y + 1) * BLOCK), (0, 0, 255), 1)
            cv2.imwrite(str(folder / f'{route}-{take}-scenery.jpg'), np.vstack([pictures[here - STEP - 1], marked]))
            shift = later(film, bare)
            pairs = [(i - shift, i) for i in range(len(bare)) if 0 <= i - shift < len(film)]
            film, same = [film[a] for a, _ in pairs], [bare[b] for _, b in pairs]
            with ThreadPoolExecutor(8) as pool:
                shares = list(pool.map(lambda i: came(film, same, i), range(APART, len(film), 2)))
                much = list(pool.map(lambda i: float(grassy(film[i], same[i]).mean()) * 100, range(APART, len(film), 2)))
            worst = int(np.argmax(shares))
            print('Grass pop', route, take, json.dumps(dict(
                shift=shift, usual=round(float(np.median(shares)), 3), worst=round(shares[worst], 3), at=pairs[APART + 2 * worst][1],
                grass=round(float(np.mean(much)), 2))), ' '.join(f'{s:.2f}' for s in shares[::3]), flush=True)
            here = APART + 2 * worst
            cv2.imwrite(str(folder / f'{route}-{take}.jpg'), np.vstack([pictures[pairs[i][0]] for i in (here - APART, here)]))
