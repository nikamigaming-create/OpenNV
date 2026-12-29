"""Check the original station door and quest actor after the exterior stop appears."""
import time

from locker import query, require
from room import do, enter
from wire import script, state, wait


def station(number, expression):
    return script(f'''ref rTarget
begin function {{}}
let rTarget := GetFormFromMod "FalloutNV.esm" "{number}"
SetFunctionValue ({expression})
end''', 6)


def quest():
    return [station('104EAE', command + ' rTarget')
            for command in ('GetQuestRunning', 'GetStage', 'GetQuestCompleted')]


def door_state():
    return [station('109040', 'rTarget.' + name)
            for name in ('GetDisabled', 'GetLocked', 'GetLockLevel')]


def run(profile):
    enter()
    initial = quest()
    door = door_state()
    print('door before placement (disabled, locked, level)', door, flush=True)
    print('quest before', initial, flush=True)
    require(do('let rDoor := GetFormFromMod "FalloutNV.esm" "109040"',
               'player.MoveTo rDoor 130 0 10', refs='ref rDoor\n'), '1', 'near station')
    time.sleep(10)
    require(script('player.IsInInterior'), '0', 'outside')
    require(script('player.AuxVarGetFlt "*FCPlaces"'), '1', 'stop appeared')
    distance = float(query('000E15', 'rThing.GetDistance player'))
    require(0 < distance < 1600, True, 'driver nearby')
    require(quest(), initial, 'quest after placement')
    require(door_state(), door, 'door after placement')
    require(door[0], '0', 'station door enabled')
    if door[1] == '1':
        # Instead of treating the initial locked door as an entry failure,
        # check the interior separately on this unsaved diagnostic run.
        print('original door locked. Unassisted entry not proven', flush=True)
        require(do('let rDoor := GetFormFromMod "FalloutNV.esm" "109040"',
                   'rDoor.Unlock', refs='ref rDoor\n'), '1', 'diagnostic unlock')
        require(station('109040', 'rTarget.GetLocked'), '0', 'unlocked for test')
    require(do('let rDoor := GetFormFromMod "FalloutNV.esm" "109040"',
               'rDoor.Activate player 1', refs='ref rDoor\n'), '1', 'use station door')
    entered = wait('cell', 'form 00109038 kind 57', 25)
    print('after activation', state(), flush=True)
    require(entered, True, 'inside station')
    time.sleep(3)
    require(station('104C7D', 'rTarget.GetParentCell'), state()['cell'], 'quest actor inside')
    require(station('104C7D', 'rTarget.GetDisabled'), '0', 'quest actor enabled')
    require(station('104C7D', 'rTarget.GetDead'), '0', 'quest actor alive')
    print('dialogue', script('MenuMode 1009'), 'quest after entry', quest(), flush=True)
    if script('MenuMode 1009') != '1':
        do('let rPerson := GetFormFromMod "FalloutNV.esm" "104C7D"',
           'rPerson.Activate player 1', refs='ref rPerson\n')
        time.sleep(4)
    require(script('MenuMode 1009'), '1', 'dialogue opened')
    require(station('104C7D', 'rTarget.GetDialogueTarget'), script('GetFormFromMod "FalloutNV.esm" "000014"'),
            'speaking to player')
