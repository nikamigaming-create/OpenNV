"""Bounded flat gameplay recording. Reads only the private game's own backbuffer."""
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
         'salvage-pickup': 145,
         'skiff-chase': 168, 'kestrel-chase': 385,
         'jackrabbit-chase': 145, 'night-mail-chase': 165, 'pioneer-chase': 140, 'fleet-77-chase': 140,
         'capital-to-keys': 930, 'air-to-sea': 455, 'westbound': 170}


class Reader(threading.Thread):
    """Place the actual game frames on a real-time clock. Disclose gaps and repeats."""
    def __init__(self, shared, pipe, limit):
        super().__init__(daemon=True)
        self.shared, self.pipe, self.limit = shared, pipe, limit
        self.stop = threading.Event()
        self.error = None
        self.count = self.missed = self.repeats = 0
        self.longest = 0.
        freq = ctypes.c_longlong()
        if not ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(freq)) or freq.value < 1:
            raise RuntimeError('Missing frame clock')
        self.freq = freq.value

    def run(self):
        try:
            self.transfer()
        except Exception as exc:
            self.error = exc

    def transfer(self):
        size = 8 + SIZE[0] * SIZE[1] * 4
        first = last = None
        previous = None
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
            start = HEADER + at % SLOTS * size
            stamp = struct.unpack_from('<q', self.shared, start)[0]
            at += 1
            if first is None:
                first = stamp
            if last is not None:
                if stamp <= last:
                    raise RuntimeError('Non-monotonic frame clock')
                self.longest = max(self.longest, (stamp - last) / self.freq)
            last = stamp
            due = round((stamp - first) / self.freq * FPS)
            if due > self.limit * FPS:
                raise TimeoutError('Exceeded clip budget')
            if due < self.count:
                continue
            image = self.shared[start + 8:start + size]
            if struct.unpack_from('<q', self.shared, start)[0] != stamp:
                self.missed += 1
                continue
            if previous is None:
                previous = image
            while self.count < due:
                self.pipe.write(previous)
                self.count += 1
                self.repeats += 1
            self.pipe.write(image)
            self.count += 1
            previous = image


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
    encoder = subprocess.Popen(['ffmpeg', '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'bgr0',
                                '-s', '1920x1080', '-r', str(FPS), '-i', 'pipe:0', '-an', '-c:v', 'h264_nvenc',
                                '-preset', 'p4', '-rc', 'vbr', '-cq', '19', '-b:v', '5200k', '-maxrate', '7400k',
                                '-bufsize', '9200k', '-g', '60', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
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
              'lost', reader.missed, 'worst source gap', round(reader.longest * 1000, 2), 'ms', flush=True)
        if reader.error is not None:
            raise reader.error
        if encoder.returncode or reader.count < FPS or reader.is_alive() or clip.stat().st_size > 910_000_000:
            raise RuntimeError('No valid gameplay recording')
        clip.replace(output)
    finally:
        clip.unlink(missing_ok=True)
