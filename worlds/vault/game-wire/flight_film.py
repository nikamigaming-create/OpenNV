"""Film one flight of graphics_wire, and lay two such films side by side: before and after.

film(folder, name) records inside a private run. The flat game hands over the pictures it drew, the simulated headset its final right eye.
Every picture keeps the moment it was made, so the films show the real pauses. No sound: this is a picture of time.
python -B flight_film.py <before> <after> <output.mp4> <title>    lays them side by side, starts both at the same moment, draws every frame time below
and repeats the worst moment of the first one slowly.
"""
from contextlib import contextmanager
import json
import mmap
import os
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
    # Keep the 4K feed packed BGRA all the way into NVENC. Requesting
    # YUV420P input would force CPU conversion of 500 million pixels/s.
    pixel = 'bgr0' if size == (3840, 2160) else 'yuv420p'
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', '%dx%d' % size, '-r', str(FPS), '-i', '-', '-an',
                             '-c:v', 'h264_nvenc', '-preset', 'p2' if pixel == 'bgr0' else 'p5',
                             *rate, '-pix_fmt', pixel, '-movflags', '+faststart', str(path)],
                            stdin=subprocess.PIPE, **QUIET)


# --- inside the private run --------------------------------------------------------------------------------------------------------------------

class FlatCamera(threading.Thread):
    """Takes every picture the game drew from the memory it shares, with its time."""
    def __init__(self, clip, *, capped=False):
        super().__init__(daemon=True)
        import wire
        self.wire, self.over, self.stamps, self.lost = wire, threading.Event(), [], 0
        name = f'FCFlight{time.time_ns()}'
        kind = 'film capped' if capped else 'film'
        width, height, *extra = map(int, wire.order(kind, name, 12).split())
        self.size, self.slots = (width, height), (extra[0] if capped else SLOTS)
        self.slot = 8 + self.size[0] * self.size[1] * 4
        try:
            self.shared = mmap.mmap(-1, RING + self.slots * self.slot, tagname=name)
            if struct.unpack_from('<3I', self.shared) != (width, height, self.slots):
                raise ValueError('The camera ring does not match the wire')
            self.uhd = capped and os.environ.get('FC_UHD_REEL') == '1'
            if self.uhd:
                if self.size != (3840, 2160) or self.slots != 8:
                    raise ValueError('Unexpected UHD buffer size')
                # A slow pipe write must not pin one of the game's eight
                # 32-bit slots. Reuse ten buffers on the 64-bit worker.
                if struct.calcsize('P') != 8:
                    raise RuntimeError('The UHD film worker requires 64-bit Python')
                self.spare = queue.Queue(10)
                for _ in range(self.spare.maxsize):
                    self.spare.put_nowait(bytearray(self.slot - 8))
                self.peak = 0
                self.clip, self.warm = clip, clip.with_suffix('.warm.mp4')
                self.out = encoder(self.size, self.warm, '-rc', 'vbr', '-cq', '17', '-b:v', '44M',
                                   '-maxrate', '58M', '-bufsize', '58M', '-tune', 'll', '-bf', '0',
                                   '-forced-idr', '1', '-force_key_frames', 'expr:eq(n,6)')
                # Initializing NVENC can take longer than the entire ring.
                # Prime it before starting the clock. Frame 6 is an IDR.
                zero = bytes(self.slot-8)
                for _ in range(6):
                    if self.out.stdin.write(zero) != len(zero):
                        raise RuntimeError('Incomplete camera warmup')
            elif capped and '1' in (os.environ.get('FC_CORNER_TEST'), os.environ.get('FC_DOOR_TEST')):
                self.out = encoder(self.size, clip, '-rc', 'vbr', '-cq', '17', '-b:v', '8M',
                                   '-maxrate', '10M', '-bufsize', '10M')
            else:
                self.out = encoder(self.size, clip, '-rc', 'vbr', '-cq', '17', '-b:v', '0')
        except BaseException:
            wire.order('end film', '', 5)
            if hasattr(self, 'out') and self.out.poll() is None:
                self.out.kill()
                self.out.wait()
            if hasattr(self, 'shared'):
                self.shared.close()
            raise
        self.waiting = queue.Queue(self.spare.maxsize if self.uhd else min(64, max(2, (256 << 20) // self.slot)))
        self.problem = None
        self.writer = threading.Thread(target=self.write, daemon=True)
        self.writer.start()
        self.start()

    def write(self):
        try:
            while (picture := self.waiting.get()) is not None:
                if self.out.stdin.write(picture) != len(picture):
                    raise OSError('Short frame write')
                if self.uhd:
                    self.spare.put_nowait(picture)
        except OSError as error:
            self.problem = error

    def run(self):
        at = struct.unpack_from('<q', self.shared, 16)[0]
        while self.problem is None:
            newest = struct.unpack_from('<q', self.shared, 16)[0]
            if newest <= at:
                if self.over.is_set():
                    return
                time.sleep(.001)
                continue
            if newest - at > self.slots - 2:
                self.lost += newest - at - (self.slots - 2)
                at = newest - (self.slots - 2)
            if self.uhd:
                try:
                    picture = self.spare.get(timeout=2)
                except queue.Empty as error:
                    self.problem = error
                    return
            place = RING + at % self.slots * self.slot
            self.stamps.append(struct.unpack_from('<q', self.shared, place)[0] / 1e7)
            if self.uhd:
                with memoryview(self.shared)[place + 8:place + self.slot] as frame:
                    memoryview(picture)[:] = frame
                self.peak = max(self.peak, self.spare.maxsize - self.spare.qsize())
            else:
                picture = self.shared[place + 8:place + self.slot]
            if struct.unpack_from('<q', self.shared, 16)[0] - at >= self.slots:
                self.lost += 1
            try:
                self.waiting.put(picture, timeout=5)
            except queue.Full as error:
                self.problem = error
            at += 1

    def end(self):
        try:
            if self.uhd:
                time.sleep(.25)  # drain the last three asynchronous readbacks
            reply = self.wire.order('end film', '', 5)
            self.over.set()
            self.join(10)
            if self.is_alive() or self.problem is not None:
                raise RuntimeError('Encoder could not keep up') from self.problem
            self.waiting.put(None, timeout=10)
            self.writer.join(20)
            if self.writer.is_alive() or self.problem is not None:
                raise RuntimeError('Encoder stopped reading frames') from self.problem
            self.out.stdin.close()
            if self.out.wait(30) or reply != 'ended':
                raise RuntimeError(f'Camera failed to finalize ({reply})')
            missed = struct.unpack_from('<I', self.shared, 12)[0]
            if self.lost or missed:
                raise RuntimeError(f'Camera lost {self.lost} ring pictures and {missed} device copies')
            if self.uhd:
                print('Filmed UHD peak buffer use', self.peak, 'of', self.spare.maxsize, flush=True)
                # Discard exactly the six initialization frames. Every
                # retained frame must have a distinct game-clock sample.
                subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.1', '-i', self.warm,
                                '-map', '0:v:0', '-c', 'copy', self.clip], check=True, timeout=25, **QUIET)
                self.warm.unlink()
            return self.stamps
        finally:
            self.over.set()
            if self.out.poll() is None:
                self.out.kill()
                self.out.wait()
            if self.writer.is_alive():
                try:
                    self.waiting.put_nowait(None)
                except queue.Full:
                    pass
                self.writer.join(2)
            if not self.is_alive():
                self.shared.close()


class EyeCamera:
    """The kit's own recorder of the final right eye."""
    def __init__(self, clip, view=('capture size 904 1104',)):                                                   # the shape of one eye
        import wire
        self.wire, self.clip, self.stop = wire, clip, clip.with_suffix('.stop')
        told = wire.headset('capture layers off', 'capture off', *view, 'video mono')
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
def film(folder, name, flight, eyes, *, timed=False):
    """flight is stream_wire: its orders say when the measured part began and what each frame took."""
    folder.mkdir(parents=True, exist_ok=True)
    clip, order, seen = folder / f'{name}.mp4', flight.timing, {}
    if timed and (eyes or clip.exists() or clip.with_suffix('.json').exists()):
        raise ValueError('Use a fresh output for a direct flat comparison')

    def timing(what, *lines):
        if what == 'end':
            seen['end'] = time.perf_counter()
        reply = order(what, *lines)
        if what == 'start':
            seen['start'] = time.perf_counter()
        else:
            seen['intervals'] = flight.intervals(reply)
        return reply

    camera = EyeCamera(clip) if eyes else FlatCamera(clip, capped=bool(timed))
    flight.timing = timing
    complete = False
    try:
        yield
        complete = True
    finally:
        flight.timing = order
        try:
            seen['pictures'] = camera.end()
        except Exception:
            if complete:
                complete = False
                raise
        finally:
            if timed and not complete:
                clip.unlink(missing_ok=True)
    if timed:
        import ctypes
        import wire
        hz = ctypes.c_int64()
        if not ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(hz)) or hz.value <= 0:
            raise RuntimeError('No capture clock')
        _, _, start, end, *_ = (wire.WIRE / 'flight.window').read_text().split()
        seen.update(start=float(start), end=float(end), route=timed)
        stamps = [stamp * (1e7 / hz.value) for stamp in seen['pictures']]
        if (not stamps or any(b <= a for a, b in zip(stamps, stamps[1:])) or
                not stamps[0] < seen['start'] < seen['end'] < stamps[-1] or
                abs((seen['end'] - seen['start']) * 1000 - sum(seen['intervals'])) > .25):
            raise RuntimeError('Incomplete film or inconsistent clock')
        seen['pictures'] = stamps
    (folder / f'{name}.json').write_text(json.dumps(seen))
    print('Filmed', name, len(seen['pictures']), 'pictures, worst frame', max(seen['intervals']), flush=True)


