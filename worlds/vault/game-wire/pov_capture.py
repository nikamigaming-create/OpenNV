"""Bounded flat gameplay recording. Reads only the private game's own backbuffer."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import ctypes
import mmap
from pathlib import Path
import secrets
import struct
import subprocess
import threading
import time

import private_keys
import wire

FPS = 30
SIZE = 1920, 1080
HEADER = 24
SLOTS = 8
ROOT = Path(__file__).resolve().parents[2]
TAKES = {'jackrabbit': 100, 'night-mail': 115, 'pioneer': 110, 'fleet-77': 110,
         'drivables-jackrabbit': 62, 'drivables-flatbed': 52, 'drivables-launch': 64, 'drivables-twin': 86, 'drivables-runway': 86, 'drivables-horse': 52,
         'drivables-runner': 60, 'drivables-ram': 60, 'drivables-relay': 60, 'drivables-tug': 60,
         'drivables-bend': 70, 'drivables-span': 70, 'drivables-departure': 64, 'drivables-crossing': 65,
         'drivables-toll': 62,
         'drivables-canaveral': 44,
         'survey-fct01': 22, 'survey-fct02': 22, 'survey-fct03': 22,
         'road-chase': 60, 'road-hauler': 60, 'road-launch': 60, 'road-twin': 86, 'road-train': 60,
         'salvage-pickup': 145, 'field-repair': 148,
         'skiff-chase': 168, 'kestrel-chase': 385,
         'jackrabbit-chase': 145, 'night-mail-chase': 165, 'pioneer-chase': 140, 'fleet-77-chase': 140,
         'capital-to-keys': 930, 'air-to-sea': 455, 'westbound': 170}


def nearest_frames(first, previous, current, written, frequency, limit):
    """Select the closest real exposure on each output tick, never blend."""
    if previous > current or previous < first or frequency <= 0:
        raise ValueError('Invalid capture clock')
    right = (current - first) * FPS
    left = (previous - first) * FPS
    if right > limit * FPS * frequency:
        raise TimeoutError('Exceeded clip budget')
    while written * frequency <= right:
        yield previous if written * frequency * 2 < left + right else current
        written += 1


class Reader(threading.Thread):
    """Keep reading the game's ring while the video encoder drains its pipe."""
    def __init__(self, shared, pipe, limit):
        super().__init__(daemon=True)
        self.shared, self.pipe, self.limit = shared, pipe, limit
        self.stop = threading.Event()
        self.error = None
        self.count = self.missed = self.repeats = 0
        self.longest = self.worst_at = 0.
        self.stalls = 0
        self.exposures = []
        self.holds = []
        freq = ctypes.c_longlong()
        if not ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(freq)) or freq.value < 1:
            raise RuntimeError('Missing frame clock')
        self.freq = freq.value

    def run(self):
        try:
            # Keep at most eight immutable frames (64 MiB) outside the
            # shared ring. A lagging encoder must never rewrite the clock.
            pending = deque()
            with ThreadPoolExecutor(max_workers=1) as writer:
                def submit(frame):
                    if len(pending) >= SLOTS:
                        pending.popleft().result()
                    pending.append(writer.submit(self.write, frame))

                self.transfer(submit)
                while pending:
                    pending.popleft().result()
        except Exception as exc:
            self.error = exc

    def write(self, frame):
        if self.pipe.write(frame) != len(frame):
            raise OSError('Incomplete video frame')

    def transfer(self, submit):
        size = 8 + SIZE[0] * SIZE[1] * 4
        first = previous = previous_slot = last_sent = image = None
        at = 0
        until = time.monotonic() + self.limit
        while not self.stop.is_set():
            if time.monotonic() >= until:
                raise TimeoutError('Reached the private recording limit')
            newest = struct.unpack_from('<q', self.shared, 16)[0]
            if newest <= at:
                time.sleep(.002)
                continue
            if newest - at > SLOTS - 2:
                self.missed += newest - at - (SLOTS - 2)
                at = newest - (SLOTS - 2)
                previous_slot = None
            start = HEADER + at % SLOTS * size
            stamp = struct.unpack_from('<q', self.shared, start)[0]
            at += 1
            if first is None:
                first = previous = stamp
            else:
                if stamp <= previous:
                    raise RuntimeError('Non-monotonic frame clock')
                gap = (stamp - previous) / self.freq
                if gap > self.longest:
                    self.longest, self.worst_at = gap, (stamp - first) / self.freq
                self.stalls += int(gap > .050)
            second = (stamp - first) // self.freq
            if second > self.limit:
                raise TimeoutError('Reached the private recording limit')
            while len(self.exposures) <= second:
                self.exposures.append(0)
                self.holds.append(0)
            self.exposures[second] += 1
            for selected in nearest_frames(first, previous, stamp, self.count, self.freq, self.limit):
                if selected == last_sent:
                    self.repeats += 1
                    self.holds[self.count // FPS] += 1
                else:
                    slot = start if selected == stamp else previous_slot
                    if slot is None:
                        raise RuntimeError('Required exposure expired')
                    image = self.shared[slot + 8:slot + size]
                    if struct.unpack_from('<q', self.shared, slot)[0] != selected:
                        raise RuntimeError('Frame overwritten during readback')
                    last_sent = selected
                submit(image)
                self.count += 1
            previous, previous_slot = stamp, start


@contextmanager
def take(title):
    """Only the explicitly requested local clips survive a successful run."""
    private_keys.private_game()
    limit = TAKES[title]
    dest = ROOT / 'outputs/asterisk'
    if dest.resolve() != dest or not dest.is_dir() or wire.WIRE.parent.parent != ROOT / 'local':
        raise RuntimeError('Expected a project-local private take')
    clip = wire.WIRE.parent / ('view-' + title + '.mp4')
    output = dest / ('driver-' + title + '.mp4')
    if clip.exists() or clip.resolve() != clip or output.resolve() != output:
        raise RuntimeError('Invalid capture path')
    # No system capture. Music, radio and the entire audio track are off.
    # Fast road detail needs more bits than a static inspection. Keep a
    # conservative peak below the per-take budget even on a long voyage.
    peak = min(26000, 7_000_000 // limit)
    encoder = subprocess.Popen(['ffmpeg', '-v', 'error', '-n', '-threads', '2', '-filter_threads', '2',
                                '-f', 'rawvideo', '-pix_fmt', 'bgr0',
                                '-s', '1920x1080', '-r', str(FPS), '-i', 'pipe:0', '-an', '-c:v', 'h264_nvenc',
                                '-preset', 'p4', '-rc', 'vbr', '-cq', '16', '-b:v', f'{peak * 2 // 3}k',
                                '-maxrate', f'{peak}k', '-bufsize', f'{2 * peak}k', '-g', '60', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                str(clip)], stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
    reader = shared = None
    name = 'FCPOV' + secrets.token_hex(9)
    try:
        try:
            answer = wire.order('film', name, 12)
            if answer.split() != ['1920', '1080']:
                raise RuntimeError('Unexpected capture dimensions ' + answer)
            shared = mmap.mmap(-1, HEADER + SLOTS * (8 + SIZE[0] * SIZE[1] * 4), tagname=name, access=mmap.ACCESS_READ)
            if struct.unpack_from('<III', shared) != (*SIZE, SLOTS):
                raise RuntimeError('Invalid private film mapping')
            reader = Reader(shared, encoder.stdin, limit)
            reader.start()
            print('Highway recording', title, limit, 's limit', flush=True)
            yield reader
        finally:
            if reader is not None:
                reader.stop.set()
            try:
                if wire.alive():
                    wire.order('end film', '', 5)
            finally:
                if reader and reader.is_alive():
                    reader.join(6)
                if reader and reader.is_alive():
                    encoder.kill()
                    reader.join(3)
                try:
                    encoder.stdin.close()
                    encoder.wait(timeout=15)
                finally:
                    if encoder.poll() is None:
                        encoder.kill()
                        encoder.wait()
                    if shared is not None:
                        shared.close()
        print('Highway captured', title, reader.count, 'frames, repeated', reader.repeats,
              'lost', reader.missed, 'worst source gap', round(reader.longest * 1000, 2), 'ms',
              'at', round(reader.worst_at, 3), 's, gaps over 50 ms', reader.stalls, flush=True)
        if reader.error is not None:
            raise reader.error
        print('Highway capture source frames / held frames by second',
              *(f'{n}/{h}' for n, h in zip(reader.exposures, reader.holds, strict=True)), flush=True)
        if encoder.returncode or reader.count < FPS or reader.is_alive() or clip.stat().st_size > 910_000_000:
            raise RuntimeError('No valid gameplay recording')
        # Reject a damaged ring or a severely stuttering export before
        # it can replace an earlier, usable recording in the current slot.
        if reader.missed or reader.repeats * 10 > reader.count:
            raise RuntimeError('Review capture timing before replacing the film')
        clip.replace(output)
    finally:
        clip.unlink(missing_ok=True)
