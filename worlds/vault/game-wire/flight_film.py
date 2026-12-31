"""Film one flight of graphics_wire, and lay two such films side by side: before and after.

film(folder, name) records inside a private run. The flat game hands over the pictures it drew, the simulated headset its final right eye.
Every picture keeps the moment it was made, so the films show the real pauses. No sound: this is a picture of time.
python -B flight_film.py <before> <after> <output.mp4> <title>    lays them side by side, starts both at the same moment, draws every frame time below
and repeats the worst moment of the first one slowly.
"""
from contextlib import contextmanager
import json
import mmap
from pathlib import Path
import queue
import struct
import subprocess
import sys
import threading
import time

FPS, SLOW = 60, 8
CANVAS, PANEL, GRAPH = (1920, 1080), (930, 620), (930, 210)
LEFT, TOP, GAP = 20, 110, 20
QUIET = {'creationflags': getattr(subprocess, 'CREATE_NO_WINDOW', 0)}
EYES = next((up / 'ttwvr-seated-controls/tests/record-eyes.py' for up in Path(__file__).resolve().parents if (up / 'ttwvr-seated-controls').is_dir()), None)
RING, SLOTS = 24, 8


def encoder(size, path, *rate):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', '%dx%d' % size, '-r', str(FPS), '-i', '-', '-an',
                             '-c:v', 'h264_nvenc', '-preset', 'p5', *rate, '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)],
                            stdin=subprocess.PIPE, **QUIET)


# --- inside the private run --------------------------------------------------------------------------------------------------------------------

class FlatCamera(threading.Thread):
    """Takes every picture the game drew from the memory it shares, with its time."""
    def __init__(self, clip):
        super().__init__(daemon=True)
        import wire
        self.wire, self.over, self.stamps, self.lost = wire, threading.Event(), [], 0
        name = f'FCFlight{time.time_ns()}'
        self.size = tuple(map(int, wire.order('film', name, 12).split()))
        self.slot = 8 + self.size[0] * self.size[1] * 4
        self.shared = mmap.mmap(-1, RING + SLOTS * self.slot, tagname=name)
        self.out = encoder(self.size, clip, '-rc', 'vbr', '-cq', '17', '-b:v', '0')
        self.waiting = queue.Queue(64)                    # half a gigabyte at most, for a second in which the encoder is slow
        self.writer = threading.Thread(target=self.write, daemon=True)
        self.writer.start()
        self.start()

    def write(self):
        while (picture := self.waiting.get()) is not None:
            self.out.stdin.write(picture)

    def run(self):
        at = struct.unpack_from('<q', self.shared, 16)[0]
        while not self.over.is_set():
            newest = struct.unpack_from('<q', self.shared, 16)[0]
            if newest <= at:
                time.sleep(.001)
                continue
            if newest - at > SLOTS - 2:
                self.lost += newest - at - (SLOTS - 2)
                at = newest - (SLOTS - 2)
            place = RING + at % SLOTS * self.slot
            self.stamps.append(struct.unpack_from('<q', self.shared, place)[0] / 1e7)
            self.waiting.put(self.shared[place + 8:place + self.slot])
            at += 1

    def end(self):
        self.wire.order('end film', '', 5)
        self.over.set()
        self.join(20)
        self.waiting.put(None)
        self.writer.join(20)
        self.out.stdin.close()
        if self.out.wait(30) or self.lost:
            raise RuntimeError(f'The camera lost {self.lost} pictures')
        return self.stamps


class EyeCamera:
    """The kit's own recorder of the final right eye."""
    def __init__(self, clip):
        import wire
        self.wire, self.clip, self.stop = wire, clip, clip.with_suffix('.stop')
        told = wire.headset('capture layers off', 'capture off', 'capture size 904 1104', 'video mono')          # the shape of one eye
        if told is not True:
            raise RuntimeError(f'The headset refused the camera: {told}')
        self.movie = subprocess.Popen([sys.executable, '-B', str(EYES), '--pid', wire.state()['process'], '--eye', 'right', '--out', str(clip), '--fps', str(FPS),
                                       '--busy', '--encoder', 'h264_nvenc', '--max-kbps', '30000', '--seconds', '40', '--stop-file', str(self.stop)],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **QUIET)
        ready = clip.with_suffix('.ready.json')
        end = time.monotonic() + 15
        while not ready.is_file():
            if self.movie.poll() is not None or time.monotonic() > end:
                self.movie.kill()
                raise RuntimeError('The eye recorder did not start: ' + self.movie.communicate()[0][-600:])
            time.sleep(.05)

    def end(self):
        self.stop.touch()
        said = self.movie.communicate(timeout=40)[0]
        if self.movie.returncode:
            raise RuntimeError('The eye recorder failed: ' + said[-600:])
        self.wire.headset('video off')
        rows = json.loads(self.clip.with_suffix('.json').read_text())['frames']
        for ending in ('.json', '.ready.json', '.stop'):
            self.clip.with_suffix(ending).unlink(missing_ok=True)
        return [row['sourceQpc'] / row['qpcFrequency'] for row in rows]


@contextmanager
def film(folder, name, flight, eyes):
    """flight is stream_wire: its orders say when the measured part began and what each frame took."""
    folder.mkdir(parents=True, exist_ok=True)
    clip, order, seen = folder / f'{name}.mp4', flight.timing, {}

    def timing(what, *lines):
        if what == 'end':
            seen['end'] = time.perf_counter()
        reply = order(what, *lines)
        if what == 'start':
            seen['start'] = time.perf_counter()
        else:
            seen['intervals'] = flight.intervals(reply)
        return reply

    camera = (EyeCamera if eyes else FlatCamera)(clip)
    flight.timing = timing
    try:
        yield
    finally:
        flight.timing = order
        seen['pictures'] = camera.end()
    (folder / f'{name}.json').write_text(json.dumps(seen))
    print('Filmed', name, len(seen['pictures']), 'pictures, worst frame', max(seen['intervals']), flush=True)


