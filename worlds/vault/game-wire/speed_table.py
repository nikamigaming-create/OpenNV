"""How fast is it, and how slow are its slowest pictures? The same look all round in five places, with the light off and on, without a limit."""
import os
from pathlib import Path
import shutil
import time

import grass_calm
import redirects
import room
import stream_wire
import wire

PLACES = (('Point Lookout', 'coc PointLookoutStart'), ('Vault 101', 'coc Vault101a'), ('Capital Wasteland', 'cow Wasteland -4 8'),
          ('Rivet City Market', 'coc RCHangar'), ("Moriarty's Saloon", 'coc MegatonMoriartysSaloon'))
LIGHTS = {'off': 'light off', 'steadied': 'light on'}
SECONDS, ROUNDS, TRIES = 10, 2, 5
ROUND = ('ShineRide', 0), ('ShineYaw', 0), ('SweepYaw', 180), ('ShineDown', 0), ('SweepDown', 6), ('ShineAt', 0)


class Boxed(RuntimeError):
    pass


def row(times):
    """Pictures a second: of all, and of the slowest hundredth and thousandth taken together."""
    slowest = sorted(times, reverse=True)
    def rate(some):
        return 1000 * len(some) / sum(some)
    return rate(times), rate(slowest[:max(1, len(times) // 100)]), rate(slowest[:max(1, len(times) // 1000)]), slowest[0]


def table(rows):
    lines = [f'{"Place":20}{"Light":11}{"Average":>9}{"1% low":>9}{"0.1% low":>10}{"Slowest ms":>12}']
    lines += [f'{place:20}{LIGHTS[take]:11}{a:9.1f}{b:9.1f}{c:10.1f}{worst:12.1f}' for (place, take), (a, b, c, worst) in rows.items()]
    for take, words in LIGHTS.items():
        some = [values for (_, t), values in rows.items() if t == take]
        if some:
            a, b, c, worst = (sum(values) / len(some) for values in zip(*some))
            lines.append(f'{"All places":20}{words:11}{a:9.1f}{b:9.1f}{c:10.1f}{worst:12.1f}')
    return lines


def noted(place, folder):
    """What the game does in its long pictures here. The notes hold private places in the running game and stay on this PC."""
    stream_wire.INSTRUMENT = 'hitches'
    try:
        times = turn()
    finally:
        stream_wire.INSTRUMENT = 'timing'
    shutil.copyfile(wire.WIRE / 'hitches.txt', folder / (place.replace(' ', '-').replace("'", '') + '.txt'))
    print('Speed noted', place, *(round(v, 1) for v in row(times)), flush=True)


def turn():
    """The times of every picture of one look all round, without a message box before it."""
    for _ in range(TRIES):
        room.quiet()
        stream_wire.checked(*(f'player.AuxVarSetFlt "*FC{key}" {value}' for key, value in ROUND))
        try:
            if stream_wire.timing('start') != 'timing':
                raise RuntimeError('No frame clock')
            time.sleep(SECONDS)
            times = stream_wire.intervals(stream_wire.timing('end'))
            if wire.script('MenuMode') in ('0', '0.0'):
                return times
        finally:
            stream_wire.checked('player.AuxVarSetFlt "*FCShineAt" -1')
    raise Boxed('A message box came every time')


def run():
    rows, why = {}, os.environ.get('SPEED_WHY')
    if why:
        redirects.keep(int(wire.state()['process']), why)             # hitch_report.py names the places by it
    wanted = os.environ.get('SPEED_PLACES', '').split(',')
    for place, order in PLACES:
        if wanted != [''] and place not in wanted:
            continue
        wire.order('console', order, 60)
        time.sleep(1)
        wire.wait('loading', '0', 60)
        time.sleep(4)
        if why:
            grass_calm.show('off')
            turn()
            noted(place, Path(why))
            continue
        for take in LIGHTS:
            grass_calm.show(take)
            turn()                                      # once to fetch what stands around, and not counted
            rows[place, take] = row([t for _ in range(ROUNDS) for t in turn()])
            print('Speed', place, take, *(round(v, 1) for v in rows[place, take]), flush=True)
    if not rows:
        return
    print('\n'.join('Speed table ' + line for line in table(rows)), flush=True)
