"""Films the open game from its own pictures, sixty a second, with its own sound. It works where nobody sees the game: the wire hands
every picture over in shared memory, and the ear of the T4WVR project listens to that one process."""
import mmap
import os
import struct
import subprocess
import threading
import time

from game import T4WVR
from game_sound import mux

FPS, TICKS, SLOTS = 60, 10_000_000, 8
EAR = T4WVR / 'build/game-audio.exe'
SILENT = 10                               # seconds without a new picture after which the game counts as frozen


class Tape(threading.Thread):
    def __init__(self, game, path, seconds):
        super().__init__(daemon=True)
        self.game, self.path, self.wanted = game, path, round(seconds * FPS)
        self.frames, self.late, self.fault = [], 0, ''
        name = f'HighWater{time.time_ns()}'
        size = game._order('film', name).split()
        if len(size) != 2: raise SystemExit(f'The game cannot be filmed: {size}')
        wide, tall = map(int, size)
        self.size = 8 + wide * tall * 4
        self.shared = mmap.mmap(-1, 24 + SLOTS * self.size, tagname=name)
        self.stop = path.with_suffix('.stop')
        self.stop.unlink(missing_ok=True)
        self.ear = subprocess.Popen([EAR, game.state()['process'], str(path.with_suffix('.packets')), str(int(seconds) + 20), str(self.stop)], stdout=subprocess.PIPE, env=dict(os.environ, FC_AUDIO_FLOAT='1'))
        self.ear.stdout.readline()
        order = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{wide}x{tall}', '-r', str(FPS), '-i', '-', '-c:v', 'h264_nvenc', '-preset', 'p5', '-cq', '17', '-pix_fmt', 'yuv420p', str(path)]
        self.out = subprocess.Popen(order, stdin=subprocess.PIPE)
        self.start()

    def run(self):
        """Every picture goes to its own moment. When the game was too slow, the one before it stays."""
        written = lambda: struct.unpack_from('<q', self.shared, 16)[0]
        at, first, before, fresh = written(), None, None, time.time()
        while len(self.frames) < self.wanted:
            newest = written()
            if newest <= at:
                if time.time() - fresh > SILENT:
                    self.fault = f'The game has drawn nothing for {SILENT} seconds, the device says {self.game.state().get("device")}'
                    return
                time.sleep(.001)
                continue
            fresh, at = time.time(), max(at, newest - SLOTS + 2)
            place = 24 + at % SLOTS * self.size
            stamp, picture = struct.unpack_from('<q', self.shared, place)[0], self.shared[place + 8:place + self.size]
            at += 1
            first = first or stamp
            due = round((stamp - first) / TICKS * FPS)
            while before and len(self.frames) < min(due, self.wanted):
                self.late += 1
                self.keep(*before)
            if len(self.frames) <= due: self.keep(picture, stamp)
            before = picture, stamp

    def keep(self, picture, stamp):
        self.out.stdin.write(picture)
        self.frames.append({'sourceQpc': stamp, 'qpcFrequency': TICKS, 'frame': len(self.frames)})

    def done(self):
        """Waits for the end of the film and says what was wrong with it."""
        self.join()
        self.out.stdin.close()
        self.out.wait()
        self.game._order('end film', '')
        self.stop.touch()
        self.ear.wait(15)
        self.stop.unlink(missing_ok=True)
        if self.fault: raise SystemExit(self.fault)
        said = f'{self.late} of {len(self.frames)} pictures came late' if self.late else ''
        try: mux(self.path, {'frames': self.frames, 'encodedFrames': len(self.frames), 'fps': FPS})
        except RuntimeError as fault: said += f' {fault}'
        for kind in ('.packets', '.wav'): self.path.with_suffix(kind).unlink(missing_ok=True)
        self.shared.close()
        return said
