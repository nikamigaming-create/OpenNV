"""Private diagnostic of the dispatch radio using the pilot and short test noises."""
from pathlib import Path
import os
import random
import re
import struct
import time
import wave


TREE = Path(__file__).resolve().parents[4]
SLOT = TREE / 'tmp/road-voice'
PILOT = ('WrenDispatch', 'WrenPocket', 'WrenLate')
PLUGINS = ()
WISHES = (('fDefaultMasterVolume', 0), ('bMultiThreadAudio', 0))


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def task(root, wire):
    require(root.parent == Path(wire.__file__).resolve().parents[1]
            and re.fullmatch(r'private-wire-[\w-]+', root.name)
            and root.resolve() == root and wire.WIRE == root / 'wire'
            and wire.WIRE.resolve() == wire.WIRE, 'Private wire folder required')


def prepare(root):
    import flat_desktop
    import wire
    flat_desktop.guard()
    task(root, wire)
    require(not os.environ.get('FC_PRIVATE_RENDERER') and not os.environ.get('FC_DISPATCH_RECORD'),
            'This is a silent wire test only')
    sound = root / 'dispatch-test/sound/fx/FCDispatch'
    sound.mkdir(parents=True)
    for name in PILOT:
        file = SLOT / 'pilot' / (name + '.wav')
        require(file.resolve() == file and file.stat().st_nlink == 1 and file.stat().st_size < 600000,
                'Expected independent original pilot')
        with (sound / file.name).open('xb') as target:
            target.write(file.read_bytes())
    for name, channels in (('DeskSwitch', 1), ('RoadEngine', 2)):
        noise = random.Random(channels)
        raw = b''.join(struct.pack('<h', noise.randint(-128, 128)) for _ in range(4410 * channels))
        with wave.open(str(sound / (name + '.wav')), 'wb') as output:
            output.setparams((channels, 2, 44100, 0, 'NONE', 'PCM'))
            output.writeframes(raw)
    radio = SLOT / 'radio'
    plugin = radio / 'NVSE/Plugins/OpenNVRadio.dll'
    require(plugin.resolve() == plugin and plugin.is_file() and plugin.stat().st_nlink == 1,
            'Expected an independent local radio build')
    return {'Dispatch samples': root / 'dispatch-test', 'Dispatch radio': radio}


def run(profile):
    import flat_desktop as booth
    import flat_game as flat
    import room
    import wire
    booth.guard()
    root = wire.WIRE.parent
    task(root, wire)
    require(flat.HOME == root / 'organizer' and profile == flat.HOME / 'profiles/new-vegas',
            'Requires disposable New Vegas profile')
    pid = int(wire.state()['process'])
    require(pid in flat.games(), 'Not our worker')
    room.enter()
    require(wire.wait('cell', '000800 kind 57', 6), 'Missing vault')
    log = wire.WIRE / 'dispatch.log'

    def state(key):
        return int(float(wire.script(f'player.AuxVarGetFlt "*FC{key}"', 2)))

    def ask(**values):
        require(pid in flat.games() and int(wire.state()['process']) == pid, 'Worker changed')
        booth.guard()
        result = room.do(*(f'player.AuxVarSetFlt "*FC{k}" {value}' for k, value in values.items()))
        require(result in ('1', '1.0'), 'AuxVar request failed')

    try:
        require(log.is_file(), 'No private radio trace')
        before = log.read_text(encoding='ascii')
        require('clock silent' in before and 'ready dispatch 1' in before
                and ' start ' not in before and ' loop ' not in before,
                'Expected silent, ready and unrequested')
        errors = []
        for cue, expected in ((22, -1), (4, -2)):
            ask(WrenSay=cue)
            time.sleep(.14)
            errors.append((cue, state('WrenSay'), state('WrenVoice')))
        observed = []
        for cue in range(1, 4):
            concurrent = {'DeskFX': 1, 'RoadLoop': 1, 'RoadPitch': .6} if cue == 1 else {}
            ask(WrenSay=cue, **concurrent)
            time.sleep(.14)
            current = state('WrenVoice')
            ack = state('WrenSay')
            if cue == 1:
                ask(RoadPitch=1.6)
            deadline = time.monotonic() + 7
            while state('WrenVoice') > 0 and time.monotonic() < deadline:
                time.sleep(.14)
            observed.append((cue, ack, current, state('WrenVoice')))
            if cue == 1:
                ask(RoadLoop=0)
        time.sleep(.2)
        rows = log.read_text(encoding='ascii')
        require(errors == [(22, 0, -1), (4, 0, -2)] and
                observed == [(c, 0, c, 0) for c in (1, 2, 3)], f'Unexpected states {errors} {observed}')
        for cue in (*PILOT, 'DeskSwitch'):
            with wave.open(str(root / 'dispatch-test/sound/fx/FCDispatch' / (cue + '.wav'))) as f:
                frames = f.getnframes()
            require(rows.count(f' finish {cue} {frames} ') == 1, 'Incomplete playback ' + cue)
        ended = re.findall(r' stop RoadEngine (\d+) ', rows)
        require(rows.count(' loop RoadEngine 4410 ') == 1 and len(ended) == 1 and int(ended[0]) > 8820
                and state('DeskFX') == 0 and state('RoadLoop') == 0, 'Incomplete looping engine')
        start, finish = rows.index(' start WrenDispatch '), rows.index(' finish WrenDispatch ')
        require(start < rows.index(' start DeskSwitch ') < rows.index(' finish DeskSwitch ') < finish
                and start < rows.index(' loop RoadEngine ') < finish < rows.index(' stop RoadEngine '),
                'Channels did not play concurrently')
        print('FC_WREN_RADIO_PASS silent test', pid, observed, flush=True)
    except Exception as error:
        info = log.read_text(encoding='ascii')[-600:] if log.is_file() else ''
        raise RuntimeError(f'{error} {info}') from None
    finally:
        if log.is_file():
            print(log.read_text(encoding='ascii')[-740:], flush=True)
