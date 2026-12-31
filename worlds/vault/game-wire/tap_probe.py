"""One xNVSE-bound Use observation in the disposable flat dispatch trial.

In use_wire, stage mods['TapProbe'] = prepare(root), then run(profile, status)
after trip.load. Require FC_PRIVATE_KEYS=observe and FC_TAP_PROBE=1. A pass
here exercises a scripted tap. Only the separate raw trial can prove the
private keyboard adapter delivered a key.
"""
import os
from pathlib import Path
import re
import time

import map_focus


FRAMES = 16
UDF = 'FCUseProbe/Sample.txt'
FLAGS = ('game', 'raw', 'script', 'use', 'menu', 'job', 'together', 'released')

# This callback observes only. It cannot send input, even if a wire response
# goes missing. Count across both gameplay and menu ticks. The wire formats
# numbers with four significant figures, so 16 * 256 + 255 fits exactly.
SAMPLE = f'''int iKey
int iTick
int iSeen
int iNow
int iGame
int iRaw
int iScript
int iUse
begin function {{}}
let iKey := player.AuxVarGetFlt "*_FCTapBound"
let iTick := player.AuxVarGetFlt "*_FCTapTick"
if iKey < 1 || iKey > 254 || iTick < 0 || (GetControl 5) != iKey || GetController
    player.AuxVarSetFlt "*_FCTapTick" -1
    SetGameMainLoopCallback (GetCurrentScript) 0
    return
endif
let iGame := IsKeyPressed iKey 1
let iRaw := IsKeyPressed iKey 2
let iScript := IsKeyPressed iKey 4
let iUse := IsControlPressed 5
let iNow := iGame + 2 * iRaw + 4 * iScript + 8 * iUse
let iTick := iTick + 1
if player.AuxVarGetFlt "*_FCTapIssued" == 0
    if iNow || MenuMode || iTick >= 900
        player.AuxVarSetFlt "*_FCTapTick" -1
        SetGameMainLoopCallback (GetCurrentScript) 0
        return
    endif
    player.AuxVarSetFlt "*_FCTapTick" iTick
    return
endif
let iSeen := player.AuxVarGetFlt "*_FCTapSeen"
if iGame && iScript && iUse
    let iSeen := iSeen | 64
elseif iNow == 0
    if eval (iSeen & 64)
        let iSeen := iSeen | 128
    endif
endif
if MenuMode
    let iSeen := iSeen | 16
endif
if MenuMode 1001 && player.AuxVarGetFlt "_FCTripPhase" == 1 && player.AuxVarGetFlt "*FCTripPage" == 1 && player.AuxVarGetFlt "_FCTripTo" == 1
    let iSeen := iSeen | 32
endif
let iSeen := iSeen | iNow
player.AuxVarSetFlt "*_FCTapSeen" iSeen
player.AuxVarSetFlt "*_FCTapTick" iTick
if iTick >= {FRAMES}
    SetGameMainLoopCallback (GetCurrentScript) 0
endif
end
'''


def _opt_in():
    if (os.getenv('FC_PRIVATE_KEYS') != 'observe' or os.getenv('FC_TAP_PROBE') != '1'
            or os.getenv('FC_RT_PHASE') or os.getenv('FC_PRIVATE_RENDERER')):
        raise RuntimeError('Expected only the private flat observation trial')


def prepare(root):
    """Stage just the passive observer, exclusively in a fresh worker."""
    import flat_desktop
    import wire

    _opt_in()
    flat_desktop.guard()
    if (not re.fullmatch(r'private-wire-[a-z0-9_]+', root.name)
            or root.parent.name != 'local' or wire.WIRE != root / 'wire'
            or any(not p.is_dir() or p.resolve() != p for p in
                   (root / 'game', wire.WIRE / 'in', wire.WIRE / 'out'))):
        raise RuntimeError('Expected the private wire staging directory')
    overlay = root / 'tap-probe'
    overlay.mkdir()
    target = overlay / 'NVSE/user_defined_functions' / UDF
    target.parent.mkdir(parents=True)
    with target.open('x', encoding='ascii') as stream:
        stream.write(SAMPLE)
    return overlay


def _arm(key):
    return f'''ref rWatch
begin function {{}}
SetFunctionValue 0
if player.AuxVarSize "*_FCTapBound" || player.AuxVarSize "*_FCTapTick" || player.AuxVarSize "*_FCTapIssued" || player.AuxVarSize "*_FCTapSeen"
    return
endif
SetFunctionValue -1
let rWatch := CompileScript "{UDF}"
if IsFormValid rWatch == 0
    return
endif
SetFunctionValue -2
if SetGameMainLoopCallback rWatch
    return
endif
player.AuxVarSetFlt "*_FCTapBound" {key}
SetGameMainLoopCallback rWatch 1 1 3
SetFunctionValue 1
end'''


