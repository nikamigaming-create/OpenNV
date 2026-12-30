"""Drive a double bend or a bridge and its exit with the private keyboard adapter.

This is a test operator only. World state comes from Drivables and the game.
The survey is used to aim, measure lane error, and choose when to stop. No
position, orientation, speed, held input or camera is forced by a game script.
"""
from dataclasses import dataclass
from pathlib import Path
import math
import statistics
import sys
import time

import private_keys
import room
import wire


@dataclass(frozen=True)
class Course:
    # Each entry is an actual socket, from atlas.trunk in west-east order.
    # Sample the centre line at 16-unit intervals, much closer than one tire.
    north: float
    points: tuple
    offset: float
    south: float
    bridge: float | None = None
    delivery: bool = False

    @classmethod
    def survey(cls, *, over_water=False, stop=None):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        try:
            import numpy as np
            from worlds.crosscountry import atlas, highway
        finally:
            sys.path.pop(0)
        span = next(s for s in highway.layout() if not over_water or s.region.bridge is not None)
        bridge = span.region.bridge if over_water else None
        parts = list(atlas.trunk(span.region))
        curves = [p for p in parts if p.a != p.b and (bridge is None or p.north < bridge)]
        first, last = curves[0], next(p for p in curves[1:] if p.b == curves[0].a)
        # The span starts on the low straight before its climb.
        north = first.north + 2048 if bridge is None else bridge + 9728
        south = last.south - 2048
        if stop is not None:
            if bridge is not None or not span.east + 4096 < stop < last.south + span.middle - 2048:
                raise ValueError('Expected a stop beyond both bends')
            north = span.west - span.middle
            south = stop - span.middle + 180
        y = np.arange(north, south - 4096 - 1, -16)
        x = np.full_like(y, np.nan, dtype=float)
        for p in parts:
            hit = (y >= p.south) & (y <= p.north)
            if not np.any(hit):
                continue
            progress = (p.north - y[hit]) / (p.north - p.south)
            x[hit] = p.a + (p.b - p.a) * atlas.turn_fraction(p, progress)
        if not np.isfinite(x).all() or first.start != last.end:
            raise RuntimeError('No continuous double bend')
        if bridge is None:
            if np.ptp(x) < 1000:
                raise RuntimeError('No full double bend')
            height = first.start
        else:
            approach = next(p for p in parts if p.south <= north - 2048 <= p.north)
            height = approach.start
            if (approach.end != height or first.start - height != 512 or
                    np.ptp(x) < atlas.STEP or first.north != bridge - 2560):
                raise RuntimeError('Expected level approach, complete climb, deck and two turns')
        return cls(north + span.middle, tuple(x.tolist()), height, south + span.middle,
                   None if bridge is None else bridge + span.middle, stop is not None)

    @property
    def stage(self):
        return f'{self.points[0]:g} {self.north - 2048 + 620} {self.offset + 45}'

    def road(self, y):
        pos = (self.north - y) / 16
        index = math.floor(pos)
        if not 0 <= index < len(self.points) - 1:
            raise RuntimeError(f'Off the surveyed section at {y}')
        return self.points[index] + (pos - index) * (self.points[index+1] - self.points[index])


def wrap(angle):
    return (angle + 180.) % 360. - 180.


