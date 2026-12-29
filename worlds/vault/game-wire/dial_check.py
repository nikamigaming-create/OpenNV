"""Private physical counter trial. Call between portrait() and dials(), outside a take.

initial(profile) aims in flat first person. Use method='xr' for simulator A,
or 'keys' only in the existing opt-in private input worker.
signed(profile, method='xr') expects the arrival owner to have started a physical
correction in the same vault. It leaves a different complete draft at the lever.
method='direct' is only a diagnostic. Never retry a failed input with Activate.
No game launch, saves, recording or persistent writes by this director.
"""
import base64
import hashlib
import math
import os
import time


STAND = (-319., -1748.)
FIVES = (5,) * 7
RESET = 7


def _button(slot):
    # World centres of the separate collision shapes, not the hinge positions.
    if slot == RESET:
        return '000A77', '000A76', (-345.72, -1653.56, 59.36)
    if slot not in range(7):
        raise ValueError('No such switch')
    return f'{0xA64 + slot:06X}', '000A63', (-337. + 6 * slot, -1652.59, 59.36)


def _plan(correction, original):
    if correction:
        yield RESET, FIVES, 5
    for score in range(6, 11):
        yield 0, (score,) + (5,) * 6, 10 - score
    # Empty pool at a lower counter, then a ten with points still available.
    yield 6, (10, 5, 5, 5, 5, 5, 1), 4
    yield 0, (1, 5, 5, 5, 5, 5, 1), 13
    yield 3, (1, 5, 5, 6, 5, 5, 1), 12
    yield 6, (1, 5, 5, 6, 5, 5, 2), 11
    yield RESET, FIVES, 5
    if correction:
        keys = (0, 4, 4, 6, 6) if tuple(original) != (6, 5, 5, 5, 7, 5, 7) else (1, 2, 2, 5, 5)
        draft = list(FIVES)
        for i, key in enumerate(keys):
            draft[key] += 1
            yield key, tuple(draft), 4 - i


def _angles(eye, target):
    x, y, z = (a - b for a, b in zip(target, eye))
    return math.degrees(math.atan2(x, y)), math.degrees(math.atan2(-z, math.hypot(x, y)))


def _xr(feet, target, side, down):
    # The hand ray points sixty degrees below the simulated grip (kit.point).
    def pose(x, h, back, tilt):
        eye = (feet[0] + 70*x, feet[1] - 70*back, feet[2] + 70*h)
        yaw, pitch = _angles(eye, target)
        return f'{x} {h} {back} {-yaw-side:.3f} {tilt-pitch-down:.3f} 0'

    hand = pose(.20, 1.35, -.35, 60.)
    return ('spectator off', 'head pose ' + pose(0., 1.32, -.16, 0.),
            'hand r grip pose ' + hand, 'hand r aim pose ' + hand)


def _ready(mode):
    return f'''if MenuMode || (player.GetParentCell) != (GetFormFromMod "OpenNV.esp" "000800")
    return
endif
if player.AuxVarGetFlt "*FCLMode" != {mode} || player.AuxVarGetFlt "_FCLIssued" != {int(mode == 3)}
    return
endif
if player.AuxVarGetFlt "*FCLReassign" != {int(mode == 3)} || player.AuxVarGetFlt "*FCLConfirm"
    return
endif
if player.AuxVarGetFlt "*FCLBusy" || player.AuxVarGetFlt "*FCLHeld" || player.AuxVarGetFlt "*FCLRedraw"
    return
endif
if player.AuxVarGetFlt "*FCLNative" || player.AuxVarGetFlt "*FCLPhoto" || player.AuxVarGetFlt "*FCLSigning"
    return
endif
if player.AuxVarGetFlt "_FCLTray" || player.AuxVarGetFlt "*FCLInspect" || player.AuxVarGetFlt "*FCLError"
    return
endif'''


def _use(mode, slot, method):
    ref, base, _ = _button(slot)
    check = '' if method == 'direct' else '''if GetCrosshairRef != rButton || IsControlPressed 5
    return
endif'''
    action = ''
    if method == 'direct':
        action = 'rButton.Activate player 1'
    elif method in ('tap', 'keys'):
        action = '''if IsControlDisabled 5 || (GetControl 5) < 1 || (GetControl 5) > 254
    return
endif'''
        if method == 'tap':
            action += '\nTapControl 5'
    elif method != 'xr':
        raise ValueError('Expected tap, keys, xr or explicit diagnostic direct')
    return f'''ref rButton
begin function {{}}
SetFunctionValue 0
{_ready(mode)}
let rButton := GetFormFromMod "OpenNV.esp" "{ref}"
if IsFormValid rButton == 0 || (rButton.GetBaseForm) != (GetFormFromMod "OpenNV.esp" "{base}")
    return
endif
if eval rButton.GetDisabled || rButton.GetInteractionDisabled || !(rButton.HasLoaded3D)
    return
endif
{check}
{action}
SetFunctionValue {'(GetControl 5)' if method == 'keys' else '1'}
end'''