# --- the cutting room --------------------------------------------------------------------------------------------------------------------------

class Take:
    """One film read forward: the picture that was on the screen at a moment of the flight."""
    def __init__(self, clip, crop):
        import numpy
        self.numpy = numpy
        told = json.loads(clip.with_suffix('.json').read_text())
        self.times = [at - told['start'] for at in told['pictures']]
        self.took, self.length = told['intervals'], told['end'] - told['start']
        self.done, total = [], 0
        for ms in self.took:
            total += ms / 1000
            self.done.append(total)
        self.clip, self.crop = clip, crop
        self.rewind()

    def rewind(self):
        wide, tall = PANEL
        self.pipe = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(self.clip), '-vf', f'{self.crop}scale={wide}:{tall}:force_original_aspect_ratio=increase:flags=lanczos,'
                                      f'crop={wide}:{tall}', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, **QUIET)
        self.at, self.picture = -1, None

    def on_screen(self, moment):
        while self.picture is None or (self.at + 1 < len(self.times) and self.times[self.at + 1] <= moment):
            raw = self.pipe.stdout.read(PANEL[0] * PANEL[1] * 3)
            if len(raw) < PANEL[0] * PANEL[1] * 3:
                break
            self.at, self.picture = self.at + 1, self.numpy.frombuffer(raw, self.numpy.uint8).reshape(PANEL[1], PANEL[0], 3)
        return self.picture

    def close(self):
        self.pipe.stdout.close()
        self.pipe.kill()
        self.pipe.wait()

    def frames_until(self, moment):
        import bisect
        return bisect.bisect_right(self.done, moment)

    def worst(self):
        """The moment at which the longest frame began."""
        at = max(range(len(self.took)), key=self.took.__getitem__)
        return self.done[at] - self.took[at] / 1000


def compose(before, after, output, title, crop=''):
    import numpy
    from PIL import Image, ImageDraw, ImageFont
    font = lambda size, bold=False: ImageFont.truetype('C:/Windows/Fonts/' + ('segoeuib.ttf' if bold else 'segoeui.ttf'), size)
    big, middle, small = font(40, True), font(30, True), font(21)
    takes = Take(before, crop), Take(after, crop)
    names, colours = ('Before', 'With Smooth Land'), ((240, 120, 70), (110, 210, 130))
    length = min(take.length for take in takes)
    ceiling = 80

    def page(moment, note):
        sheet = Image.new('RGB', CANVAS, (18, 18, 20))
        draw = ImageDraw.Draw(sheet)
        draw.text((LEFT, 12), title, font=big, fill=(240, 236, 225))
        draw.text((LEFT, 66), note, font=small, fill=(180, 176, 168))
        for side, (take, name, colour) in enumerate(zip(takes, names, colours)):
            x = LEFT + side * (PANEL[0] + GAP)
            sheet.paste(Image.fromarray(take.on_screen(moment)), (x, TOP))
            y = TOP + PANEL[1] + 12
            shown = take.took[:take.frames_until(moment)]
            draw.text((x, y), name, font=middle, fill=colour)
            if shown:
                draw.text((x + GRAPH[0], y), f'worst frame so far {max(shown):.0f} ms', font=middle, fill=(240, 236, 225), anchor='ra')
            y += 48
            draw.rectangle((x, y, x + GRAPH[0], y + GRAPH[1]), fill=(28, 28, 32))
            for ms in (20, 40, 60):
                level = y + GRAPH[1] * (1 - ms / ceiling)
                draw.line((x, level, x + GRAPH[0], level), fill=(58, 58, 64))
                draw.text((x + 4, level - 25), f'{ms} ms', font=small, fill=(130, 128, 124))
            for ms, done in zip(shown, take.done):
                along = x + GRAPH[0] * min(1, done / length)
                draw.line((along, y + GRAPH[1], along, y + GRAPH[1] * (1 - min(ms, ceiling) / ceiling)), fill=colour, width=2)
        draw.text((LEFT, CANVAS[1] - 40), 'Each line is one frame: how long the game took for it. Shorter and more even is smoother.', font=small, fill=(180, 176, 168))
        return sheet

    pending = output.with_name(output.stem + '.part.mp4')
    out = encoder(CANVAS, pending, '-rc', 'vbr', '-cq', '19', '-b:v', '0', '-maxrate', '40M', '-bufsize', '60M')

    def show(sheet, times=1):
        raw = numpy.dstack((numpy.asarray(sheet)[:, :, ::-1], numpy.zeros((CANVAS[1], CANVAS[0]), numpy.uint8))).tobytes()
        for _ in range(times):
            out.stdin.write(raw)

    try:
        for number in range(int(length * FPS)):
            show(page(number / FPS, 'The same flight at 412 km/h, real speed'))
        worst = takes[0].worst()
        begin = max(0, worst - .3)
        for take in takes:
            take.close()
            take.rewind()
        for number in range(int(.8 * FPS * SLOW)):
            show(page(begin + number / FPS / SLOW, f'The longest pause of the first flight again, {SLOW} times slower'))
        show(page(begin + .8, f'The longest pause of the first flight again, {SLOW} times slower'), FPS)
    finally:
        for take in takes:
            take.close()
        out.stdin.close()
        failed = out.wait(60)
    if failed:
        raise RuntimeError('No film')
    pending.replace(output)


if __name__ == '__main__':
    compose(*map(Path, sys.argv[1:4]), *sys.argv[4:])
