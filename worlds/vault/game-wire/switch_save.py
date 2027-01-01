"""Carry only the test's own save and xNVSE cosave across a renderer change."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import time

import room
import stream_wire
from stream_wire import say
import wire


BOOK = 'Filthy Casual Controls Book.esp'
CLEAR = -18500, 64400, 4500
# JIP LN stores a leading-underscore public variable in the cosave.
# The starred variables used by the flight controller are temporary.
# Only these private test characters ever receive a marker.
VARIABLE = '_OpenNVTestModeSwitch'
MARKERS = {'FromFlat': 73.25, 'FromStereo': 94.5}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pair(root, name):
    return [root / (name + suffix) for suffix in ('.fos', '.nvse')]


def private_folder(profile):
    local = Path(os.environ['FC_WIRE_LOCAL']).resolve(strict=True)
    folder = Path(os.environ['FC_ROUND_TRIP'])
    if (folder.parent != local or folder.resolve(strict=True) != folder or
            not re.fullmatch(r'opennv-round-trip-[\w-]+', folder.name)
            or profile.resolve(strict=True) != profile or profile.parents[3] != local
            or not profile.parents[2].name.startswith('private-wire-') or
            profile != profile.parents[2] / 'organizer/profiles/ttw'
            or (profile / 'saves').resolve(strict=True) != profile / 'saves'):
        raise RuntimeError('Expected disposable TTW folders')
    return folder


def prepare(profile, shared):
    root = private_folder(profile)
    leg = os.environ['FC_ROUND_LEG']
    if leg not in ('flat-out', 'stereo', 'flat-in') or (leg == 'stereo') != stream_wire.RENDERER:
        raise RuntimeError('Unexpected renderer for this save')
    files = {name: digest(profile / name) for name in ('plugins.txt', 'loadorder.txt')}
    files['shared'] = digest(shared / 'NVSE/Plugins/OpenNVSmoothLand.dll')
    files['settings'] = digest(shared / 'NVSE/Plugins/OpenNVSmoothLand.ini')
    if os.environ.get('FC_HEADSET_PARTS'):
        import headset_parts
        files['companion'] = headset_parts.digest(profile.parents[1] / 'mods' / headset_parts.FOLDER)
    config = root / 'profile.json'
    if leg == 'flat-out':
        with config.open('x') as file:
            json.dump(files, file)
        return
    if files != json.loads(config.read_text()):
        raise RuntimeError('The plugin order, shared DLL or settings changed across modes')
    source = 'FromFlat' if leg == 'stereo' else 'FromStereo'
    note = json.loads((root / (source + '.json')).read_text())
    for old, new in zip(pair(root, source), pair(profile / 'saves', source)):
        if old.resolve() != old or digest(old) != note['hash'][old.suffix]:
            raise RuntimeError('Unexpected save or cosave')
        with old.open('rb') as src, new.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        if digest(new) != note['hash'][new.suffix]:
            raise RuntimeError('The staged save pair changed')


def number(expression):
    value = float(wire.script(expression))
    if not math.isfinite(value):
        raise ValueError('Unknown player value')
    return value


def inventory():
    items = {}
    size = number('player.GetNumItems')
    if not size.is_integer() or size < 1:
        raise ValueError('No inventory to compare')
    for index in range(int(size)):
        name = wire.script(f'player.GetInventoryObject {index}')
        count = number(f'player.GetItemCount (player.GetInventoryObject {index})')
        if (not re.fullmatch(r'form [0-9A-F]{8} kind \d+', name) or name in items
                or not count.is_integer() or count < 1):
            raise ValueError(f'Unexpected inventory row {index}, {name!r}, {count}')
        items[name] = int(count)
    if number('player.GetNumItems') != size:
        raise RuntimeError('Inventory changed during read')
    return items


def snapshot():
    items = inventory()
    fields = {'hp': 'player.GetAV Health', 'caps': 'player.GetItemCount Caps001',
              'stimpaks': 'player.GetItemCount Stimpak', 'level': 'player.GetLevel',
              'quest': 'GetStage VMQ01', 'dead': 'player.GetDead',
              'cosave': f'player.AuxVarGetFlt "{VARIABLE}"'}
    values = {name: number(query) for name, query in fields.items()}
    state = wire.state()
    if (values['dead'] or values['hp'] <= 0 or values['caps'] < 37 or values['stimpaks'] < 3
            or state['any_menu'] != '0' or state['loading'] != '0' or not wire.alive()
            or not all(state[k].startswith('form ') for k in ('world', 'cell'))):
        raise RuntimeError('Player state is not ready')
    return {**values, 'items': items, 'cell': state['cell'], 'world': state['world'],
            'position': list(stream_wire.position(state))}


def compare(expected, actual):
    mismatches = [k for k in expected if k != 'position' and expected[k] != actual[k]]
    delta = math.dist(expected['position'], actual['position'])
    # The wire reports positions to four significant digits. Allow a small
    # settling movement after loading but require the same cell and inventory.
    if not math.isfinite(delta) or delta > 20:
        mismatches.append('position')
    if mismatches:
        detail = {k: (expected[k], actual[k]) for k in mismatches if k != 'items'}
        if 'items' in mismatches:
            a, b = expected['items'], actual['items']
            detail['items'] = {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
        raise RuntimeError(f'Save-state difference {detail}')
    return delta


def save(profile, name):
    root = private_folder(profile)
    stream_wire.checked(f'player.AuxVarSetFlt "{VARIABLE}" {MARKERS[name]}')
    fields = snapshot()
    if fields['cosave'] != MARKERS[name]:
        raise RuntimeError('Could not establish the test cosave marker')
    saves = pair(profile / 'saves', name)
    if any(p.exists() for p in saves):
        raise RuntimeError('Save already exists')
    say('save', name, wire.order('console', 'save ' + name, 45))
    time.sleep(4)
    hashes = {}
    for path, copy in zip(saves, pair(root, name)):
        if path.resolve() != path or path.stat().st_size < 100:
            raise RuntimeError('Missing test save or cosave')
        with path.open('rb') as src, copy.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        hashes[path.suffix] = digest(copy)
        if digest(path) != hashes[path.suffix]:
            raise RuntimeError('Save pair changed while it was being read')
    with (root / (name + '.json')).open('x') as file:
        json.dump(dict(state=fields, hash=hashes), file)
    say('checkpoint', name, len(fields['items']), 'inventory entries', fields['caps'], 'caps')


def restore(profile, name, pid):
    data = json.loads((private_folder(profile) / (name + '.json')).read_text())
    log = wire.WIRE.parent / 'game/OpenNVSmoothLand.log'
    initial = log.read_text().count('land table on FormHeap: cleared')
    if wire.state().get('cell') == data['state']['cell']:
        raise RuntimeError('The start and saved cells must differ')
    say('load', name, wire.order('console', 'load ' + name, 45))
    time.sleep(5)
    if (not wire.up(60) or not wire.wait('cell', data['state']['cell'], 60) or not wire.wait('loading', '0', 60)
            or int(wire.state()['process']) != pid or log.read_text().count('land table on FormHeap: cleared') <= initial):
        raise RuntimeError('No confirmed load in the new renderer')
    time.sleep(4)
    fields = snapshot()
    distance = compare(data['state'], fields)
    say('bridge', name, 'matched', len(fields['items']), 'inventory entries',
        'caps', fields['caps'], 'health', fields['hp'], 'stage', fields['quest'],
        'cosave', fields['cosave'], 'distance', round(distance, 2))


def run(profile, pid, jump):
    leg = os.environ['FC_ROUND_LEG']
    if leg == 'flat-out':
        if 'done:' not in wire.order('console', jump, 45):
            raise RuntimeError('Could not enter the test cell')
        time.sleep(8)
        room.quiet()
        # The jump ends with the face against a fence post. East of the fence lies a wide open yard.
        for axis, value in zip('XYZ', CLEAR):
            wire.order('console', f'player.setpos {axis} {value}', 10)
        time.sleep(2)
        stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'player.AddItem Caps001 37 1',
                            'player.AddItem Stimpak 3 1')
        # The headset controls hand out their book in the headset. Carried from the start, it is the same on both sides.
        if wire.script(f'IsModLoaded "{BOOK}"') == '1':
            stream_wire.checked(f'let rBook := GetFormFromMod "{BOOK}" "800"', 'player.AddItem rBook 1 1', refs='ref rBook\n')
        save(profile, 'FromFlat')
    elif leg == 'stereo':
        restore(profile, 'FromFlat', pid)
        _, before, hz = stream_wire.stereo()
        stream_wire.checked('player.AddItem Caps001 11 1')
        save(profile, 'FromStereo')
        _, after, rate = stream_wire.stereo()
        if after <= before or rate != hz:
            raise RuntimeError('Stereo presentation stopped during the save')
        say('bridge', after - before, 'stereo submissions at', hz, 'Hz')
    else:
        restore(profile, 'FromStereo', pid)
    # Never let the movement test alter the save handed to the next process.
    if os.environ.get('FC_SWITCH_WALK') == '1':
        import switch_walk
        private_folder(profile)
        switch_walk.run(pid, leg)