def _readback(mode, scores, left, photo, *, previous=None):
    """One tick reads both the draft and the nine painted windows after DialPaint."""
    lines = ['ref rWindow', 'begin function {}', 'SetFunctionValue 0', _ready(mode),
             'SetFunctionValue 2',
             f'if player.AuxVarGetFlt "*FCLPhotoState" != {photo} || player.AuxVarSize "*FCLDraft" != 7',
             '    return', 'endif']
    if mode == 1:
        lines.extend(['if player.AuxVarSize "*FCLApplicant" == 0 || player.AuxVarGetRef "*FCLFace" != player.GetRace',
                      '    return', 'endif'])
    if previous is not None or mode == 1:
        lines.extend([f'if player.AuxVarGetFlt "*FCLTested" != {int(left == 0)}', '    return', 'endif'])
    lines.extend(['SetFunctionValue 3', f'if player.AuxVarGetFlt "*FCLPoints" != {left}', '    return', 'endif'])
    for i, digit in enumerate((*scores, *divmod(left, 10))):
        lines.append(f'SetFunctionValue {10+i}')
        if i < 7:
            lines.extend([f'if player.AuxVarGetFlt "*FCLDraft" {i} != {digit}', '    return', 'endif'])
        lines.extend([f'let rWindow := GetFormFromMod "OpenNV.esp" "{0xA98+i:06X}"',
                      f'if eval !(rWindow.HasLoaded3D) || (rWindow.GetNifBlockFlag "FCLDial{digit}" 0) != 0',
                      '    return', 'endif'])
        if previous is not None and previous[i] != digit:
            lines.extend([f'if eval (rWindow.GetNifBlockFlag "FCLDial{previous[i]}" 0) != 1',
                          '    return', 'endif'])
    return '\n'.join(lines + ['SetFunctionValue 1', 'end'])


def _identity(wire, mode):
    """Compare privately in memory. Never print names or portrait data."""
    field = '_FCLName' if mode == 3 else '*FCLApplicant'
    name = wire.script(f'player.AuxVarGetStr "{field}"', 4)
    if not name or name in ('nothing', '<no name>'):
        raise RuntimeError('Missing license name')
    if mode == 1:
        return name, wire.script('player.AuxVarGetRef "*FCLFace"', 4)
    count = int(wire.script('player.AuxVarSize "_FCLPhotoData"', 4))
    if not 1 <= count <= 48:
        raise RuntimeError('Missing signed photo')
    data = ''.join(wire.script(f'player.AuxVarGetStr "_FCLPhotoData" {i}', 4) for i in range(count))
    if not data.startswith('J1:') or not base64.b64decode(data[3:], validate=True):
        raise RuntimeError('Invalid signed photo')
    return name, hashlib.sha256(data.encode('ascii')).digest()


