"""High Water in one disposable private game. Never changes desktop input or player health.

The hurt and boat cases use the live helm from the start of the story. The squad
case stages the boat at the raft, then checks the game's own landing and rejoin.
"""
import os
from pathlib import Path
import time

import private_keys
import machine_wire as desk
import room
import wire

LOCAL = Path(__file__).resolve().parents[1]
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
PLUGINS = ('HighWater.esp',)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
CASE = os.environ.get('FC_WATER')
MIAMI = 'HWMiami'
GLADES = 'HWGlades'


def prepare(root):
    mod = LOCAL / 'high-water/mod'
    keys = LOCAL.parents[1] / 'ttwvr-seated-controls/build/test-picture'
    if not (mod / PLUGINS[0]).is_file() or not (keys / 'NVSE/Plugins/FCTestPicture.dll').is_file():
        raise FileNotFoundError('Missing High Water or private keyboard')
    return {'High Water': mod, 'Test keyboard': keys}


def say(*words):
    print('Water', *words, flush=True)


def act(*lines, refs=''):
    if room.do(*lines, refs=refs) != '1':
        raise RuntimeError('Failed water trial setup')


def ask(expr):
    return float(wire.script(expr, 8))


def status(name):
    return ask(f'player.AuxVarGetFlt "{name}"')


