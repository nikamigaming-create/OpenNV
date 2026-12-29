"""Bounded diagnostic for an existing private_run worker in FCVault after arrival.

check(profile) uses a card already in the duffel or an open recall. A carried
card is left alone unless deposit=True. persist=True crosses a fresh private
save boundary at the slot. No launch, travel, quest commands or inventory grants.
Each control receives two native activations. The reticle is outside this test.
"""
from pathlib import Path
import re
import secrets
import time

import dial_check
import map_focus


EXITS = (('OpenNV.esp', '001001'), ('OpenNV.esp', '001404'), ('OpenNV.esp', '000D03'))
RING = ('FCVaultRing.esp', '000800')
HELD, STORED, READY = 1, 2, 3
LIST = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList'


def _slot(profile, name):
    """Check the worker's own local-save routing before any console command."""
    saves = profile / 'saves'
    if not saves.is_dir() or saves.resolve() != saves:
        raise RuntimeError('Expected private saves')
    files = (profile / 'Fallout.ini', profile / 'settings.ini')
    if any(not p.is_file() or p.resolve() != p for p in files):
        raise RuntimeError('Missing local worker settings')
    ini, settings = (p.read_text('cp1252') for p in files)
    paths = re.findall(r'(?im)^\s*SLocalSavePath\s*=\s*(.*?)[\\/\s]*$', ini)
    local = re.findall(r'(?im)^\s*LocalSaves\s*=\s*(\w+)\s*$', settings)
    if paths != ['__MO_Saves'] or local != ['true']:
        raise RuntimeError('Private local saves are not isolated')
    if any(p.name.casefold().startswith(name.casefold()) for p in saves.iterdir()):
        raise RuntimeError('Refusing to reuse a save name')
    return tuple(saves / (name + suffix) for suffix in ('.fos', '.nvse'))


def _request(exits, stages, expected=0, action=''):
    """The same live checks protect each mutation and the read-only polls."""
    doors = []
    for mod, ref in exits:
        doors.extend([f'let rDoor := GetFormFromMod "{mod}" "{ref}"',
                      'if eval !(IsReference rDoor)', '    return', 'endif',
                      'if rDoor.GetInteractionDisabled != iLocked', '    SetFunctionValue 0',
                      '    return', 'endif'])
    return f'''ref rCard
ref rBag
ref rDoor
ref rPart
ref rCase
int iState
int iLocked
begin function {{}}
SetFunctionValue (0 - 1)
if MenuMode || (player.GetParentCell) != (GetFormFromMod "OpenNV.esp" "000800")
    return
endif
if player.AuxVarGetFlt "_FCTripOrigin" < 1 || player.AuxVarGetFlt "_FCTripOrigin" > 2 || player.AuxVarGetFlt "_FCDPacked" != 1
    return
endif
if player.AuxVarGetFlt "_FCTripPhase" || player.AuxVarGetFlt "_FCRevision" || player.AuxVarGetFlt "*FCRide" || player.AuxVarGetFlt "_FCTruckDrive"
    return
endif
if player.AuxVarGetFlt "_FCLIssued" != 1
    return
endif
if player.AuxVarGetFlt "*FCLBusy" || player.AuxVarGetFlt "*FCLNative" || player.AuxVarGetFlt "*FCLSigning"
    return
endif
let rCase := GetFormFromMod "OpenNV.esp" "001900"
if GetStage rCase != {stages[0]}
    return
endif
let rCase := GetFormFromMod "OpenNV.esp" "001901"
if GetStage rCase != {stages[1]}
    return
endif
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
let rBag := GetFormFromMod "OpenNV.esp" "000B19"
if eval !(IsFormValid rCard) || !(IsReference rBag)
    return
endif
SetFunctionValue (0 - 2)
if eval (player.GetItemCount rCard) + (rBag.GetItemCount rCard) != 1
    return
endif
let iLocked := rBag.GetItemCount rCard
let rPart := GetFormFromMod "OpenNV.esp" "000A52"
if eval !(IsReference rPart)
    return
endif
SetFunctionValue 0
if player.AuxVarGetFlt "*FCLMode" || player.AuxVarGetFlt "*FCLInspect"
    return
endif
if player.AuxVarGetFlt "_FCLTray" == 0 && player.AuxVarGetFlt "_FCLRecall" == 0
    if rPart.GetDisabled == 0
        return
    endif
    let iState := 1 + iLocked
elseif iLocked && player.AuxVarGetFlt "_FCLRecall" == 1
    if player.AuxVarGetFlt "_FCLTray" != 2 || player.AuxVarGetFlt "*FCLFeed" != 11
        return
    endif
    if eval rPart.GetDisabled || rPart.GetInteractionDisabled || !(rPart.HasLoaded3D)
        return
    endif
    let iState := 3
else
    SetFunctionValue (0 - 2)
    return
endif
SetFunctionValue (0 - 3)
{chr(10).join(doors)}
if {expected} && iState != {expected}
    return
endif
{action}
SetFunctionValue iState
end'''


