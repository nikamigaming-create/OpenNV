"""Roster, simulated in-game hotkey and reload in a fresh disposable profile."""
import time

from squad_wire import PLUGINS, call, expect, held_key, query, report


def run(profile):
    from boxes import buttons, press
    from wire import WIRE, order, state

    def size():
        return query('''let rCall := CompileScript "Squad/Members.txt"
let aMembers := Call rCall''', 'ar_Size aMembers')

    # These extra actors share base records. None may exchange faces.
    for index in (3, 4, 5):
        expect('reserve', query(f'''let rBase := GetFormFromMod "{PLUGINS[1]}" "{0x1B10 + index - 3:06X}"
let rWho := player.PlaceAtMe rBase 1 100
player.AuxVarSetRef "*_HWCrewTrial" rWho {index}''', 'IsReference rWho'), 1)
        time.sleep(1.3)
    expect('player is not a slot', call('Join', 'player'), 0)
    query('rWho.SetCombatDisabled 1', index=3)
    expect('respect existing combat control', call('Join', 'rWho', 3), 0)
    set_now = query('rWho.SetCombatDisabled 0\nrWho.SetPlayerTeammate 1\nrWho.SetForceSneak 1',
                    'rWho.GetForceSneak', 3)
    baseline = query('', 'rWho.GetForceSneak', 3)
    print('before recruitment, forced stance immediately and later', set_now, baseline, flush=True)
    expect('fourth', call('Join', 'rWho', 3), 4)
    expect('remembered stance', query('', 'rWho.AuxVarGetFlt "_FCSqSneak"', 3), baseline)
    expect('fifth', call('Join', 'rWho', 4), 5)
    expect('overflow refused', call('Join', 'rWho', 5), 0)
    expect('five enlisted', size(), 5)
    expect('no shared face changes', call('TakeOver', 'rWho', 4), 0)
    released = query('let rCall := CompileScript "Squad/Leave.txt"\nlet iResult := Call rCall rWho',
                     'iResult + (10 * (rWho.GetForceSneak))', 3)
    expect('empty slot', released % 10, 1)
    expect('restored team', query('', 'rWho.GetPlayerTeammate', 3), 1)
    restored = query('', 'rWho.GetForceSneak', 3)
    print('released stance immediately and later', released // 10, restored, flush=True)
    expect('slot five stays five', call('Slot', 'rWho', 4), 5)
    expect('four enlisted', size(), 4)
    expect('slot reused', call('Join', 'rWho', 5), 4)
    expect('five again', size(), 5)

    # The background game may not poll an xNVSE HoldKey at all. Test the
    # game's own key path via its private input buffer and always release it.
    with held_key(profile, 34):
        time.sleep(.35)
        print('G states', query('', 'IsKeyPressed 34'), query('', 'IsKeyPressed 34 4'), flush=True)
    time.sleep(.6)
    hotkey = state().get('message') == '1'
    if hotkey:
        labels = buttons()
        print('simulated G page', labels, flush=True)
        expect('radio button count', len(labels), 8)
        expect('close radio', press('Close'), True)
    else:
        print('simulated G not proven', flush=True)
    expect('hold fire', call('Order', 'player 6 player'), 5)
    expect('crouch', call('Order', 'player 8 player'), 5)
    expect('wait', call('Order', 'rWho 2 player', 0), 1)
    expect('guard', call('Order', 'rWho 4 player', 1), 1)
    time.sleep(1.5)
    before = report('before save')

    saves = profile / 'saves'
    if not saves.is_dir() or saves.is_symlink() or saves.resolve().parent != profile.resolve():
        raise RuntimeError('Profile saves are not local')
    if profile.resolve().parents[1] != (WIRE.parent / 'organizer').resolve():
        raise RuntimeError('Expected the disposable organizer')
    if any(saves.iterdir()):
        raise RuntimeError('Expected an empty test profile')
    name = 'WireSquad'
    print(order('console', 'save ' + name), flush=True)
    time.sleep(5)
    expect('private save', len(list(saves.glob('*.fos'))), 1)
    expect('change fire', call('Order', 'player 7 player'), 5)
    expect('change stance', call('Order', 'player 9 player'), 5)
    expect('change orders', call('Order', 'player 1 player'), 5)
    expect('change roster', call('Leave', 'rWho', 4), 1)
    expect('changed count', size(), 4)
    query('player.SetPosEx 1580 300 10')
    time.sleep(1.5)
    print(order('console', 'load ' + name, 10), flush=True)
    time.sleep(9)
    expect('restored position', abs(float(state()['y']) + 1100) < 80, True)
    expect('reloaded roster', size(), 5)
    for index in range(5):
        expect('loaded slot', query(f'''let rWho := player.AuxVarGetRef "_FCSquad" {index}
player.AuxVarSetRef "*_HWCrewTrial" rWho {index}''', 'IsReference rWho'), 1)
        expect('loaded movement', query('', 'rWho.AuxVarGetFlt "_FCSqMove"', index), (2, 4, 1, 1, 1)[index])
        expect('loaded hold fire', query('', 'rWho.GetCombatDisabled', index), 1)
        expect('loaded crouch', query('', 'rWho.IsSneaking', index), 1)
    expect('stand', call('Order', 'player 9 player'), 5)
    query('player.SetPosEx 1580 300 10')
    began = time.monotonic()
    for second in (1, 5, 9, 12):
        time.sleep(max(0, began + second - time.monotonic()))
        distance = query('', 'rWho.GetDistance player', 2)
        active = query('let rBase := GetFormFromMod "Squad.esp" "000800"',
                       '(rWho.GetCurrentStablePackage) == rBase', 2)
        print('Sato after load', second, distance, 'active follow', active, flush=True)
    after = report('after load and move')
    expect('wait still bound', abs(after[0][1] - before[0][1]) < 160, True)
    expect('guard still bound', abs(after[1][1] - before[1][1]) < 500, True)
    expect('follow still bound', distance < 400, True)
    expect('same follow package', active, 1)
    expect('restored stance', restored, 1)
    expect('in-game G', hotkey, True)