def _issue(key):
    # Repeat the map checks inside the tap's own game tick.
    plate = map_focus.PLATES[map_focus.MOJAVE]
    return f'''ref rPlate
ref rCard
begin function {{}}
SetFunctionValue 0
if player.AuxVarGetFlt "*_FCTapTick" < 1 || player.AuxVarGetFlt "*_FCTapBound" != {key} || player.AuxVarGetFlt "*_FCTapIssued"
    return
endif
SetFunctionValue -1
if MenuMode || IsPC1stPerson == 0 || (player.GetParentCell) != (GetFormFromMod "OpenNV.esp" "000800")
    return
endif
SetFunctionValue -2
let rPlate := GetFormFromMod "OpenNV.esp" "{plate.ref}"
if IsFormValid rPlate == 0 || GetCrosshairRef != rPlate || (rPlate.GetBaseForm) != (GetFormFromMod "OpenNV.esp" "{plate.base}")
    return
endif
SetFunctionValue -3
if eval rPlate.GetDisabled || rPlate.GetInteractionDisabled || !(rPlate.HasLoaded3D)
    return
endif
SetFunctionValue -4
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
if player.AuxVarGetFlt "_FCLIssued" != 1 || player.GetItemCount rCard != 1 || player.AuxVarGetFlt "_FCLTray"
    return
endif
if player.AuxVarGetFlt "*FCLMode" || player.AuxVarGetFlt "*FCLNew" || player.AuxVarGetFlt "*FCLInspect"
    return
endif
SetFunctionValue -5
if player.AuxVarGetFlt "_FCTripPhase" || player.AuxVarGetFlt "_FCTripOrigin" || player.AuxVarGetFlt "*FCRide" || player.AuxVarGetFlt "*FCKitPlace"
    return
endif
SetFunctionValue -6
if GetController || (GetControl 5) != {key} || IsControlDisabled 5 || IsControlPressed 5 || IsKeyDisabled {key} || IsKeyPressed {key} 7
    return
endif
player.AuxVarSetFlt "*_FCTapTick" 0
player.AuxVarSetFlt "*_FCTapIssued" 1
TapKey {key}
SetFunctionValue 1
end'''


READ = '(player.AuxVarGetFlt "*_FCTapTick") * 256 + (player.AuxVarGetFlt "*_FCTapSeen")'
STOP = f'''begin function {{}}
SetGameMainLoopCallback (CompileScript "{UDF}") 0
SetFunctionValue 1
end'''
JOB = '''begin function {}
SetFunctionValue 0
if MenuMode 1001 && player.AuxVarGetFlt "_FCTripPhase" == 1 && player.AuxVarGetFlt "*FCTripPage" == 1
    SetFunctionValue (player.AuxVarGetFlt "_FCTripTo")
endif
end'''


def _check(state):
    if (state.get('installed') != 1 or state.get('guard') != 1
            or any(state.get(k) != 0 for k in
                   ('notified', 'held', 'pulses', 'key', 'delivered', 'expired', 'rejected'))
            or state.get('polls', -1) < 0 or state.get('neutral') != state['polls']
            or state.get('other', -1) < 0):
        raise RuntimeError('Expected a clean observer in this private worker')


def _sample(wire):
    deadline = time.monotonic() + 5
    ticks = seen = 0
    while time.monotonic() < deadline:
        answer = wire.script(READ, 2)
        if not answer.isdigit():
            raise RuntimeError(f'Observer stopped or invalid: {answer}')
        count, flags = divmod(int(answer), 256)
        if not ticks <= count <= FRAMES or flags & seen != seen:
            raise RuntimeError('Inconsistent observer sample')
        ticks, seen = count, flags
        if ticks == FRAMES:
            break
        time.sleep(.05)
    bits = {name: (seen >> bit) & 1 for bit, name in enumerate(FLAGS)}
    print('Dispatch input TapKey frames', ticks, bits, flush=True)
    if ticks != FRAMES:
        raise RuntimeError('Frame observer timed out')
    return bits


def run(profile, status):
    """Use once after trip.load. Supply use_wire.status for the native counters."""
    import boxes

    _opt_in()
    if Path(profile).name != 'ttw':
        raise RuntimeError('Expected the private signed dispatch fixture')
    wire, _ = map_focus._private(profile)
    observer = wire.WIRE.parent / 'tap-probe/NVSE/user_defined_functions' / UDF
    if (observer.resolve() != observer or not observer.is_file()
            or observer.read_text('ascii') != SAMPLE):
        raise RuntimeError('Expected our freshly staged callback')
    _check(status())
    print('Reticle', map_focus.focus(profile, map_focus.MOJAVE), flush=True)
    wire, key = map_focus._binding(profile, map_focus.MOJAVE)
    if not key.isascii() or not key.isdecimal() or not 0 < int(key) < 255:
        raise RuntimeError('Expected the bound Use key')
    armed = wire.script(_arm(key), 4)
    if armed != '1':
        raise RuntimeError(f'Could not arm a fresh frame observer ({armed}, 0 stale, -1 compile, -2 busy)')
    try:
        before = status()
        _check(before)
        map_focus._binding(profile, map_focus.MOJAVE, expected=key)
        issued = wire.script(_issue(key), 4)
        if issued != '1':
            raise RuntimeError(f'Observer warm-up or final Use checks failed ({issued}, 0 warm-up, '
                               '-1 cell, -2 target, -3 interaction, -4 license, -5 trip, -6 input)')
        bits = _sample(wire)
    finally:
        if wire.script(STOP, 4) != '1':
            raise RuntimeError('Could not disarm the private frame observer')
    after = status()
    _check(after)
    if any(after[k] < before[k] for k in ('polls', 'other')):
        raise RuntimeError('Private observation counters reset')
    result = wire.script(JOB, 4)
    print('Dispatch input key', key, 'poll delta', after['polls'] - before['polls'],
          'other delta', after['other'] - before['other'], 'dispatch', result, flush=True)
    if result != '1' or 'Take the load' not in boxes.buttons():
        raise RuntimeError('Scripted Use did not open the expected job')
    if bits['raw'] or not all(bits[k] for k in ('game', 'script', 'use', 'together', 'released')):
        raise RuntimeError('Scripted Use edge and release not isolated')
    print('Bound Use via xNVSE TapKey opened the job, raw key delivery not tested', flush=True)
    return bits