def _double(ref, base):
    return f'''let rPart := GetFormFromMod "OpenNV.esp" "{ref}"
if eval !(IsReference rPart) || (rPart.GetBaseForm) != (GetFormFromMod "OpenNV.esp" "{base}")
    return
endif
if eval rPart.GetDisabled || rPart.GetInteractionDisabled || !(rPart.HasLoaded3D)
    return
endif
rPart.Activate player 1
rPart.Activate player 1'''


class _Trial:
    def __init__(self, profile):
        self.profile = Path(profile)
        self.wire, self.index = map_focus._private(self.profile)
        self.root = self.wire.WIRE
        self.pid = self.wire.state()['process']
        self.until = time.monotonic() + 130
        self.exits = EXITS
        ring = self.ask('GetModIndex "FCVaultRing.esp" < 255')
        if ring not in ('0', '1'):
            raise RuntimeError('Could not identify installed exits')
        if ring == '1':
            self.exits += (RING,)
        self.stages = tuple(int(self.ask(f'GetStage (GetFormFromMod "OpenNV.esp" "{ref}")'))
                            for ref in ('001900', '001901'))
        if self.stages[0] not in (20, 30) or self.stages[1] <= 0:
            raise RuntimeError('Finish reading the identity card and start both cases before this trial')

    def guard(self, menu=False):
        if time.monotonic() > self.until:
            raise RuntimeError('Recall trial timed out')
        if menu:
            import flat_desktop
            import flat_game
            flat_desktop.guard()
            if flat_game.HOME != self.root.parent / 'organizer' or int(self.pid) not in flat_game.games():
                raise RuntimeError('Expected the worker-owned game')
        elif map_focus._private(self.profile) != (self.wire, self.index):
            raise RuntimeError('Private worker changed')
        state = self.wire.state()
        if (self.wire.WIRE != self.root or state.get('process') != self.pid or not self.wire.alive()
                or state.get('cell') != f'form {self.index}000800 kind 57' or state.get('loading') != '0'):
            raise RuntimeError('Private game changed')

    def ask(self, code, *, menu=False):
        self.guard(menu)
        reply = self.wire.script(code, 5)
        if reply in ('does not compile', 'did not run') or reply.startswith('no answer'):
            raise RuntimeError('Private recall query failed')
        return reply

    def observe(self, expected=0):
        query = _request(self.exits, self.stages)
        for _ in range(42):
            state = int(self.ask(query))
            if state < 0:
                raise RuntimeError(f'Invalid arrival (-1), custody (-2) or exit (-3), got {state}')
            if state in (HELD, STORED, READY) and (not expected or expected == state):
                return state
            time.sleep(.16)
        raise RuntimeError(f'Exit or tray did not settle, state {state}, wanted {expected}')

    def act(self, expected, command):
        if int(self.ask(_request(self.exits, self.stages, expected, command))) != expected:
            raise RuntimeError('Custody or control changed before input')

    def verify(self):
        self.guard()
        if dial_check._identity(self.wire, 3) != self.original:
            raise RuntimeError('Signed name or portrait changed')
        self.guard()

    def pickup(self):
        self.act(READY, _double('000A52', '000A51'))
        for _ in range(42):
            if self.wire.state().get('message') == '1' and self.ask('player.AuxVarGetFlt "*FCLPaint"', menu=True) == '3':
                break
            time.sleep(.2)
        else:
            raise RuntimeError('Reader did not paint the signed portrait')
        for i in range(2):
            path = f'{LIST}/*:{i}'
            for field in ('string', 'ListItemText/string'):
                if self.ask(f'GetUIString "{path}/{field}"', menu=True) == 'Put away':
                    self.close(path, field)
                    self.observe(HELD)
                    self.verify()
                    return
        raise RuntimeError('No Put away button in the reader')

    def close(self, path, field):
        code = f'''string_var sButton
ref rCard
ref rBag
begin function {{}}
SetFunctionValue 0
if MenuMode 1001 == 0 || player.AuxVarGetFlt "*FCLMode" != 4 || player.AuxVarGetFlt "*FCLPaint" != 3
    return
endif
if (GetStage (GetFormFromMod "OpenNV.esp" "001900")) != {self.stages[0]} || player.AuxVarGetFlt "_FCLTray" || player.AuxVarGetFlt "_FCLRecall"
    return
endif
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
let rBag := GetFormFromMod "OpenNV.esp" "000B19"
if player.GetItemCount rCard != 1 || rBag.GetItemCount rCard
    return
endif
if player.AuxVarGetFlt "*FCReader" || (GetUIFloat "MessageMenu/FCVaultLicense/Portrait/alpha") != 255
    return
endif
let sButton := GetUIString "{path}/{field}"
if eval sButton == "Put away"
    ClickMenuButton "{path}"
    SetFunctionValue 1
endif
sv_Destruct sButton
end'''
        if self.ask(code, menu=True) != '1' or not self.wire.wait('any_menu', '0', 8):
            raise RuntimeError('Could not put the card away')
        time.sleep(.4)

    def console(self, action, name):
        if action not in ('save', 'load') or not re.fullmatch('FCRecall[0-9a-f]{12}', name):
            raise ValueError('Expected a fresh recall slot')
        self.observe(READY if action == 'save' else HELD)
        if action == 'save':
            _slot(self.profile, name)
        self.guard()
        command = f'{action} {name}'
        if self.wire.order('console', command, 15) != 'done: ' + command:
            raise RuntimeError(f'Private {action} failed')