def steer(course, x, y, heading, speed, yaw_rate):
    # Preview about one second of road, lead the return to centre, then
    # coast or tap the accelerator between steering corrections.
    look = max(400., min(680., speed * 72.))
    target = 90 + math.degrees(math.atan2(x - course.road(y - look), look))
    error = wrap(target - heading - yaw_rate * .24)
    if abs(error) > 2.5 and speed > 3:
        return 3 if error > 0 else 2
    target_speed = 7.4
    if course.delivery:
        # Leave room to brake for a bend or service stop. Do not read
        # ahead past the last surveyed point.
        target_speed = min(19., math.sqrt(3.5**2 + 2. * 3.1 * max(0., y - course.south) / 70.))
        for distance in range(320, 4801, 160):
            if y - distance < course.south:
                break
            if abs(course.road(y - distance) - course.road(y)) > 28:
                target_speed = min(target_speed, math.sqrt(7.4**2 + 2. * 3.1 * max(0, distance - 840) / 70.))
                break
    if course.bridge is not None:
        # Brake progressively before turning off the far side. Speeds
        # from Drivables are metres/second, survey positions are game units.
        remaining = max(0., (y - course.bridge + 2050.) / 70.)
        target_speed = min(21., math.sqrt(target_speed**2 + 2. * 3.8 * remaining))
    if speed < target_speed:
        return 0
    if speed > target_speed + 1.8:
        return 1
    return None


SAMPLE = 'FCRoadTest/Bend.txt'
REPORT = 'FCRoadCourse.txt'
LIMIT = 6200


def prepare(bare):
    # The general operator polls once every quarter second. That's too
    # slow to release the wheel after a bend. Observe each game update.
    dest = bare / 'nvse/user_defined_functions' / SAMPLE
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('x', encoding='ascii') as output:
        output.write(f'''int iFrame
ref rCar
begin function {{}}
    let rCar := player.AuxVarGetRef "*FCCompare"
    let iFrame := player.AuxVarGetFlt "*FCCourse"
    if eval iFrame < 0 || iFrame >= {LIMIT} || !(IsReference rCar) || !(rCar.HasLoaded3D)
        SetGameMainLoopCallback (GetCurrentScript) 0
        player.AuxVarSetFlt "*FCCourse" -1
        return
    endif
    let iFrame += 1
    player.AuxVarSetFlt "*FCCourse" iFrame
    WriteStringToFile "{REPORT}" 1 "%.0f %.3f %.3f %.3f %.3f %.3f %.0f %.0f %.0f" iFrame (rCar.GetPos X) (rCar.GetPos Y) (rCar.GetAngle Z) (rCar.DrvGetVehicleSpeed) (rCar.DrvGetVehicleCondition) (player.GetDead) (player.AuxVarGetFlt "_FCHighway") (IsPC1stPerson)
end
''')


class Observer:
    def __init__(self, *, phase=0):
        self.phase = phase
        self.at = 0
        self.ticks = 0
        self.path = private_keys.private_game() / REPORT
        self.buffer = b''

    def begin(self):
        if self.path.exists() or self.path.resolve() != self.path:
            raise ValueError('Expected a fresh private course report')
        if room.do('player.AuxVarSetFlt "*FCCourse" 0', f'let rWatch := CompileScript "{SAMPLE}"',
                   'SetGameMainLoopCallback rWatch 1 1 1', refs='ref rWatch\n') != '1':
            raise RuntimeError('No steering observation')

    def poll(self, *, closed=False):
        try:
            with self.path.open('rb') as handle:
                handle.seek(self.at)
                self.buffer += handle.read(8192)
                self.at = handle.tell()
        except (FileNotFoundError, PermissionError):
            return []
        if self.at > 1024 * 1024:
            raise RuntimeError('Course log limit')
        # WriteStringToFile separates entries with newlines. The final
        # row may have no trailing newline. Consume it only after removing
        # the callback, then validate every field and the exact tick count.
        rows = self.buffer.split(b'\n')
        self.buffer = b'' if closed and rows[-1] else rows.pop()
        answer = []
        for line in rows:
            sample = list(map(float, line.split()))
            self.ticks += 1
            if (len(sample) != 9 or sample[0] != self.ticks or not all(map(math.isfinite, sample))
                    or sample[6:] != [0., self.phase, 1.]):
                raise RuntimeError(f'Invalid sample, driver or view at {self.ticks} {sample}')
            answer.append(sample[1:6])
        return answer

    def close(self):
        if room.do(f'let rWatch := CompileScript "{SAMPLE}"',
                   'SetGameMainLoopCallback rWatch 0', refs='ref rWatch\n') != '1':
            raise RuntimeError('Could not end course observation')
        ticks = int(float(wire.script('player.AuxVarGetFlt "*FCCourse"')))
        self.poll(closed=True)
        if self.buffer or ticks != self.ticks or self.ticks >= LIMIT:
            raise RuntimeError(f'Incomplete course trace {self.ticks} of {ticks}')


