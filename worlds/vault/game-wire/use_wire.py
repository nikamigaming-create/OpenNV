"""Exercise only the game's bound Use in our opt-in flat test worker."""
import os
from pathlib import Path
import time

import boxes
import flat_desktop
from locker import require
import map_focus
import trip_wire as trip
import wire

ROOT = Path(__file__).resolve().parents[2]
WIRE_MOD = ROOT / 'tmp/wire-input/mod'
PLUGINS = trip.PLUGINS
EXTRA_MODS = trip.EXTRA_MODS
WISHES = trip.WISHES
before_launch = trip.seed_issued


def prepare(root):
    flat_desktop.guard()
    if os.environ.get('FC_PRIVATE_KEYS') not in ('activate', 'observe') or os.environ.get('FC_RT_PHASE'):
        raise ValueError('Opt in to one private flat input mode')
    plugin = WIRE_MOD / 'NVSE/Plugins/OpenNVWire.dll'
    if plugin.resolve() != plugin or not plugin.is_file():
        raise ValueError('Missing the isolated wire build')
    mods = trip.prepare(root)
    if os.environ.get('FC_TAP_PROBE') == '1':
        import tap_probe
        mods['TapProbe'] = tap_probe.prepare(root)
    return mods


def status():
    report = wire.order('key-state', '', 4)
    print('Private keyboard', report, flush=True)
    return {k: int(v) for k, v in (part.split('=') for part in report.split())}


def run(profile):
    trip.load(profile)
    if os.environ.get('FC_TAP_PROBE') == '1':
        import tap_probe
        return tap_probe.run(profile, status)
    before = status()
    require(before['installed'], 1, 'isolated input')
    require(before['guard'], 1, 'private thread')
    key = int(wire.script('GetControl 5'))
    require(wire.script('GetController'), '0', 'keyboard active')
    require(wire.script(f'IsKeyDisabled {key}'), '0', 'Use enabled')
    try:
        print('Reticle', map_focus.focus(profile, 0, press=True, method='keys'), flush=True)
    finally:
        time.sleep(.3)
        after = status()
    require(after['pulses'] - before['pulses'], 1, 'one key press')
    require(after['key'], key, 'actual binding')
    require(after['held'] + after['expired'] + after['rejected'], 0, 'clean release')
    require(after['delivered'] > 0 and after['neutral'] > 0, True, 'polled and released')
    require('Take the load' in boxes.buttons(), True, 'actual dispatch choice')
    require(wire.script('player.AuxVarGetFlt "_FCTripTo"'), '1', 'Mojave')
    print('Bound Use opened the job without direct activation', flush=True)
