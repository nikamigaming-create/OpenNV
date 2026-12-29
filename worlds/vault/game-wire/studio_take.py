"""Short, bounded recordings from one hidden worker. No system mix or microphone."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import wire
from machine_wire import CONTROLS
from dispatch_stage import SOUND
import check_take as verify
from game_sound import mux
from eye_check import composing

BUILD = Path(__file__).resolve().parents[1] / 'asterisk-build'
TAKES = BUILD / 'takes'


def wait_for(child, ready):
    end = time.monotonic() + 12
    while time.monotonic() < end:
        if child.poll() is not None:
            break
        if ready.is_file():
            try:
                return json.loads(ready.read_bytes())
            except (OSError, ValueError):
                pass
        time.sleep(.03)
    raise RuntimeError('No start clock from the final eye')


def reference(folder, name):
    if name.startswith('Doc_'):
        import verify_dialogue
        _, info, response = name.split('_')
        archive = BUILD.parent / 'cast-runtime/local/flat-capture/game/Data/Fallout - Voices1.bsa'
        return verify_dialogue.reference(archive, 'maleuniquedocmitchell', int(info, 16), int(response))
    return verify.reference(folder / (name + '.wav'))


def menu_state():
    state = wire.state()
    return (int(state['process']), state.get('main_menu'), state.get('cell'), wire.script('GetActiveMenuMode'))


def validate(clip, pid, ready, names, title):
    meta = json.loads(clip.with_suffix('.json').read_bytes())
    # Even if a take fails, keep a diagnosis of its other channels.
    first = meta['frames'][0]
    start = first['sourceQpc'] / first['qpcFrequency']
    length = round(meta['encodedFrames'] * verify.RATE / meta['fps'])
    print('Preview cadence', meta['encodedFrames'], meta['repeatedFrames'],
          round(start - ready['startQpcSeconds'], 4), flush=True)
    verify.require((meta['width'], meta['height']) == (1920, 1080), 'Need the complete right eye')
    folder = wire.WIRE.parent / 'dispatch' / SOUND
    cues = {name: reference(folder, name) for name in names}
    with clip.with_suffix('.packets').open('rb') as raw:
        game = verify.read_packets(raw, start, length, scene=True)
    print('Game clock', clip.stem, verify.find_cues(game, cues), flush=True)
    cuts = None
    if title:
        print('First title publication', title,
              sorted({(f['projectionViews'], f['layers']) for f in meta['frames']}), flush=True)
        verify.check_title(meta, ready, pid, *title)
    else:
        try:
            verify.check_frames(meta, ready, pid, scene=True)
        except ValueError as reason:
            if clip.stem != 'Atlas':
                raise
            print('Rejected full map take', reason, flush=True)
            cuts = verify.clean_intervals(meta, ready, pid)
            print('Independent usable ranges', cuts, flush=True)
    import private_renderer as renderer
    runtime = wire.WIRE.parent
    verify.check_lighting((runtime / 'renderer' / renderer.INI).read_text(encoding='cp1252'),
                          (runtime / 'organizer/native/FalloutNV/TTWVR.log').read_text(errors='replace'))
    mux(clip, meta)
    movie = verify.decode_movie(clip, meta, length)
    print('Decoded take', clip.stem, meta['encodedFrames'], meta['repeatedFrames'],
          verify.find_cues(movie, cues), flush=True)
    return cuts


@contextmanager
def record(name, seconds, *cues, keep=False, review=None):
    import flat_desktop
    from rt_trial import RECORD, TRACING
    flat_desktop.guard()
    worker = wire.WIRE.parent
    if (worker.parent != BUILD.parent or not worker.name.startswith('private-wire-')
            or worker != worker.resolve() or not name.isidentifier() or not TRACING or not RECORD
            or not 1 <= seconds <= (verify.SCENE_SECONDS if name == 'Atlas' else 60)):
        raise ValueError('Expected a bounded private RT worker')
    output = worker / 'take' / name
    output.mkdir(parents=True)
    pid = int(wire.state()['process'])
    clip = output / (name + '.mp4')
    title = [menu_state()] if name == 'Title' else []
    stop = output / 'cut'
    after = output / 'audio-stop'
    children = []

    def spawn(*args, **kwargs):
        child = subprocess.Popen([str(arg) for arg in args],
                                 creationflags=subprocess.CREATE_NO_WINDOW, **kwargs)
        children.append(child)
        return child

    with composing():
        try:
            sound = spawn(CONTROLS / 'build/game-audio.exe', pid, clip.with_suffix('.packets'),
                          seconds + 9, after, stdout=subprocess.PIPE,
                          env=dict(os.environ, FC_AUDIO_FLOAT='1'))
            if sound.stdout.readline().strip() != b'ready':
                raise RuntimeError('No process-only audio clock')
            time.sleep(.4)
            movie = spawn(sys.executable, '-B', CONTROLS / 'tests/record-eyes.py',
                          '--pid', pid, '--eye', 'right', '--out', clip,
                          '--fps', '24', '--busy', '--encoder', 'h264_nvenc', '--max-kbps', 16000,
                          '--seconds', seconds, '--stop-file', stop)
            ready = wait_for(movie, clip.with_suffix('.ready.json'))
            print('Recording', name, ready, flush=True)
            yield ready
            if movie.poll() is not None or sound.poll() is not None:
                raise RuntimeError('Overran time limit or recorder stopped during take')
        finally:
            stop.touch()
            time.sleep(.6)
            after.touch()
            for child in children:
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=3)
    if any(child.returncode for child in children):
        raise RuntimeError('Recorder failure')
    if title:
        title.append(menu_state())
    # A scheduled review still runs on exception when the ExitStack closes.
    # This allows an adjacent take to catch the next line after an area load.
    if review is None:
        _publish(worker, clip, pid, ready, cues, title, keep)
    else:
        review.callback(_publish, worker, clip, pid, ready, cues, title, keep)


def _publish(worker, clip, pid, ready, cues, title, keep):
    output = clip.parent
    name = clip.stem
    if output != worker / 'take' / name or clip.resolve() != clip:
        raise RuntimeError('Unexpected take location')
    try:
        cuts = validate(clip, pid, ready, cues, title)
    except ValueError:
        # Keep one private frame of a rejected take for framing diagnosis.
        frame = BUILD / 'lighting' / ('rejected-' + name + '.png')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '3.4', '-i', str(clip),
                        '-frames:v', '1', str(frame)], creationflags=subprocess.CREATE_NO_WINDOW)
        data = json.loads(clip.with_suffix('.json').read_bytes())['frames']
        print('Preview cadence repeats by second',
              [sum(f['repeated'] for f in data[i:i+24]) for i in range(0, len(data), 24)], flush=True)
        raise
    if keep:
        TAKES.mkdir(exist_ok=True)
        if TAKES.resolve() != TAKES:
            raise RuntimeError('Unexpected take folder')
        if cuts:
            # Source lives outside the accepted takes. Require explicit in/out
            # points and a second check before using any of it in an edit.
            report = BUILD / 'lighting/atlas-ranges.json'
            report.write_text(json.dumps(cuts))
            clip.replace(report.with_suffix('.mp4'))
        else:
            clip.replace(TAKES / clip.name)
    # This directory was created exclusively for this single take. Release
    # the raw audio and frame metadata before the next recorder starts.
    if output.resolve() != output or output.parent != worker / 'take':
        raise RuntimeError('Unexpected recording path')
    for item in output.iterdir():
        if not item.is_file() or item.resolve() != item or item.is_symlink():
            raise RuntimeError('Unexpected recording output')
        item.unlink()
    output.rmdir()
