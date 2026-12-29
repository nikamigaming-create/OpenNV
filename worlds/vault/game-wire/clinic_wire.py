"""Bounded game-only listening check for the original bedside lines.

Use the signed clinic test fixture in private_run. Observe the game's
own unmodified speech and independent one-shots without running a second
opening quest. No recording from the archive is stored outside the game.
"""
from contextlib import contextmanager
from pathlib import Path
import os
import subprocess
import sys
import time
import wave

import numpy as np

import flat_desktop
import machine_wire as desk
from locker import require
import recovery_wire
from room import do
import wire

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'mods/road-voice'))
import check_take as verify

PLUGINS = ()
WISHES = (('fDefaultMasterVolume', .35), ('fDefaultEffectsVolume', .45),
          ('fDefaultVoiceVolume', .92), ('bMultiThreadAudio', 0))
prepare = desk.prepare
before_launch = recovery_wire.seed


@contextmanager
def game_audio(name, seconds):
    flat_desktop.guard()
    root = wire.WIRE.parent
    if not (root.name.startswith('private-wire-') and root.parent == BASE / 'local' and root == root.resolve()
            and wire.WIRE.name == 'wire' and name.isidentifier() and 1 <= seconds <= 30):
        raise RuntimeError('Expected a private game and a short listening check')
    pid = int(wire.state()['process'])
    stop = root / (name + '.stop')
    raw = root / (name + '.packets')
    if raw.exists() or stop.exists():
        raise RuntimeError('Expected a new stream')
    proc = subprocess.Popen([desk.CONTROLS / 'build/game-audio.exe', str(pid), raw, str(seconds + 4), stop],
                            stdout=subprocess.PIPE, env=dict(os.environ, FC_AUDIO_FLOAT='1'),
                            creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        if proc.stdout.readline().strip() != b'ready':
            raise RuntimeError('No process-only audio clock')
        time.sleep(.5)
        start = time.perf_counter()
        yield start
        end = time.perf_counter()
    finally:
        time.sleep(.35)
        stop.touch()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=4)
    if proc.returncode or end - start > seconds or wire.state()['process'] != str(pid):
        raise RuntimeError('Listening check expired')
    with raw.open('rb') as stream:
        game = verify.read_packets(stream, start, round((end - start) * verify.RATE))
    out = BASE / 'local/asterisk-build/lighting' / (name + '.wav')
    if out.is_symlink() or out.resolve() != out:
        raise RuntimeError('Unexpected diagnostic slot')
    with wave.open(str(out), 'wb') as f:
        f.setparams((2, 2, verify.RATE, 0, 'NONE', 'not compressed'))
        f.writeframes(np.rint(np.clip(game, -1, 1) * 32767).astype('<i2').tobytes())
    print('Private audio', name, len(game), 'peak', float(np.max(np.abs(game))), flush=True)


def stage():
    return wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")')


def speak(number):
    require(desk.value('*FCWrenSay'), '0', 'quiet request')
    require(desk.value('*FCWrenVoice'), '0', 'quiet actor')
    require(do(f'player.AuxVarSetFlt "*FCWrenSay" {number}'), '1', 'requested playback')
    time.sleep(.18)
    print('Cue', number, desk.value('*FCWrenVoice'), flush=True)
    require(desk.value('*FCWrenVoice'), str(number), 'playing from archive')
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 12)
    time.sleep(.35)


def listen():
    print('Mix levels', [wire.script(f'GetGameVolume {i}', 3) for i in range(6)], flush=True)
    require(stage(), '110', 'native stage before diagnostic')
    actor = '(GetFormFromMod "FalloutNV.esm" "104C0F")'
    require(wire.script(actor + '.IsTalking'), '0', 'quiet speaker')
    if wire.state().get('any_menu') != '0':
        raise RuntimeError('Unexpected menu')
    with game_audio('clinic_playback', 29):
        time.sleep(.45)
        for cue in (101, 103, 108, 117):
            speak(cue)
        require(do('let rDoc := GetFormFromMod "FalloutNV.esm" "104C0F"',
                   'let rTopic := GetFormFromMod "FalloutNV.esm" "15E138"',
                   'rDoc.Say rTopic 1', refs='ref rDoc\nref rTopic\n'), '1', 'single native topic')
        desk.until(actor + '.IsTalking', '1', 2)
        desk.until(actor + '.IsTalking', '0', 6)
        time.sleep(.6)
    require(stage(), '110', 'native stage after diagnostic')
    print('End stage', stage(), 'unmodified native speech finished', flush=True)


def run(profile):
    recovery_wire.load(profile)
    listen()
