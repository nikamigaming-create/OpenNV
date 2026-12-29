"""Bounded controller walks for a private_run simulator trial.

Center the head and turn the spectator off before starting. Call to_bag(profile)
after the doctor starts for the door. Inspect the actual view, aim down with
the headset and take the bag normally. Then call to_door(profile). Neither
call aims the headset, activates anything, replies to dialogue or takes photos.
Sight here means the game reports line of sight with the actor ahead of the
player. The actual eye image and the interaction still need a live check.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import time


CELL = 'form 00103DF9 kind 57'
NEUTRAL = ('stick l 0 0', 'stick r 0 0')

# Hand-planned walking marks, independent of the guide's current position.
# The long partition requires going west past the chair before turning south.
BED = (2257, 2315)
PACK = (2034, 1548)
EXIT = (2230, 1690)
HALL = (BED, (2220, 2250), (2080, 2150), (1930, 1990), (1810, 1850),
        (1570, 1850), (1450, 1820), (1395, 1780), (1310, 1770),
        (1300, 1610), (1560, 1590), (1850, 1590), PACK)
APPROACH = (PACK, (2080, 1645), EXIT)

# Only observations. The wire publishes the player's feet, heading and frame
# immediately before running this query. Ask for the rest in that same tick.
POLL = """ref rGuide
ref rPack
ref rKey
ref rQuest
begin function {}
    let rGuide := GetFormFromMod "FalloutNV.esm" "104C0F"
    let rPack := GetFormFromMod "OpenNV.esp" "000B19"
    let rKey := GetFormFromMod "OpenNV.esp" "001902"
    let rQuest := GetFormFromMod "FalloutNV.esm" "104C1C"
    if eval !(IsReference rGuide) || !(IsReference rPack) || !(IsFormValid rKey) || !(IsFormValid rQuest)
        return
    endif
    if (rGuide.GetParentCell) != (player.GetParentCell) || (rPack.GetParentCell) != (player.GetParentCell)
        return
    endif
    SetFunctionValue (sv_Construct "%g|%g|%g|%g|%g|%g|%g|%g|%g|%g|%g" (rGuide.GetPos X) (rGuide.GetPos Y) (rGuide.GetPos Z) (player.GetLOS rGuide) (rPack.GetPos X) (rPack.GetPos Y) (rPack.GetPos Z) (player.GetItemCount rKey) (rPack.GetItemCount rKey) (GetStage rQuest) (GetPlayerControlsDisabled 1 0 0 0 0 0 0))