def check(profile, *, deposit=False, persist=False):
    if type(deposit) is not bool or type(persist) is not bool:
        raise ValueError('Opt in with explicit boolean flags')
    trial = _Trial(profile)
    start = trial.observe()
    trial.original = dial_check._identity(trial.wire, 3)
    print('Recall diagnostic, exits', len(trial.exits), 'cases', trial.stages, flush=True)
    if start == HELD and not deposit:
        return 'One carried card. Deposit not requested, recall not proven.'
    if persist:
        name = 'FCRecall' + secrets.token_hex(6)
        pair = _slot(trial.profile, name)
    if start == HELD:
        print('Diagnostic setup, moving the signed card to the duffel', flush=True)
        trial.act(HELD, 'player.RemoveItemTarget rCard rBag 1 1')
        trial.observe(STORED)
    print('Diagnostic double activation of lever and tray', flush=True)
    trial.act(READY if start == READY else STORED, _double('000A6C', '000A6B'))
    trial.observe(READY)
    trial.verify()
    if persist:
        trial.console('save', name)
        time.sleep(4)
        if not all(p.is_file() and p.resolve() == p and p.stat().st_size > 100 for p in pair):
            raise RuntimeError('Missing private recall save or co-save')
    trial.pickup()
    if persist:
        trial.console('load', name)
        time.sleep(3)
        if not trial.wire.wait('loading', '0', 22):
            raise RuntimeError('Private recall reload timed out')
        trial.observe(READY)
        trial.verify()
        trial.pickup()
    return dict(held=1, stored=0, exits=len(trial.exits), same_photo=True, reloaded=persist)
