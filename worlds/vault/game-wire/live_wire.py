"""The live road in the private flat game. FC_LIVE says what is driven: hijack, block-pay, block-ram, block-shoot, block-die, school, school-ram, whole, over-20 (the end of a drive twenty times).

The wheel is held by the trial mark of Driver.txt, never by the desktop. A set-up encounter is a diagnostic, not ordinary play.
"""
import os
from pathlib import Path
import time

import machine_wire as desk
import trip_wire
import wire
from room import do

PLUGINS = trip_wire.PLUGINS
EXTRA_MODS = trip_wire.EXTRA_MODS
WISHES = trip_wire.WISHES
before_launch = trip_wire.before_launch
SCRIPTS = ('LiveRows', 'LiveStart', 'LiveRoad', 'LiveEnd', 'LivePut', 'LiveHide', 'LiveWho', 'LiveGone', 'LiveClear', 'LivePin', 'LiveStrike', 'LiveUsed',
           'LiveHijack', 'LiveBlock', 'LiveSchool')
KINDS = {'hijack': 1, 'block': 2, 'school': 3}


def prepare(root):
    """Without the radio: nobody speaks on this drive yet."""
    import discharge_wire
    return discharge_wire.prepare(root)


def say(*words):
    print('Hill', *words, flush=True)


def hold(push, steer=0):
    do('player.AuxVarSetFlt "*FCRoadTrial" 1', f'player.AuxVarSetFlt "*FCRoadTrial" ({push}) 1', f'player.AuxVarSetFlt "*FCRoadTrial" ({steer}) 2')


def number(text):
    try:
        return round(float(text), 1)
    except ValueError:
        return text


def look(people=0):
    row = {k: number(desk.value(m)) for k, m in (('step', '_FCLiveStep'), ('t', '_FCLiveTime'), ('d', '_FCLiveDist'), ('v', '*FCRoadSpeed'),
                                                 ('grip', '_FCLiveGrip'), ('car', '_FCLiveCar'), ('hurt', '_FCLiveHurt'), ('mad', '_FCLiveMad'))}
    row['hp'] = number(wire.script('player.GetHealthPercentage'))
    for k in range(people):
        who = f'(player.AuxVarGetRef "_FCLiveWho" {k})'
        row[f'who{k}'] = [number(wire.script(f'{who}.{ask}')) for ask in ('GetPos X', 'GetPos Y', 'GetPos Z', 'GetDead', 'IsInCombat', 'GetHealthPercentage')]
    say(row)
    return row


def begin(kind):
    """Into the cab, with one encounter of this kind close ahead."""
    say('start', do(
        'let rCall := CompileScript "FCVault/LiveStart.txt"', 'let rThere := GetFormFromMod "FalloutNV.esm" "109040"', 'Call rCall rThere',
        refs='ref rCall\nref rThere\n'))
    say('cab', wire.wait('cell', '000A00 kind 57', 20))
    do('player.AuxVarErase "_FCLiveKind"', f'player.AuxVarSetFlt "_FCLiveKind" {kind} 0', 'player.AuxVarSetFlt "_FCLiveCount" 1', 'player.AuxVarSetFlt "_FCLiveNext" 900')
    time.sleep(1)


def until(test, seconds, people=0, every=1.):
    """Watches the drive until the test says so, a line a second."""
    end = time.time() + seconds
    while time.time() < end:
        row = look(people)
        if test(row):
            return row
        time.sleep(every)
    say('not reached')
    return row


def picture(name):
    desk.diagnostic_frame('live-' + name)


def stop_before(mark=620):
    """Lets the truck stand before what is there. The measured way of braking is in the offline tests; answers over the wire are too slow for it."""
    hold(.45)
    end = time.time() + 40
    while time.time() < end:
        near = do(f'if player.AuxVarGetFlt "_FCLiveStep" == 1 && player.AuxVarGetFlt "_FCLiveDist" < {mark}', 'player.AuxVarSetFlt "*FCRoadSpeed" 0',
                  'player.AuxVarSetFlt "*FCRoadTrial" (0 - 1) 1', 'endif')
        if near != '1' or float(desk.value('_FCLiveStep')) >= 2:
            break
    hold(-.1)
    look()