end"""


@dataclass(frozen=True)
class View:
    feet: tuple[float, float]
    z: float
    yaw: float
    guide: tuple[float, float]
    visible: bool
    bag: tuple[float, float]
    keys: tuple[int, int]
    stage: int
    locked: bool


@dataclass(frozen=True)
class Walk:
    view: View
    pulses: int
    sightings: int
    reason: str


def _decode(state, reply):
    try:
        x, y, z, yaw = (float(state[k]) for k in ('x', 'y', 'z', 'facing'))
        values = tuple(map(float, reply.split('|')))
        gx, gy, gz, sight, bx, by, bz, carried, packed, stage, locked = values
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError('Missing player, actor or bag observation') from error
    if (not all(map(math.isfinite, (*values, x, y, z, yaw))) or
            sight not in (0, 1) or locked not in (0, 1) or
            not all(number.is_integer() for number in (stage, carried, packed))):
        raise RuntimeError('Bad clinic observation')
    if abs(gz - z) > 60 or abs(bz - z) > 25 or math.dist((bx, by), (2110, 1532)) > 24:
        raise RuntimeError('Wrong floor or bag position')
    return View((x, y), z, yaw, (gx, gy), bool(sight), (bx, by),
                (int(carried), int(packed)), int(stage), bool(locked))


class _Private:
    """Bind to the caller's existing disposable worker. Never open a session."""
    def __init__(self, profile):
        import eye_check
        import flat_desktop
        import flat_game
        import wire

        flat_desktop.guard()
        self.wire = wire
        self.sim = eye_check.sim
        self.folder = wire.WIRE
        self.xr = self.folder / 'xr' / 'state.json'
        root = self.folder.parent
        profile = Path(profile)
        if (self.folder.name != 'wire' or not root.name.startswith('private-wire-')
                or flat_game.HOME != root / 'organizer' or profile.parent != flat_game.HOME / 'profiles'
                or profile.name not in ('ttw', 'new-vegas')
                or any(not p.is_dir() or p.resolve() != p for p in
                       (profile, self.folder / 'in', self.folder / 'out', self.xr.parent))):
            raise RuntimeError('Expected a private worker and disposable profile')
        self.pid = int(wire.state().get('process', 0))
        if self.pid <= 0 or self.pid not in flat_game.games():
            raise RuntimeError('No owned private game')
        self.frame = 0
        self._ready()

    def _owned(self):
        if self.wire.WIRE != self.folder or self.xr.resolve() != self.xr:
            raise RuntimeError('Private wire changed')
        state = self.wire.state()
        xr = json.loads(self.xr.read_bytes())
        if state.get('process') != str(self.pid) or not isinstance(xr, dict) or xr.get('pid') != self.pid:
            raise RuntimeError('Private process changed')
        return state, xr

    def _ready(self):
        from map_focus import _simulator

        state, xr = self._owned()
        if (not self.wire.alive() or state.get('cell') != CELL or
                any(state.get(k) != '0' for k in ('main_menu', 'loading', 'any_menu'))):
            raise RuntimeError('Need live clinic gameplay outside menus')
        _simulator(self.wire)
        if any(xr['controls'].get(stick) != [0, 0] for stick in ('stickL', 'stickR')):
            raise RuntimeError('Another stick input is active')
        return state

    def observe(self):
        self._ready()
        reply = self.wire.script(POLL, 2)
        state = self._ready()
        frame = int(state.get('frame', 0))
        if frame <= self.frame:
            raise RuntimeError('Stale clinic observation')
        self.frame = frame
        return _decode(state, reply)

    def pulse(self, left, right, duration):
        if (len(left) != 2 or not math.hypot(*left) <= .62 or not abs(right) <= .85
                or not 0 < duration <= .34):
            raise ValueError('Bad walking pulse')
        self._ready()
        try:
            until = time.monotonic() + duration
            self.sim(f'stick l {left[0]:.4f} {left[1]:.4f}', f'stick r {right:.4f} 0')
            time.sleep(max(0., until - time.monotonic()))
        finally:
            # A failed acknowledgement can still mean a held stick. Release
            # even in a loading screen, but never address another process.
            try:
                self._owned()
                self.sim(*NEUTRAL)
            except (OSError, ValueError, RuntimeError):
                self._owned()
                self.sim(*NEUTRAL)
            # A command ack precedes publication on the next rendered frame.
            # Wait for our release without overwriting another input.
            end = time.monotonic() + .55
            while True:
                _, xr = self._owned()
                if all(xr['controls'].get(stick) == [0, 0] for stick in ('stickL', 'stickR')):
                    break
                if time.monotonic() >= end:
                    raise RuntimeError('No observed neutral stick release')
                time.sleep(.015)


def bearing(start, goal):
    """Clockwise game yaw from north."""
    return math.degrees(math.atan2(goal[0] - start[0], goal[1] - start[1])) % 360


def _error(target, yaw):
    return (target - yaw + 180) % 360 - 180


def _project(point, start, end):
    span = math.dist(start, end)
    dx, dy = ((b - a) / span for a, b in zip(start, end))
    step = min(span, max(0., (point[0] - start[0]) * dx + (point[1] - start[1]) * dy))
    return math.dist(point, (start[0] + step * dx, start[1] + step * dy)), step


def _progress(point, path):
    """Measure along the corridor so a visible guide cannot cut a corner."""
    best = (math.inf, 0.)
    distance = 0.
    for a, b in zip(path, path[1:]):
        gap, step = _project(point, a, b)
        best = min(best, (gap, distance + step))
        distance += math.dist(a, b)
    return best[1]


