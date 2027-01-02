"""Press New through the private game's own menu. Never skip a character or quest step."""
import math
import os
import time

import wire


def menu(profile):
    if any((profile / 'saves').iterdir()) or not wire.up(100) or not wire.wait('main_menu', '1', 80):
        raise RuntimeError('Expected a fresh profile at the main menu')
    mods = (profile / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    if '+Test' in mods or '+Stream' in mods or '+Wire' not in mods:
        raise RuntimeError('Expected only the observer and player mods')
    shown = time.monotonic()
    time.sleep(8)
    from license_wire import notice
    notice()
    if wire.state().get('message') == '1':
        raise RuntimeError('Unrecognized main menu notice')
    return shown


def position(values, rect, resolution):
    labels = [value.strip().lower() for value in values if value.strip()]
    if labels.count('new') != 1 or labels != [v.strip().lower() for v in values[:len(labels)]]:
        raise RuntimeError('Could not locate a unique New button')
    x, y, width, height = rect
    if resolution != [3840, 2160] or not all(math.isfinite(d) and d > 0 for d in rect):
        raise RuntimeError('Unknown main menu dimensions')
    # StartMenu lists the labels bottom-to-top in 960-high UI coordinates.
    # JIP takes actual backbuffer pixels, even in a private desktop window.
    row = labels[::-1].index('new')
    scale = resolution[1] / 960
    px = round((x + width * .88) * scale)
    py = round((y + height * ((row+.5)/len(labels))) * scale)
    if not (0 <= px < resolution[0] and 0 <= py < resolution[1]):
        raise RuntimeError('Invisible New button')
    return px, py, labels.index('new')


def start(profile, pid, shown):
    import room
    order = [name for name in (profile / 'plugins.txt').read_text(encoding='utf-8-sig').splitlines()
             if name and not name.startswith('#')]
    count = wire.script('GetNumLoadedMods')
    if not count.isdigit() or int(count) != len(order):
        raise RuntimeError(f'Expected {len(order)} loaded files, observed {count}')
    if any('"' in name for name in order):
        raise ValueError('Invalid plugin name')
    indices = [wire.script(f'GetModIndex "{name}"') for name in order]
    if indices != list(map(str, range(len(order)))):
        raise RuntimeError(f'Different live plugin order {indices}')
    print('Fly opening verified load order', count, flush=True)
    # New can be enumerated long before the title has accepted focus.
    time.sleep(max(0, 24 - (time.monotonic() - shown)))
    if not wire.alive() or wire.state().get('main_menu') != '1':
        raise RuntimeError('The title did not settle')
    main = 'StartMenu/NOGLOW_BRANCH/main_container'
    values = [wire.script(f'GetUIString "{main}/*:{k}/string"') for k in range(10)]
    panel = [float(wire.script(f'GetUIFloat "{main}/{k}"')) for k in ('x', 'y', 'width', 'height')]
    resolution = list(map(int, wire.order('resolution', '').split()))
    px, py, index = position(values, panel, resolution)
    if room.do(f'SetCursorPos {px} {py}') != '1':
        raise RuntimeError('The in-game cursor was unavailable')
    time.sleep(.7)
    active = wire.script('GetActiveUIComponentFullName')
    if (not active.startswith(main + '/') or not active.endswith(':' + str(index)) or
            wire.script(f'GetUIString "{active}/string"').strip().lower() != 'new'):
        raise RuntimeError('New did not receive menu focus')
    print('Fly opening pointed', px, py, active, flush=True)
    if room.do('TapKey 256') != '1':
        raise RuntimeError('The game did not accept the menu click')
    time.sleep(2)
    if wire.state().get('main_menu') == '1' and wire.alive():
        if wire.script('GetUIFloat "StartMenu/NOGLOW_BRANCH/confirm_container/visible"') != '1':
            raise RuntimeError('No New Game confirmation')
        # Wait for focus on the actual confirmation tile. Direct script
        # calls into an unfocused menu bypass the game's normal transition.
        if room.do('SetCursorPos 2736 728') != '1':
            raise RuntimeError('No in-game pointer for confirmation')
        time.sleep(.6)
        active = wire.script('GetActiveUIComponentFullName')
        if (not active.startswith('StartMenu/NOGLOW_BRANCH/confirm_container/') or
                wire.script(f'GetUIString "{active}/string"').strip().lower() != 'yes'):
            raise RuntimeError(f'Expected the Yes confirmation, got {active}')
        if room.do('TapKey 256') != '1':
            raise RuntimeError('Could not confirm New')
        print('Fly opening confirmed', active, flush=True)
    import boxes
    if not wire.wait('message', '1', 50) or wire.state().get('process') != str(pid):
        raise RuntimeError('No TTW prompt on this launch')
    time.sleep(1)
    labels = boxes.buttons()
    if (len(labels) != 2 or not all(any(place in name for name in labels)
                                    for place in ('Mojave Wasteland', 'Capital Wasteland'))):
        raise RuntimeError(f'Unexpected starting area choice {labels}')
    print('Fly opening TTW choices confirmed', flush=True)
    origin = 'Mojave'
    target = 'Start in ' + origin
    initial = wire.state()['cell']
    chosen = None
    for y in (1152, 1032):
        if room.do(f'SetCursorPos 1920 {y}') != '1':
            raise RuntimeError('No pointer for the TTW choice')
        time.sleep(.65)
        active = wire.script('GetActiveUIComponentFullName')
        if not active.startswith(boxes.LIST + '/'):
            print('Fly opening unexpected pointer', active, flush=True)
            continue
        for path in (active, active + '/ListItemText'):
            value = wire.script(f'GetUIString "{path}/string"').strip()
            print('Fly opening pointed region', value, flush=True)
            if value in labels and value.startswith(target):
                chosen = value
                break
        if chosen:
            break
    if not chosen or room.do('TapKey 256') != '1':
        raise RuntimeError('Could not select the requested TTW region')
    print('Fly opening chose', origin, flush=True)
    # The disposable launch omits the movie. Only acknowledge informational
    # OK boxes, never make a character choice or advance a quest by script.
    deadline = time.monotonic() + 75
    entered = None
    notices = 0
    while time.monotonic() < deadline:
        status = wire.state()
        if status.get('process') != str(pid) or not wire.alive():
            raise RuntimeError('The opening session ended')
        cell = status.get('cell', '')
        if (status.get('main_menu') == status.get('loading') == '0'
                and cell != initial and cell.startswith('form ')):
            if status.get('message') == '1':
                time.sleep(.7)
                buttons = boxes.buttons()
                if not informational(buttons) or notices >= 8:
                    raise RuntimeError(f'Unattended opening stopped at a player decision {buttons}')
                notices += 1
                if boxes.press(buttons[0]) is not True:
                    raise RuntimeError('Cannot acknowledge the informational message')
                print('Fly opening notice', notices, flush=True)
                entered = None
                continue
            if entered is None:
                entered = time.monotonic()
            if time.monotonic() - entered >= 15:
                name = wire.script('GetEditorID (player.GetParentCell)')
                active = wire.script('GetQuestRunning (GetFormFromMod "FalloutNV.esm" "102037")')
                print('Fly opening destination', name, 'quest', active, flush=True)
                if os.environ.get('FC_INSPECT_START') == '1':
                    path = wire.WIRE.parent / 'checks/title.png'
                    print('Fly opening destination view', wire.sight(path), flush=True)
                    time.sleep(12)
                if active != '1' or name != 'GSDocMitchellHouse':
                    raise RuntimeError('Expected the active Mojave opening quest in the clinic')
                return
        else:
            entered = None
        time.sleep(.4)
    raise RuntimeError('No confirmed destination after the TTW choice')


def informational(buttons):
    return len(buttons) == 1 and buttons[0].strip().casefold() == 'ok'
