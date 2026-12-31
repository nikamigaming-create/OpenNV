"""Read the Capital adult handoff in a private flat or simulator worker.

Print 'Diagnostic adult', probe(profile, at='wake') on a new CG04 stage.
Use live for intermediate observations, preflight after chart acceptance,
bag with the reticle on the duffel, exit after leaving the cave. No stage,
inventory, input or settings writes. Issues are diagnostic, never authority
to advance a quest. Never export a name, dialogue line or photo.
"""
from dataclasses import dataclass
import re

import nursery_walk


def _aux(*fields):
    return {key: f'player.AuxVarGetFlt "{name}"' for key, name in fields}


STATS = ('Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck')
LOCKS = ('move', 'pip', 'fight', 'pov', 'look', 'rollover', 'sneak')
FORMS = ('race', 'signedRace', 'cell', 'bagCell')
DECIMALS = ('scale', 'distance', 'heading', 'reach')
CHECKS = ('live', 'preflight', 'wake', 'bag', 'exit')

# Keep signed and actual values on one wire tick. Form IDs are formatted
# as eight hexadecimal digits, avoiding the wire's four-digit number limit.
CORE = {
    'trip': _aux(('phase', '_FCTripPhase'), ('to', '_FCTripTo'), ('origin', '_FCTripOrigin'),
                 ('draw', '_FCTripDraw'), ('scene', '_FCTripScene'), ('choice', '_FCTripChoice'),
                 ('family', '_FCTripFamily'), ('read', '_FCReaderDone'), ('review', '_FCReviewedAt'),
                 ('record', '_FCEastRecord'), ('step', '_FCEastStep'), ('gate', '*FCEastGate')),
    'quests': {**{label + suffix: f'{cmd} {quest}'
                  for label, quest in (('birth', 'rBirth'), ('cg01', 'CG01'), ('cg02', 'CG02'),
                                       ('cg03', 'CG03'), ('cg04', 'CG04'), ('main', 'rMain'))
                  for cmd, suffix in (('GetStage', ''), ('GetQuestRunning', 'Run'))},
               'wake2': 'GetStageDone CG04 2', 'exit200': 'GetStageDone CG04 200',
               'escaped': 'GetQuestCompleted CG04', 'mainDone': 'GetQuestCompleted rMain',
               'goal40': 'GetObjectiveDisplayed rMain 40'},
    'driver': {'cell': 'rCell', 'race': 'rRace', 'signedRace': 'rSigned', 'sameName': 'iMatch',
               'child': 'player.IsChild', 'scale': 'player.GetScale', 'inside': 'player.IsInInterior',
               'card': 'player.GetItemCount rCard', 'photo': 'player.AuxVarSize "_FCLPhotoData"',
               'scores': 'player.AuxVarSize "_FCLScores"', 'issued': 'player.AuxVarGetFlt "_FCLIssued"',
               'tray': 'player.AuxVarGetFlt "_FCLTray"',
               'raceSlot': 'GetModIndex "FCPlayableRaces.esp"', 'chosen': 'player.AuxVarGetFlt "_FCRaceChosen"'},
    'signed': {stat: f'player.AuxVarGetFlt "_FCLScores" {i}' for i, stat in enumerate(STATS)},
    'actual': {stat: 'player.GetBaseAV ' + stat for stat in STATS},
    'controls': {'menu': 'GetActiveMenuMode', 'dc': 'bInDCWasteland', 'nv': 'bInNVWasteland',
                 'controller': 'GetController', 'useOff': 'IsControlDisabled 5',
                 **{key: 'GetPlayerControlsDisabled ' + ' '.join(str(int(i == n)) for n in range(7))
                    for i, key in enumerate(LOCKS)}},
}
IDENTITY = '''ref rBirth
ref rMain
ref rCard
ref rCell
ref rRace
ref rSigned
int iMatch
string_var sName
string_var sLive
begin function {}
let rBirth := GetFormFromMod "FalloutNV.esm" "01F388"
let rMain := GetFormFromMod "Fallout3.esm" "014E87"
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
if eval !rBirth || !rMain || !rCard || (GetModIndex "TaleOfTwoWastelands.esm") == 255
    return
endif
let rCell := player.GetParentCell
let rRace := player.GetRace
let rSigned := player.AuxVarGetRef "_FCLRace"
let sName := player.AuxVarGetStr "_FCLName"
let sLive := player.GetName
if eval (sv_Length sName) > 0 && sName != "<no name>" && sName == sLive
    let iMatch := 1
endif
sv_Destruct sName sLive'''

# Avoid position, LOS or AI calls on unloaded references. A distance of -1
# explicitly distinguishes an unavailable reading from a zero-distance hit.
NEAR = {'stage': 'GetStage CG04', 'same': 'iSame', 'loaded': 'iLoaded',
        'disabled': 'rTarget.GetDisabled', 'distance': 'fDistance', 'heading': 'fHeading',
        'visible': 'iLOS'}