def shoot(k, times):
    """The driver's own pistol, aimed and fired by order. What it does to them is the game's own reckoning."""
    who = f'(player.AuxVarGetRef "_FCLiveWho" {k})'
    before = wire.script(f'{who}.GetHealthPercentage')
    do('let rGun := GetFormFromMod "FalloutNV.esm" "0E3778"', 'if player.GetItemCount rGun == 0', 'player.AddItem rGun 1 1', 'player.EquipItem rGun 0 1',
       'let rShot := GetFormFromMod "FalloutNV.esm" "08ED03"', 'player.AddItem rShot 200 1', 'endif', 'player.SetWeaponOut 1', refs='ref rGun\nref rShot\n')
    time.sleep(1.2)
    say('drawn', wire.script('player.IsWeaponOut'), 'rounds', wire.script('player.GetItemCount (GetFormFromMod "FalloutNV.esm" "08ED03")'))
    for _ in range(times):
        do(f'let rWho := player.AuxVarGetRef "_FCLiveWho" {k}', 'player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rWho))',
           'player.SetAngle X (Atan ((161 - 90 - (rWho.GetPos Z)) / (player.GetDistance rWho)))',
           'let rGun := GetFormFromMod "FalloutNV.esm" "0E3778"', 'player.FireWeapon rGun', refs='ref rWho\nref rGun\n')
        time.sleep(.3)
    say('shot at', k, 'health', before, '->', wire.script(f'{who}.GetHealthPercentage'), 'dead', wire.script(f'{who}.GetDead'))


def hijack(way):
    begin(KINDS['hijack'])
    hold(.7)
    until(lambda r: r['step'] >= 4, 25, 2, .5)
    do('player.SetAngle Z 280')
    if way == 'shake':
        for k in range(12):
            hold(1, (1, -1)[k % 2])
            time.sleep(.8)
            if look()['step'] == 6:
                break
    elif way == 'shoot':
        shoot(1, 8)
        look(2)
    else:
        until(lambda r: r['step'] == 5, 16, 2)
        do('player.SetAngle Z 80')
        picture('inside')
        until(lambda r: desk.value('_FCLiveOn') == '0', 14, 2)
        time.sleep(3)
        say('ended', desk.value('_FCLiveResult'), 'cell', wire.state().get('cell'))
        return
    hold(.7)
    until(lambda r: r['step'] == 0, 14, 0)


def block(way):
    begin(KINDS['block'])
    if way == 'ram':
        hold(1)
        until(lambda r: r['step'] >= 3, 25, 0, .3)
        picture('rammed')
        time.sleep(1)
        look(3)
        return
    stop_before()
    time.sleep(3)
    do('player.SetAngle Z 303', 'player.SetAngle X 6')
    if way == 'pay':
        do('let rCoin := GetFormFromMod "FalloutNV.esm" "00000F"', 'player.AddItem rCoin 500 1', refs='ref rCoin\n')
        time.sleep(.5)
        say('looks at', wire.script('GetCrosshairRef'), wire.script('BuildRef (GetModIndex "OpenNV.esp") 7587'))
        do('TapControl 5')
        time.sleep(.6)
        say('caps', wire.script('player.GetItemCount (GetFormFromMod "FalloutNV.esm" "00000F")'))
        time.sleep(1)
        do('player.SetAngle Z 0', 'player.SetAngle X 0')
        picture('open')
    elif way == 'die':
        # Nobody shoots back. The road takes the truck and the caps, never the game.
        do('let rCoin := GetFormFromMod "FalloutNV.esm" "00000F"', 'player.AddItem rCoin 120 1', 'player.AuxVarSetFlt "_FCLiveMad" 1', refs='ref rCoin\n')
        until(lambda r: desk.value('_FCLiveOn') == '0' or r['hp'] <= 0, 45, 3)
        time.sleep(4)
        say('left', 'result', desk.value('_FCLiveResult'), 'dead', wire.script('player.GetDead'), 'hp', wire.script('player.GetHealthPercentage'),
            'caps', wire.script('player.GetItemCount (GetFormFromMod "FalloutNV.esm" "00000F")'), 'truck lost', desk.value('_FCLiveTruckLost'), 'cell', wire.state().get('cell'))
        picture('left')
        return
    else:
        do('player.AuxVarSetFlt "_FCLiveMad" 1')
        until(lambda r: r['hp'] < .8, 7, 3)
        picture('fight')
        shoot(2, 8)
        look(3)
        for k in range(3):
            wire.script(f'(player.AuxVarGetRef "_FCLiveWho" {k}).KillActor player')
        time.sleep(.5)
    hold(.8)
    until(lambda r: r['step'] == 0, 25)


