"""Observe the native nursery in a private flat or simulator worker.

Call probe() once per new CG01 stage. Its repr is numeric. The current
instructions and the separate, possibly unrelated HUD notice are available
in memory only. Never add these strings to a source file or a fixture.

Only follow() requests input. Use it once at stage 10 in a centered private
simulator. The single displayed native objective must identify a single live
target. The measured approach ends when the stage, target or permission to
move changes. Reaching a position does not count as completing a stage.
"""
from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import time

from follow_actor import _Private


# One wire tick for the stage, current objectives and eligible target. Quest
# objective indices and quest stages are different numbers. Query the active
# entries, including on a quest the player hasn't selected for tracking.
STATUS = '''let sState := sv_Construct "%g|%g|%g|%g|%g|%g|%g|%g|%g|%g|%g|%g" (GetStage CG01) (GetQuestRunning CG01) (GetActiveMenuMode) (GetPlayerControlsDisabled 1 0 0 0 0 0 0) (GetPlayerControlsDisabled 0 0 0 0 1 0 0) (player.GetScale) (player.IsChild) (player.IsMoving) (player.AuxVarGetFlt "_FCTripPhase") (player.AuxVarGetFlt "_FCTripTo") (player.AuxVarGetFlt "_FCEastStep") (player.AuxVarGetFlt "_FCEastRecord")'''

POLL = f'''string_var sState
string_var sList
string_var sTarget
array_var aJobs
array_var aRefs
int iJobs
int iAt
int iIndex
int iRefs
int iSame
int iDad
float fHeight
ref rGoal
begin function {{}}
    {STATUS}
    let sList := "-"
    let sTarget := "-"
    let aJobs := GetQuestObjectives CG01 0
    if eval aJobs
        let iJobs := ar_Size aJobs
    endif
    while iAt < iJobs
        let iIndex := aJobs[iAt]
        let iRefs := 0
        let aRefs := GetObjectiveTargets CG01 iIndex
        if eval aRefs
            let iRefs := ar_Size aRefs
        endif
        let sList := sv_Construct "%z,%g:%g" sList iIndex iRefs
        if iJobs == 1 && iRefs == 1
            let rGoal := aRefs[0]
            if eval IsReference rGoal
                let iSame := (rGoal.GetParentCell) == (player.GetParentCell)
                let iDad := rGoal == CG01DadRef
                let fHeight := (rGoal.GetPos Z) - (player.GetPos Z)
                let sTarget := sv_Construct "%i,%g,%g,%g,%g,%g,%g,%g" rGoal iSame iDad (rGoal.GetDisabled) (player.GetDistance rGoal) (player.GetHeadingAngle rGoal) fHeight (player.GetLOS rGoal)
            endif
        endif
        let iAt += 1
    loop
    SetFunctionValue (sv_Construct "%z|%z|%z" sState sList sTarget)
    sv_Destruct sState sList sTarget
end'''

# Keep the core measurements available even if objective enumeration is
# unavailable. A partial probe never authorizes stick input.
BASIC = f'''string_var sState
begin function {{}}
    {STATUS}
    SetFunctionValue (sv_Construct "%z|-|-" sState)
    sv_Destruct sState
end'''

ACTOR = '''int iSame
begin function {}
    let iSame := (CG01DadRef.GetParentCell) == (player.GetParentCell)
    SetFunctionValue (sv_Construct "%g|%g|%g|%g|%g|%g|%g|%g|%g|%g|%g|%g" (GetStage CG01) iSame (CG01DadRef.GetDisabled) (CG01DadRef.GetDead) (CG01DadRef.IsTalking) (CG01DadRef.IsMoving) (CG01DadRef.GetSitting) (CG01DadRef.GetCurrentAIPackage) (CG01DadRef.GetCurrentAIProcedure) (player.GetDistance CG01DadRef) (player.GetHeadingAngle CG01DadRef) (player.GetLOS CG01DadRef))
end'''

JOURNAL = '''int iStage
int iTracked
begin function {}
    let iStage := GetStage CG01
    let iTracked := (GetActiveQuest) == CG01
    SetFunctionValue (sv_Construct "%g|%g|%g|%g|%g" iStage (GetStageDone CG01 iStage) (GetQuestObjectiveCount CG01) (GetQuestCompleted CG01) iTracked)
end'''


@dataclass(frozen=True)
class Target:
    reference: str
    same_cell: int
    father: int
    disabled: int
    distance: float
    heading: float
    dz: float
    visible: int


