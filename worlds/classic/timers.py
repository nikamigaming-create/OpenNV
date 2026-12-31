"""Deferred INT events in the owned-data conversion.

An exterior reference may cease to exist while its cell is unloaded. Keep
the original script number and owner in the save, not the runtime form of
a compiled function. Resolve the owner only on its own map and elevation,
after Where has established that the player's floor is still current.
"""

CLOCK = '''begin function {}
    if KEYFloor && KEYPending && MenuMode == 0
        let KEYSeconds += GetSecondsPassed
    endif
end'''

SET = '''ref rSelf
ref rWho
int iThing
int iSkill
int iTimer
int iScript
float fWait
int iSlot
int iEnd
begin function {rSelf, rWho, iThing, iSkill, iTimer, iScript, fWait}
    let iEnd := player.AuxVarSize "_KEYAlarm"
    while iSlot < iEnd
        if eval (player.AuxVarGetFlt "_KEYAlarm" iSlot) == 0
            break
        endif
        let iSlot += 1
    loop
    let fWait += KEYSeconds
    player.AuxVarSetFlt "_KEYAlarm" iScript iSlot
    player.AuxVarSetFlt "_KEYAt" fWait iSlot
    player.AuxVarSetFlt "_KEYPlace" KEYFloor iSlot
    player.AuxVarSetRef "_KEYOwner" rSelf iSlot
    player.AuxVarSetRef "_KEYSource" rWho iSlot
    player.AuxVarSetFlt "_KEYThing" iThing iSlot
    player.AuxVarSetFlt "_KEYSkill" iSkill iSlot
    player.AuxVarSetFlt "_KEYParam" iTimer iSlot
    let KEYPending += 1
end'''

CANCEL = '''ref rSelf
int iSlot
int iEnd
begin function {rSelf}
    let iEnd := player.AuxVarSize "_KEYAlarm"
    while iSlot < iEnd
        if eval (player.AuxVarGetFlt "_KEYAlarm" iSlot) && (player.AuxVarGetFlt "_KEYPlace" iSlot) == KEYFloor
            if eval (player.AuxVarGetRef "_KEYOwner" iSlot) == rSelf
                player.AuxVarSetFlt "_KEYAlarm" 0 iSlot
                let KEYPending -= 1
            endif
        endif
        let iSlot += 1
    loop
end'''

DUE = '''ref rSelf
ref rWho
int iThing
int iSkill
int iTimer
int iScript
int iSlot
int iEnd
begin function {}
    let iEnd := player.AuxVarSize "_KEYAlarm"
    while iSlot < iEnd
        let iScript := player.AuxVarGetFlt "_KEYAlarm" iSlot
        if eval iScript && ((player.AuxVarGetFlt "_KEYPlace" iSlot) == KEYFloor) && ((player.AuxVarGetFlt "_KEYAt" iSlot) <= KEYSeconds)
            let rSelf := player.AuxVarGetRef "_KEYOwner" iSlot
            if eval IsReference rSelf
                let rWho := player.AuxVarGetRef "_KEYSource" iSlot
                let iThing := player.AuxVarGetFlt "_KEYThing" iSlot
                let iSkill := player.AuxVarGetFlt "_KEYSkill" iSlot
                let iTimer := player.AuxVarGetFlt "_KEYParam" iSlot
                player.AuxVarSetFlt "_KEYAlarm" 0 iSlot
                let KEYPending -= 1
                Call (CompileScript "FCWorlds/KEYTimed.txt") iScript rSelf rWho iThing iSkill iTimer
            endif
        endif
        let iSlot += 1
    loop
    if KEYPending == 0
        let KEYSeconds := 0
    endif
end'''


PARAMS = 'iScript rSelf rWho iThing iSkill iTimer'
HEADER = ('int iScript', 'ref rSelf', 'ref rWho', 'int iThing', 'int iSkill', 'int iTimer',
          'begin function {iScript, rSelf, rWho, iThing, iSkill, iTimer}')
PER_PAGE = 80


def dispatch(functions):
    """Use stable one-based indices from the campaign's own script list."""
    rows = list(HEADER)
    for number, name in sorted(functions.items()):
        rows += [f'    if iScript == {number}',
                 f'        Call (CompileScript "FCWorlds/{name}.txt") rSelf rWho iThing iSkill iTimer',
                 '        return', '    endif']
    rows += ['    PrintToConsole "Unknown timer script %g" iScript', 'end']
    return '\n'.join(rows)


def write(speech, save, functions):
    speech.var('Seconds')
    speech.var('Pending')
    for name, code in (('Clock', CLOCK), ('Alarm', SET), ('Cancel', CANCEL), ('Due', DUE)):
        save(speech.key + name, code.replace('KEY', speech.key))
    title = speech.key + 'Timed'
    if len(functions) <= PER_PAGE:
        save(title, dispatch(functions))
        return
    # Bounded native functions keep even the full second campaign under
    # the compiler's script limit. Never renumber the original events.
    rows = list(HEADER)
    indices = sorted(functions)
    for start in range(0, len(indices), PER_PAGE):
        part = indices[start:start + PER_PAGE]
        name = f'{title}_{start // PER_PAGE}'
        save(name, dispatch({n: functions[n] for n in part}))
        rows += [f'    if iScript <= {part[-1]}',
                 f'        Call (CompileScript "FCWorlds/{name}.txt") {PARAMS}',
                 '        return', '    endif']
    rows += ['    PrintToConsole "Unknown timer script %g" iScript', 'end']
    save(title, '\n'.join(rows))