# --- the cutting room --------------------------------------------------------------------------------------------------------------------------

class Take:
    """One film read forward: the picture that was on the screen at a moment of the flight."""
    def __init__(self, clip, crop, *, panel=PANEL):
        import numpy
        self.numpy = numpy
        told = json.loads(clip.with_suffix('.json').read_text())
        self.times = [at - told['start'] for at in told['pictures']]
        self.took, self.length = told['intervals'], told['end'] - told['start']
        self.done, total = [], 0
        for ms in self.took:
            total += ms / 1000
            self.done.append(total)
        self.clip, self.crop, self.panel = clip, crop, panel
        self.rewind()

    def rewind(self):
        wide, tall = self.panel
        self.pipe = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(self.clip), '-vf', f'{self.crop}scale={wide}:{tall}:force_original_aspect_ratio=increase:flags=lanczos,'
                                      f'crop={wide}:{tall}', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, **QUIET)
        self.at, self.picture = -1, None

    def on_screen(self, moment):
        width, height = self.panel
        while self.picture is None or (self.at + 1 < len(self.times) and self.times[self.at + 1] <= moment):
            raw = self.pipe.stdout.read(width * height * 3)
            if len(raw) < width * height * 3:
                raise RuntimeError('Video ended before its frame timestamps')
            self.at, self.picture = self.at + 1, self.numpy.frombuffer(raw, self.numpy.uint8).reshape(height, width, 3)
        return self.picture

    def close(self):
        self.pipe.kill()
        self.pipe.wait()
        self.pipe.stdout.close()

    def frames_until(self, moment):
        import bisect
        # Subtracting QPC timestamps and summing intervals round differently.
        # The full-run panel must always include the terminal interval.
        if moment >= self.length:
            return len(self.done)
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