@dataclass(frozen=True)
class Native:
    stage: int
    running: int
    menu: int
    move_locked: int
    look_locked: int
    scale: float
    child: int
    moving: int
    phase: int
    destination: int
    step: int
    admission: int
    objectives: tuple[tuple[int, int], ...]
    target: Target | None


@dataclass(frozen=True)
class Actor:
    stage: int
    same_cell: int
    disabled: int
    dead: int
    talking: int
    moving: int
    sitting: int
    package: int
    procedure: int
    distance: float
    heading: float
    visible: int


@dataclass(frozen=True)
class Journal:
    stage: int
    entered: int
    total_objectives: int
    complete: int
    tracked: int


@dataclass(frozen=True)
class Probe:
    native: Native
    cell: str
    actor: Actor | None
    journal: Journal | None
    issues: tuple[str, ...]
    instructions: dict[int, str] = field(repr=False)
    hud: str = field(repr=False)


@dataclass(frozen=True)
class Result:
    reason: str
    pulses: int
    native: Native


def _numbers(values, floats=()):
    result = []
    for i, value in enumerate(values):
        number = float(value)
        if not math.isfinite(number) or i not in floats and not number.is_integer():
            raise ValueError('Bad observation')
        result.append(number if i in floats else int(number))
    return result


def _native(reply):
    parts = reply.split('|')
    if len(parts) != 14:
        raise ValueError('Missing native observation')
    fields = _numbers(parts[:12], (5,))
    if any(fields[i] not in (0, 1) for i in (1, 3, 4, 6, 7)) or fields[5] <= 0:
        raise ValueError('Invalid control state')
    prefix, *items = parts[12].split(',')
    if prefix != '-' or any(not re.fullmatch(r'[0-9]+:[0-9]+', item) for item in items):
        raise ValueError('Bad objective list')
    goals = tuple(tuple(map(int, item.split(':'))) for item in items)
    if len(set(i for i, _ in goals)) != len(goals):
        raise ValueError('Repeated objective')
    target = None
    if parts[13] != '-':
        code, *data = parts[13].split(',')
        if (len(data) != 7 or len(goals) != 1 or goals[0][1] != 1
                or not re.fullmatch('[0-9A-Fa-f]{8}', code) or int(code, 16) == 0):
            raise ValueError('Ambiguous objective target')
        target = Target(code, *_numbers(data, (3, 4, 5)))
        if (target.distance < 0 or abs(target.heading) > 180
                or any(n not in (0, 1) for n in (target.same_cell, target.father, target.disabled, target.visible))):
            raise ValueError('Bad target observation')
    return Native(*fields, goals, target)


def _profile(profile):
    import wire
    expected = wire.WIRE.parent / 'organizer/profiles/ttw'
    if profile is not None and Path(profile) != expected:
        raise RuntimeError('Expected the private TTW profile')
    return expected


def _reader(profile):
    import flat_desktop
    import flat_game
    import wire

    flat_desktop.guard()
    folder = wire.WIRE
    root = folder.parent
    if (folder.name != 'wire' or not root.name.startswith('private-wire-')
            or flat_game.HOME != root / 'organizer'
            or any(not path.is_dir() or path.resolve() != path
                   for path in (_profile(profile), folder / 'in', folder / 'out'))):
        raise RuntimeError('Expected an isolated worker')
    pid = int(wire.state().get('process', 0))
    if pid <= 0 or pid not in flat_game.games():
        raise RuntimeError('No owned private game')
    cell = wire.state().get('cell', '')

    def query(text):
        def check():
            state = wire.state()
            if (wire.WIRE != folder or not wire.alive() or state.get('process') != str(pid)
                    or state.get('cell') != cell or state.get('loading') != '0'):
                raise RuntimeError('Private worker changed or loading')

        check()
        value = wire.script(text, 2)
        check()
        return value

    return cell, query


def _notice(answer):
    if answer in ('nothing', '0', 'does not compile', 'did not run') or answer.startswith('no answer:'):
        return ''
    return answer