def wait_for(name, test, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        state = wire.state()
        if state and state.get('loading') == '0' and test():
            return
        time.sleep(.2)
    raise RuntimeError(f'{name} failed {wire.state()}')


def check_driver(world):
    if (ask('player.GetDead') or ask('player.GetAV Health') <= 0
            or ask('player.GetInWorldspace ' + world) != 1):
        raise RuntimeError(f'Lost driver in {world}: {wire.state()}')


def look(label):
    dressed = ask('player.GetEquipped (GetFormFromMod "FalloutNV.esm" "1264FE")')
    if not dressed:
        raise RuntimeError('Reinforced leather not equipped')
    say(label, 'leather equipped', 'z', ask('player.GetPos Z'), 'in water', ask('player.IsInWater'))
    if os.environ.get('FC_DIAGNOSTICS') == 'current-water':
        act('ToggleFirstPerson 0')
        try:
            time.sleep(1.5)
            desk.diagnostic_frame('water-' + label)
        finally:
            act('ToggleFirstPerson 1')


def visit(world, point):
    say('diagnostic arrival', world, point)
    act('player.MoveToCell ' + world + ' ' + ' '.join(map(str, point)))
    wait_for(world, lambda: ask('player.GetInWorldspace ' + world) == 1, 25)
    check_driver(world)


def compile_scripts():
    for family, files in (('HighWater', 'Away Begin Loose Story Land Guard Nest Helm Ride Drive'),
                          ('FCSquad', 'Rest Home Watch Tick Join Leave Post')):
        for name in files.split():
            body = f'ref rCall\nbegin function {{}}\nlet rCall := CompileScript "{family}/{name}.txt"\n'
            if wire.script(body + 'SetFunctionValue (IsFormValid rCall)\nend') != '1':
                raise RuntimeError(f'Cannot compile {family}/{name}.txt')
    say('story and squad functions compiled')


def at_sea():
    wait_for('seat and crew', lambda: status('*HWSeated') == 1 and status('_HWAboard') == 3, 36)
    if ask('player.AuxVarSize "*HWBoat"') != 1 or ask('GetGlobalValue TimeScale') != 1:
        raise RuntimeError('Missing attachment or clock')
    check_driver(MIAMI)
    say('seated with three', 'health', ask('player.GetAV Health'), 'beat', status('_HWBeat'), wire.state())


def hurt():
    """Sample the actual player over the original six second run, without tuning gravity or health."""
    query = '''ref rBoat
array_var aSeat
float fX
float fY
float fZ
float fError
begin function {}
let rBoat := player.AuxVarGetRef "*HWBoat"
let aSeat := rBoat.GetNifBlockTranslation "Seat" 1 0
if eval (ar_Size aSeat) != 3
    return
endif
let fX := (player.GetPos X) - aSeat[0]
let fY := (player.GetPos Y) - aSeat[1]
let fZ := (player.GetPos Z) - aSeat[2]
let fError := (fX * fX + fY * fY + fZ * fZ) ^ 0.5
SetFunctionValue ("" + $(player.GetAV Health) + " " + $(player.GetFallTimeElapsed) + " " + $(player.GetPos Y) + " " + $(player.GetDead) + " " + $fError)
end'''
    health = ask('player.GetAV Health')
    start = ask('player.GetPos Y')
    samples = []
    with private_keys.held(private_keys.binding(0)):
        end = time.monotonic() + 6
        while time.monotonic() < end:
            reading = tuple(map(float, wire.script(query, 5).split()))
            if len(reading) != 5:
                raise RuntimeError('Missing seat telemetry')
            samples.append(reading)
            if reading[3]:
                break
    time.sleep(2)
    if not samples:
        raise RuntimeError('No moving seat observations')
    lowest = min(min(row[0] for row in samples), ask('player.GetAV Health'))
    fall = max(row[1] for row in samples)
    distance = samples[-1][2] - start
    error = max(row[4] for row in samples)
    say('forward for six seconds', len(samples), 'samples, health', health, 'lowest', lowest,
        'longest fall', fall, 'advance', round(distance, 1), 'maximum seat error', error)
    check_driver(MIAMI)
    if len(samples) < 12 or lowest < health - .5 or distance < 500 or error > 35 or status('*HWSeated') != 1:
        raise RuntimeError('Driver hurt, lost or not travelling in the boat')


def leave(scale):
    act('let rCall := CompileScript "FCSquad/Rest.txt"', 'Call rCall 1',
        'let rCall := CompileScript "HighWater/Away.txt"', 'Call rCall', refs='ref rCall\n')
    visit('WastelandNV', (-67600, 3000, 8600))
    time.sleep(6)
    check_driver('WastelandNV')
    if (status('*HWSeated') or ask('player.AuxVarSize "*HWBoat"') or status('*HWHere')
            or ask('GetGlobalValue TimeScale') != scale):
        raise RuntimeError('Stale boat binding or clock outside Miami')
    say('released at Goodsprings', 'time scale', scale, 'health', ask('player.GetAV Health'))


def squad(when, active):
    actors = []
    for n in range(3):
        info = wire.script(f'''ref rMate
ref rHome
int iHere
begin function {{}}
let rMate := player.AuxVarGetRef "_HWMate" {n}
if eval !(IsReference rMate)
    return
endif
let rHome := CompileScript "FCSquad/Home.txt"
let iHere := Call rHome rMate rMate
if eval !(rMate.GetInWorldspace HWMiami) && !(rMate.GetInWorldspace HWGlades)
    let iHere := 0
endif
SetFunctionValue ("" + $(rMate.GetPlayerTeammate) + " " + $iHere + " " + $(rMate.GetDead) + " " + $(rMate.GetDisabled) + " " + $(rMate.GetDistance player))
end''')
        member, home, dead, disabled, distance = map(float, info.split())
        say(when, n, 'teammate', member, 'in own land', home, 'distance', distance)
        if member != int(active) or home != 1 or dead or disabled or (active and distance > 2500):
            raise RuntimeError(f'Squad member {n} in wrong state at {when}')
        actor = wire.script(f'player.AuxVarGetRef "_HWMate" {n}')
        if not actor.startswith('form ') or actor != wire.script(f'player.AuxVarGetRef "_FCSquad" {n}'):
            raise RuntimeError(f'Wrong squad identity at {when}')
        actors.append(actor)
    if len(set(actors)) != 3 or status('_FCSqRest') != int(not active):
        raise RuntimeError(f'Wrong squad membership at {when}')
    return actors


def run(profile):
    if CASE not in ('hurt', 'boat', 'squad', 'door'):
        raise ValueError(CASE)
    room.enter('Goodsprings')
    compile_scripts()
    scale = ask('GetGlobalValue TimeScale')
    say(CASE, 'mortal, collision on, tgm off, diagnostic leather and arrival')
    act('SetInCharGen 0', 'ToggleFirstPerson 1', 'let rArmour := GetFormFromMod "FalloutNV.esm" "1264FE"',
        'player.AddItem rArmour 1 1', 'player.EquipItem rArmour 0 1', refs='ref rArmour\n')
    visit(MIAMI, (210, -7000, 60))
    at_sea()
    if CASE == 'squad':
        say('staging boat at raft, story ride skipped')
        act('let rBoat := player.AuxVarGetRef "*HWBoat"', 'player.AuxVarSetFlt "_HWBeat" 4',
            'rBoat.SetPosEx -330 1610 4', refs='ref rBoat\n')
        wait_for('landing', lambda: status('_HWBeat') >= 5 and not status('*HWSeated'), 20)
        time.sleep(3)
        team = squad('raft', True)
        look('raft')
        visit(GLADES, (-3800, 7400, 60))
        time.sleep(8)
        if squad('Glades', True) != team:
            raise RuntimeError('Lost the original squad in the Glades')
        look('glades')
        leave(scale)
        if squad('away', False) != team:
            raise RuntimeError('Replaced squad at home')
        visit(MIAMI, (-455, 1590, 60))
        time.sleep(10)
        if squad('back', True) != team:
            raise RuntimeError('Replaced the squad on return')
        look('return')
    elif CASE == 'door':
        act('player.MoveToCell HWGlades -3800 7400 60')
        time.sleep(12)
        at_sea()
    else:
        if CASE == 'hurt':
            hurt()
        leave(scale)
    say('complete', CASE)