LOCATION = '''ref rTarget
int iSame
int iLoaded
int iLOS
float fDistance
float fHeading
begin function {}
let rTarget := TARGET
if eval !(IsReference rTarget)
    return
endif
let iSame := (player.GetParentCell) == (rTarget.GetParentCell)
let iLoaded := rTarget.HasLoaded3D
let fDistance := -1
if iSame && iLoaded
    let fDistance := player.GetDistance rTarget
    let fHeading := player.GetHeadingAngle rTarget
    let iLOS := player.GetLOS rTarget
endif'''

ACTOR = {'actor': {**NEAR, 'dead': 'rTarget.GetDead', 'talking': 'iTalk', 'moving': 'iMove',
                   'package': 'iPackage', 'procedure': 'iProcedure'}}
WAKE = '''int iTalk
int iMove
int iPackage
int iProcedure
''' + LOCATION.replace('TARGET', 'CG04AmataRef') + '''
let iPackage := -1
let iProcedure := -1
if iSame && iLoaded
    let iTalk := rTarget.IsTalking
    let iMove := rTarget.IsMoving
    let iPackage := rTarget.GetCurrentAIPackage
    let iProcedure := rTarget.GetCurrentAIProcedure
endif'''

BAG = {
    'bag': {**NEAR, 'bagCell': 'rBagCell', 'blocked': 'rTarget.GetInteractionDisabled',
            'aim': 'iAim', 'reach': 'GetNumericGameSetting "iActivatePickLength"'},
    'kit': {**_aux(('packed', '_FCDPacked'), ('place', '*FCKitPlace'), ('state', '*FCKit')),
            'storedCard': 'rTarget.GetItemCount rCard', 'storedKey': 'rTarget.GetItemCount rKey',
            'carriedKey': 'player.GetItemCount rKey', 'birthNote': 'rTarget.GetItemCount rBorn'},
    'device': {'pip': 'player.GetItemCount rPip', 'pipOn': 'player.GetEquipped rPip',
               'glove': 'player.GetItemCount rGlove', 'gloveOn': 'player.GetEquipped rGlove'},
}
PACK = '''ref rBagCell
ref rCard
ref rKey
ref rBorn
ref rPip
ref rGlove
int iAim
''' + LOCATION.replace('TARGET', 'GetFormFromMod "OpenNV.esp" "000B19"') + '''
let rBagCell := rTarget.GetParentCell
let rCard := GetFormFromMod "OpenNV.esp" "000A50"
let rKey := GetFormFromMod "OpenNV.esp" "001902"
let rBorn := GetFormFromMod "OpenNV.esp" "000B1D"
let rPip := GetFormFromMod "FalloutNV.esm" "015038"
let rGlove := GetFormFromMod "FalloutNV.esm" "025B83"
if eval !rCard || !rKey || !rBorn || !rPip || !rGlove
    return
endif
let iAim := (GetCrosshairRef) == rTarget'''


def _script(setup, rows):
    names = ['sRow' + str(i) for i in range(len(rows))]
    lines = ['string_var ' + name for name in names] + [setup]
    for name, fields in zip(names, rows.values()):
        fmt = ','.join('%i' if key in FORMS else '%g' for key in fields)
        args = ' '.join(expr if key in FORMS else f'({expr})' for key, expr in fields.items())
        lines.append(f'let {name} := sv_Construct "{fmt}" {args}')
    fmt = '|'.join('%z' for _ in names)
    args = ' '.join(names)
    lines.extend((f'SetFunctionValue (sv_Construct "{fmt}" {args})', 'sv_Destruct ' + args, 'end'))
    return '\n'.join(lines)


def _parse(answer, layout):
    parts = answer.split('|')
    if len(parts) != len(layout):
        raise ValueError('Incomplete adult observation')
    rows = {}
    for (name, fields), part in zip(layout.items(), parts):
        values = part.split(',')
        if len(values) != len(fields):
            raise ValueError('Missing numeric observation')
        rows[name] = {}
        for key, raw in zip(fields, values):
            if key in FORMS:
                if not re.fullmatch('[0-9A-Fa-f]{8}', raw):
                    raise ValueError('Invalid form observation')
                value = raw.upper()
            else:
                if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', raw):
                    raise ValueError('Non-numeric adult observation')
                value, = nursery_walk._numbers([raw], (0,) if key in DECIMALS else ())
            rows[name][key] = value
    return rows