def probe(profile=None):
    """Read in a flat or XR worker. No simulator or controller is required."""
    cell, query = _reader(profile)
    issues = []
    try:
        native = _native(query(POLL))
    except ValueError:
        native = _native(query(BASIC))
        issues.append('objective query unavailable')
    instructions = {}
    for index, _ in native.objectives:
        answer = query(f'''begin function {{}}
if GetStage CG01 == {native.stage} && GetObjectiveDisplayed CG01 {index} && GetObjectiveCompleted CG01 {index} == 0
    SetFunctionValue (GetObjectiveText CG01 {index})
endif
end''')
        if text := _notice(answer):
            instructions[index] = text
        else:
            issues.append(f'objective {index} changed or has no text')
    hud = _notice(query('GetUIString "HUDMainMenu/Messages/*:1/string"'))
    try:
        values = _numbers(query(ACTOR).split('|'), (9, 10))
        if len(values) != 12:
            raise ValueError('Missing actor')
        actor = Actor(*values)
        if actor.stage != native.stage:
            issues.append('stage advanced during probe')
    except ValueError:
        actor = None
        issues.append('actor query unavailable')
    try:
        values = _numbers(query(JOURNAL).split('|'))
        if len(values) != 5:
            raise ValueError('Missing journal')
        journal = Journal(*values)
        if journal.stage != native.stage:
            issues.append('journal advanced during probe')
    except ValueError:
        journal = None
        issues.append('journal query unavailable')
    return Probe(native, cell, actor, journal, tuple(issues), instructions, hud)


class _Nursery(_Private):
    """Reuse the private stick release and PID guard, pin this worker's cell."""
    cell = None

    def _ready(self):
        from map_focus import _simulator

        state, xr = self._owned()
        if self.cell is None:
            self.cell = state.get('cell', '')
        if (not self.wire.alive() or not re.fullmatch('form [0-9A-F]{8} kind 57', self.cell)
                or state.get('cell') != self.cell
                or any(state.get(k) != '0' for k in ('main_menu', 'loading', 'any_menu'))):
            raise RuntimeError('Need live nursery gameplay outside menus')
        _simulator(self.wire)
        if any(xr['controls'].get(key) != [0, 0] for key in ('stickL', 'stickR')):
            raise RuntimeError('Another stick input is active')
        return state

    def observe(self):
        self._ready()
        native = _native(self.wire.script(POLL, 2))
        frame = int(self._ready().get('frame', 0))
        if frame <= self.frame:
            raise RuntimeError('Stale nursery observation')
        self.frame = frame
        return native


def _stop(view, first):
    if view.stage != 10:
        return 'native stage changed'
    if not view.running or (view.phase, view.destination, view.step, view.admission) != (8, 2, 3, 1):
        return 'outside the signed nursery handoff'
    if view.menu or view.move_locked or view.look_locked:
        return 'native controls unavailable'
    target = view.target
    if not target:
        return 'no unique objective target'
    if (view.objectives != first.objectives or target.reference != first.target.reference):
        return 'objective changed'
    if not target.same_cell or target.disabled or abs(target.dz) > 52 or target.distance > 750:
        return 'target outside the room approach'
    if target.distance <= 86:
        return 'near objective'
    if not target.visible and abs(target.heading) <= 18:
        return 'target occluded'
    return None


def _follow(game, timeout, clock=time.monotonic):
    if not math.isfinite(timeout) or not 0 < timeout <= 45:
        raise ValueError('Expected a positive timeout up to 45 seconds')
    deadline = clock() + timeout
    first = view = game.observe()
    pulses = stalled = 0
    while True:
        if reason := _stop(view, first):
            return Result(reason, pulses, view)
        if clock() >= deadline:
            return Result('deadline', pulses, view)
        goal = view.target
        turning = abs(goal.heading) > 18
        if turning:
            game.pulse((0., 0.), math.copysign(.75, goal.heading), min(.25, (abs(goal.heading) - 6) / 110))
        else:
            angle = math.radians(goal.heading)
            left = (.48 * math.sin(angle), .48 * math.cos(angle))
            game.pulse(left, 0., min(.26, max(.055, (goal.distance - 82) / 155)))
        pulses += 1
        view = game.observe()
        if reason := _stop(view, first):
            return Result(reason, pulses, view)
        gained = (abs(goal.heading) - abs(view.target.heading) if turning
                  else goal.distance - view.target.distance)
        stalled = stalled + 1 if gained < 1 else 0
        if stalled >= 4:
            return Result('no walking or turning progress', pulses, view)


def follow(profile=None, *, timeout=18):
    """Approach the first live native goal in the simulator, then release."""
    return _follow(_Nursery(_profile(profile)), timeout)