def drive(course, on_vehicle, controls, mounted):
    sampler = Observer(phase=7 if course.delivery else 0)
    sampler.begin()
    start = last = time.monotonic()
    previous = None
    yaw_rate = 0.
    keys = set()
    positions = []
    errors = []
    speeds = []
    cells = set()
    current = None
    try:
        while True:
            now = time.monotonic()
            if now - start > (92 if course.delivery else 55) or now - last > 1.:
                raise RuntimeError('Bend stalled or lost the game')
            if now - last < .06:
                time.sleep(.004)
                continue
            samples = sampler.poll()
            if not samples:
                time.sleep(.004)
                continue
            for x, y, angle, speed, condition in samples:
                want = course.road(y)
                error = abs(x - want)
                positions.append((x, y))
                errors.append(error)
                speeds.append(speed)
                if error > 260 or condition < 99.:
                    raise RuntimeError(f'Off course or damaged at {x}, {y}, {condition}')
            state = wire.state()
            if not state.keys() >= {'loading', 'world', 'cell'}:
                time.sleep(.01)
                state = wire.state()
            if state.get('loading') != '0' or '000800 kind 65' not in state.get('world', ''):
                raise RuntimeError('Lost the active exterior')
            cells.add(state['cell'])
            if previous is not None:
                yaw_rate = .35 * yaw_rate + .65 * wrap(angle - previous) / max(.01, now - last)
            previous, last = angle, now
            if (len(positions) - 1) % 96 < len(samples):
                print('Bend', *(round(v, 2) for v in (now-start, x, y, want, angle, yaw_rate, speed)), flush=True)
            if y <= course.south:
                break
            action = steer(course, x, y, angle, speed, yaw_rate)
            if action != current:
                private_keys.set_key(controls[action] if action is not None else 0)
                current = action
                keys.add(action)
    finally:
        private_keys.set_key(0)
        sampler.close()
    with private_keys.held(controls[1]):
        for _ in range(24):
            if float(on_vehicle('rCar.DrvGetVehicleSpeed')) < .5:
                break
    end_speed = float(on_vehicle('rCar.DrvGetVehicleSpeed'))
    xs = [p[0] for p in positions]
    print('Highway Bend elapsed, samples, cells, lateral excursion, median / max error, peak / end speed',
          round(last-start, 2), len(positions), len(cells), round(max(xs)-min(xs), 2),
          round(statistics.median(errors), 2), round(max(errors), 2), round(max(speeds), 2), end_speed,
          flush=True)
    if course.bridge is None:
        if max(xs) - min(xs) < 960:
            raise RuntimeError('Did not traverse both bends')
    else:
        # One lane change out and one back, on the opposite bank. It is
        # possible to cross the bridge and still drive straight off the road.
        deck = [s for (_, y), s in zip(positions, speeds, strict=True) if abs(y - course.bridge) <= 2400]
        if (len(deck) < 60 or max(deck) < 15. or abs(xs[-1] - xs[0]) > 90. or
                max(abs(x - xs[0]) + abs(x - xs[-1]) for x in xs) < 960):
            raise RuntimeError('Incomplete bridge approach or return to lane')
    if (not {0, 2, 3} <= keys or not mounted() or len(cells) < 4 or len(positions) < 120
            or max(errors) + 122 > 230 or end_speed > 1.):
        raise RuntimeError('Full bend, tire clearance and braking not established')