class _Pass:
    def __init__(self, profile, method, mode):
        if method not in ('tap', 'keys', 'xr', 'direct'):
            raise ValueError('Expected tap, keys, xr or explicit diagnostic direct')
        import map_focus
        self.profile, self.method, self.mode = profile, method, mode
        self.focus = map_focus
        self.wire, self.index = map_focus._private(profile)
        self.pid = self.wire.state()['process']
        self.offset = (0., 0.)
        self.previous = None
        self.aimed = None
        self.deadline = time.monotonic() + 100

    def guard(self):
        if time.monotonic() > self.deadline:
            raise RuntimeError('Dial check timed out')
        wire, index = self.focus._private(self.profile)
        if wire is not self.wire or index != self.index or wire.state().get('process') != self.pid:
            raise RuntimeError('Private game changed during the trial')

    def aim(self, slot):
        ref, _, target = _button(slot)
        wire = self.wire
        wanted = f'form {self.index}{ref} kind 58'
        here = wire.state()
        feet = tuple(float(here[k]) for k in 'xyz')
        if not (math.dist(feet[:2], STAND) <= 8 and -5 <= feet[2] <= 12):
            raise RuntimeError(f'Expected the original cabinet stand, found {feet}')
        if self.aimed == ref and wire.script('GetCrosshairRef', 3) == wanted:
            return
        yaw, pitch = _angles((*feet[:2], feet[2] + 115.5), target)
        # Stance changes the eye height. Search with the reticle only, never by
        # blindly pressing the neighbouring switch. Reuse the successful offset.
        candidates = [self.offset, (0., 0.)]
        candidates.extend((0., d*s) for d in (1.55, 3.1, 4.8, 6.5, 8.2, 10.) for s in (-1, 1))
        candidates.extend((s, self.offset[1]+d) for s in (-1.8, 1.8) for d in (0., -2., 2.))
        for side, down in dict.fromkeys(candidates):
            self.guard()
            if self.method == 'xr':
                self.focus._simulator(wire)
                if wire.headset(*_xr(feet, target, side, down)) is not True:
                    raise RuntimeError('Simulator pose was not acknowledged')
                time.sleep(.12)
            else:
                self.focus._pose(wire, f'player.SetAngle Z {(yaw+side)%360:.4f}\nplayer.SetAngle X {pitch+down:.4f}')
            seen = wire.script('GetCrosshairRef', 3)
            if seen == wanted:
                self.offset = side, down
                self.aimed = ref
                return
        raise RuntimeError(f'Reticle missed {ref}, last saw {seen}. No input sent.')

    def press(self, slot):
        self.guard()
        ref = _button(slot)[0]
        if self.method != 'direct':
            self.aim(slot)
        if self.method == 'xr':
            self.focus._simulator(self.wire)
        if self.method == 'keys':
            self.focus._keyboard(self.wire, '')
        self.guard()
        result = self.wire.script(_use(self.mode, slot, self.method), 4)
        if self.method == 'keys' and result.isdigit() and 0 < int(result) < 255:
            print('DIAL private input', self.focus._sample(self.wire, result), flush=True)
        elif result != '1':
            raise RuntimeError(f'Use on {ref} refused or unacknowledged. Do not retry.')
        if self.method == 'xr':
            if self.wire.headset('btn a press 150') is not True:
                raise RuntimeError('Simulator A unacknowledged. Do not retry.')
            time.sleep(.22)

    def verify(self, scores, left, photo):
        check = _readback(self.mode, scores, left, photo, previous=self.previous)
        for _ in range(22):
            result = self.wire.script(check, 4)
            if result == '1':
                self.previous = (*scores, *divmod(left, 10))
                return
            if not result.isdigit():
                break
            time.sleep(.1)
        raise RuntimeError(f'Desk failed to settle at {scores}, {left} left. Check {result} '
                           '(0 busy/state, 2 photo/tested, 3 points, 10..18 switch or window).')

    def run(self):
        import machine_wire as desk
        mode, wire = self.mode, self.wire
        method = {'xr': 'reticle + simulator A', 'tap': 'reticle + TapControl 5',
                  'keys': 'reticle + private bound Use',
                  'direct': 'DIAGNOSTIC Activate, real input not proven'}[self.method]
        print('DIAL BEGIN', 'signed' if mode == 3 else 'initial', method, flush=True)
        if self.method == 'keys':
            if os.getenv('FC_PRIVATE_KEYS') != 'activate' or os.getenv('FC_RT_PHASE'):
                raise RuntimeError('Expected the opt-in private flat input worker')
            report = wire.order('key-state', '', 4).split()
            if not {'installed=1', 'guard=1', 'notified=1', 'held=0'} <= set(report):
                raise RuntimeError('Private bound Use is unavailable')
        original = tuple(desk.current())
        before = tuple(desk.score('_FCLScores')) if mode == 3 else None
        draft = tuple(desk.score('*FCLDraft')) if mode == 3 else FIVES
        left = 40 - sum(draft)
        if len(draft) != 7 or not all(1 <= x <= 10 for x in draft) or left < 0:
            raise RuntimeError('Invalid starting budget')
        photo = int(desk.value('*FCLPhotoState'))
        if mode == 1 and photo not in (1, 5):
            raise RuntimeError('Wait for the unsigned photo to be ready')
        self.verify(draft, left, photo)
        identity = _identity(wire, mode)
        angles = None
        if self.method in ('tap', 'keys'):
            if wire.script('IsPC1stPerson', 3) != '1':
                raise RuntimeError('Need flat first person for the reticle')
            angles = [float(wire.script('player.GetAngle ' + k, 3)) for k in 'ZX']
        try:
            for slot, draft, left in _plan(mode == 3, original):
                self.press(slot)
                self.verify(draft, left, photo)
                print('DIAL', method, _button(slot)[0], draft, 'left', left, flush=True)
            self.guard()
            if self.method == 'xr':
                self.focus._simulator(wire)
            if _identity(wire, mode) != identity or tuple(desk.current()) != original:
                raise RuntimeError('Identity or actor changed before signing')
            if mode == 3 and (tuple(desk.score('_FCLScores')) != before or draft == original):
                raise RuntimeError('Signed scores changed early or no change proposed')
            evidence = ('signed bytes unchanged' if mode == 3 else
                        'photo state and race unchanged, unsigned pixels not proven')
            print('DIAL END', method, evidence, flush=True)
            return list(draft)
        finally:
            if angles is not None:
                self.guard()
                yaw, pitch = angles
                x = f'(0 - {-pitch})' if pitch < 0 else str(pitch)
                self.focus._pose(wire, f'player.SetAngle Z {yaw%360}\nplayer.SetAngle X {x}')


def initial(profile, *, method='tap'):
    """After the application photo. End with seven fives and five points left."""
    return _Pass(profile, method, 1).run()


def signed(profile, *, method='tap'):
    """After arrival opens *FCLReassign. End ready for the caller's lever pull."""
    return _Pass(profile, method, 3).run()