def _issues(rows, at):
    trip, q, who, locks = (rows[n] for n in ('trip', 'quests', 'driver', 'controls'))
    if (trip['to'] != 2 or trip['record'] != 2 or trip['draw'] not in (1, 2)
            or trip['choice'] not in (1, 2) or trip['scene'] != trip['draw'] + 2
            or trip['family'] not in range(4) or (trip['family'] == 0 and trip['scene'] == 3)):
        yield 'expected an adult Capital admission'
    if trip['read'] != 1 or trip['review'] != 2:
        yield 'license reading or final review missing'
    if trip['phase'] < 0:
        yield 'trip rejected'
    if any(q[k] or q[k + 'Run'] for k in ('birth', 'cg01', 'cg02', 'cg03')):
        yield 'earlier native opening active or staged'
    # The race plugin tests reference scale and running CG03 as well as
    # IsChild. Its paired youth forms sit sixteen slots above the adults.
    race = int(who['race'], 16)
    local = race & 0xFFFFFF
    paired = who['raceSlot'] != 255 and (race >> 24) == who['raceSlot']
    young = paired and (0x810 <= local <= 0x81F or local in (0x930, 0x931))
    if who['child'] or who['scale'] < .999 or q['cg03Run'] or young:
        yield 'adult body not established'
    elif trip['family'] == 0 and abs(who['scale'] - 1) > .01:
        yield 'unexpected human reference scale'
    if trip['family'] and (not paired or who['chosen'] != 1):
        yield 'playable race or saved selection missing'
    if who['race'] == '00000000' or who['race'] != who['signedRace'] or who['sameName'] != 1:
        yield 'signed name or race mismatch'
    if who['card'] != 1 or who['issued'] != 1 or who['tray'] or who['photo'] <= 0:
        yield 'signed card or photo missing or ambiguous'
    scores = rows['signed'].values()
    if (who['scores'] != 7 or sum(scores) != 40 or not all(1 <= n <= 10 for n in scores)
            or rows['signed'] != rows['actual']):
        yield 'signed base values invalid or changed'
    for name in ('actor', 'bag'):
        if name not in rows:
            yield name + ' unavailable'
        elif rows[name]['stage'] != q['cg04']:
            yield 'stage changed at ' + name + ' reading'
    if at == 'preflight':
        if trip['phase'] != 7 or trip['origin'] or trip['step'] or locks['menu']:
            yield 'not at initial admission handoff'
        if any(q[k] for k in ('cg04', 'cg04Run', 'wake2', 'exit200', 'escaped', 'main', 'mainRun', 'mainDone')):
            yield 'native Capital story already started'
    if at in ('wake', 'bag', 'exit') and (locks['dc'] != 1 or locks['nv']):
        yield 'region flags not set for Capital'
    if at == 'wake':
        if q['cg04Run'] != 1 or not 2 <= q['cg04'] < 200 or q['escaped']:
            yield 'adult escape sequence not running'
        actor = rows.get('actor')
        if actor and (not actor['same'] or not actor['loaded'] or actor['disabled'] or actor['dead']):
            yield 'wake actor not present'
    if kit := rows.get('kit'):
        if kit['storedCard']:
            yield 'card also in bag'
        if at == 'preflight' and any(kit[k] for k in ('packed', 'place', 'storedKey', 'carriedKey')):
            yield 'kit or key already transferred'
        if at in ('bag', 'exit'):
            if (kit['packed'] != 1 or kit['place'] != 2
                    or (kit['storedKey'], kit['carriedKey']) not in ((0, 1), (1, 0))):
                yield 'expected one packed Capital kit and key'
            if kit['birthNote']:
                yield 'birth note in adult bag'
    if at == 'bag' and (bag := rows.get('bag')):
        if (bag['same'] != 1 or bag['bagCell'] != who['cell'] or bag['loaded'] != 1
                or locks['menu'] or locks['useOff'] or bag['disabled'] or bag['blocked']
                or bag['reach'] <= 0 or not 0 <= bag['distance'] <= bag['reach'] or not bag['aim']):
            yield 'duffel interaction preconditions unmet'
    if at == 'exit':
        if trip['phase'] or trip['origin'] != 2 or who['inside']:
            yield 'exterior handoff incomplete'
        if q['cg04'] != 200 or not q['exit200'] or not q['escaped'] or not (q['mainRun'] or q['mainDone']):
            yield 'escape completion or main quest missing'
        if locks['menu'] or locks['useOff'] or any(locks[k] for k in LOCKS):
            yield 'menu or player controls still locked'
        if 'device' not in rows or any(n != 1 for n in rows['device'].values()):
            yield 'wrist equipment missing, duplicated or unequipped'


@dataclass(frozen=True)
class Probe:
    at: str
    rows: dict
    issues: tuple[str, ...]


def probe(profile=None, *, at='live'):
    """Observe only. Retry on another tick if the private worker changes cells."""
    if at not in CHECKS:
        raise ValueError('Unknown adult observation point')
    cell, query = nursery_walk._reader(profile)
    rows = _parse(query(_script(IDENTITY, CORE)), CORE)
    if cell != 'form ' + rows['driver']['cell'] + ' kind 57':
        raise RuntimeError('Cell changed during adult observation')
    for setup, layout in ((WAKE, ACTOR), (PACK, BAG)):
        try:
            rows.update(_parse(query(_script(setup, layout)), layout))
        except ValueError:
            # Keep independent observations available but flag the failed row.
            pass
    return Probe(at, rows, tuple(_issues(rows, at)))