def _walk(game, route, *, follow, timeout, log, clock=time.monotonic):
    if not math.isfinite(timeout) or not 0 < timeout <= 180:
        raise ValueError('Choose a positive deadline up to three minutes')
    deadline = clock() + timeout
    mark = 1
    pulses = sightings = stalled = stalled_turns = 0
    before = None
    turning = None
    speed = 250.
    last = None
    trail = route + ((2293, 1654),)
    while clock() < deadline:
        view = game.observe()
        here = view.feet
        stamp = f'leg {mark} feet {here} z {view.z:.1f} yaw {view.yaw:.1f} guide {view.guide}'
        if last is None and math.dist(here, route[0]) > 44:
            raise RuntimeError('Wrong starting position, ' + stamp)
        last = stamp
        if abs(view.z - 7361) > 18 or _project(here, route[mark-1], route[mark])[0] > 50:
            raise RuntimeError('Left the walking corridor, ' + stamp)
        if view.keys != ((0, 1) if follow else (1, 0)):
            raise RuntimeError(f'Unexpected carried and packed keys {view.keys}, ' + stamp)
        if follow and here[1] < 1800 and here[0] > 2140:
            raise RuntimeError('Too close to the exit before collecting the key, ' + stamp)
        if not follow and view.stage in (115, 200) and math.dist(here, route[-1]) < 70:
            return Walk(view, pulses, sightings, 'native handoff')
        if view.stage != 110 or view.locked:
            raise RuntimeError(f'Clinic stage {view.stage}, movement locked {view.locked}, ' + stamp)
        if turning:
            target, angle = turning
            improvement = angle - abs(_error(target, view.yaw))
            stalled_turns = stalled_turns + 1 if improvement < 1 else 0
            if stalled_turns >= 4:
                raise RuntimeError('No turning progress, ' + stamp)
            turning = None
        if before:
            distance, duration, strength = before
            gained = distance - math.dist(here, route[mark])
            stalled = stalled + 1 if gained < 2 else 0
            if stalled >= 4:
                raise RuntimeError('No progress toward ' + str(route[mark]) + ', ' + stamp)
            if gained >= 5:
                speed = .6 * speed + .4 * max(80., min(550., gained / (duration * strength)))
            before = None
        guide = bearing(here, view.guide)
        if view.visible and abs(_error(guide, view.yaw)) <= 50:
            sightings += 1
        goal = route[mark]
        distance = math.dist(here, goal)
        final = mark == len(route) - 1
        if distance <= (12 if final else 19):
            if not final:
                if log:
                    log(stamp)
                mark += 1
                stalled = 0
                continue
            desired = bearing(here, view.bag) if follow else 122
            if abs(_error(desired, view.yaw)) <= 8:
                if follow and not sightings:
                    raise RuntimeError('No sighting of the guide, ' + stamp)
                return Walk(view, pulses, sightings, 'on foot')
            walk = False
        else:
            course = bearing(here, goal)
            walk = True
            if follow:
                lead = _progress(view.guide, trail) - _progress(here, trail)
                if lead < 86 or math.dist(here, view.guide) < 90:
                    walk = False
                desired = guide if not walk or abs(_error(guide, course)) < 50 else course
            else:
                desired = 122
        delta = _error(desired, view.yaw)
        if clock() >= deadline:
            break
        if abs(delta) > (25 if walk and follow else 8):
            game.pulse((0., 0.), math.copysign(.85, delta), min(.32, (abs(delta)-3)/110))
            turning = desired, abs(delta)
        elif walk:
            stalled_turns = 0
            strength = .61 if distance > 65 else .43
            duration = min(.34, max(.045, (distance - 6) / (speed * strength)))
            angle = math.radians(course - view.yaw)
            left = (math.sin(angle) * strength, math.cos(angle) * strength)
            game.pulse(left, 0., duration)
            before = distance, duration, strength
        else:
            # The guide is still rising or in the way. Wait with both sticks
            # released and observe again on the wire's next gameplay tick.
            continue
        pulses += 1
    raise RuntimeError('Walking deadline reached, ' + str(last))


def to_bag(profile, *, timeout=75, log=print):
    """Follow the walking guide to the duffel. The headset controls pitch."""
    return _walk(_Private(profile), HALL, follow=True, timeout=timeout, log=log)


def to_door(profile, *, timeout=20, log=print):
    """Walk to the handoff only after an observed transfer of the one key."""
    return _walk(_Private(profile), APPROACH, follow=False, timeout=timeout, log=log)