def school(way):
    begin(KINDS['school'])
    if way == 'ram':
        hold(1)
        until(lambda r: r['step'] >= 3, 25, 1, .4)
        picture('hit-and-run')
        time.sleep(1)
        look(1)
        return
    stop_before(700)
    time.sleep(1.5)
    picture('school')
    until(lambda r: r['step'] == 4, 12, 1)
    time.sleep(1.5)
    picture('pass')
    hold(.6)
    until(lambda r: r['step'] == 0, 25)


def over(times):
    """Only the end of a drive, many times: an encounter makes its people, the real LiveEnd clears them and lets the driver out, and the game saves."""
    for turn in range(int(times)):
        begin(1 + turn % len(KINDS))
        hold(.7)
        time.sleep(3 + turn % 4)
        people = desk.value('_FCLiveStep'), wire.script('player.AuxVarSize "_FCLiveWho"')
        do('let rCall := CompileScript "FCVault/LiveEnd.txt"', 'Call rCall 1', refs='ref rCall\n')
        end = time.time() + 30
        while time.time() < end and '000A00' in wire.state().get('cell', ''):
            time.sleep(.2)
        time.sleep(5.5)                                   # the save comes four seconds after the end
        if not wire.alive():
            raise RuntimeError(f'The game is gone after end {turn + 1}')
        say('over', turn + 1, 'step and people', *people, wire.state().get('cell'), 'on', desk.value('_FCLiveOn'))


def whole(way):
    """The drive as it is drawn, straight on, to wherever it ends."""
    say('start', do('let rCall := CompileScript "FCVault/LiveStart.txt"', 'let rThere := GetFormFromMod "FalloutNV.esm" "109040"', 'Call rCall rThere',
                    refs='ref rCall\nref rThere\n'))
    say('kinds', [wire.script(f'player.AuxVarGetFlt "_FCLiveKind" {k}') for k in range(3)], desk.value('_FCLiveCount'))
    hold(1)
    until(lambda r: desk.value('_FCLiveOn') == '0', 95, 0, 5)
    time.sleep(3)
    say('ended', desk.value('_FCLiveResult'), wire.state().get('cell'), wire.state().get('world'))
    picture('end')


def run(profile):
    trip_wire.verify_issued(profile)
    say('compiles', {name: wire.script(f'IsFormValid (CompileScript "FCVault/{name}.txt")') for name in SCRIPTS})
    for name in os.environ['FC_LIVE'].split():
        kind, _, way = name.partition('-')
        say('try', name)
        try:
            globals()[kind](way)
        except Exception as error:                 # the next one is still worth driving
            say('failed', name, error, wire.state())
            if not wire.alive():
                raise
        hold(0)
        do('let rCall := CompileScript "FCVault/LiveEnd.txt"', 'if player.AuxVarGetFlt "_FCLiveOn"', 'Call rCall 1', 'endif', refs='ref rCall\n')
        time.sleep(4)
        say('outside', wire.state().get('cell'), wire.state().get('world'), 'hp', wire.script('player.GetHealthPercentage'))
        do('player.RestoreAV Health 500')
