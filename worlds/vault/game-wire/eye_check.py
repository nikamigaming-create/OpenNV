"""Read one complete, composed right eye for a bounded private visual check."""
from contextlib import contextmanager
import math
import mmap
from pathlib import Path
import struct
import time

import wire

HEADER = struct.Struct('<8I3Q2I')


def sim(*commands):
    result = wire.headset(*commands)
    if result is not True:
        raise RuntimeError('Simulator refused a command: ' + str(result))


def lens(mm):
    h, v = 18 / mm, 18 / mm * 9 / 16
    a, b, c, d = [math.degrees(math.atan(x)) for x in (1.42 * h, 1.05 * v, h, v)]
    sim(f'fov eye l -{a} {a} {b} -{b}', f'fov eye r -{a} {a} {b} -{b}', f'capture lens {c} {d}')


@contextmanager
def composing():
    try:
        sim('capture layers off', 'capture off', 'capture size 1920 1080', 'ipd 0.1', 'video mono')
        yield
    finally:
        sim('video off', 'capture off')


def photo(path):
    from PIL import Image
    pid = int(wire.state()['process'])
    name = f'Local\\TTWVR_Seated_FinalEyes_{pid}'
    with mmap.mmap(-1, 32 * 1024 * 1024, tagname=name, access=mmap.ACCESS_READ) as shared:
        deadline = time.monotonic() + 15
        first = HEADER.unpack(shared[:HEADER.size])[8]
        black = 0
        while time.monotonic() < deadline:
            time.sleep(.005)
            data = shared[:HEADER.size]
            seq, magic, _, w, h, stride, source, single, frame, *_ = HEADER.unpack(data)
            if magic != 0x53435631 or seq & 1 or source != pid or frame <= first + 4:
                continue
            if not single or (w, h, stride) != (1920, 1080, 7680):
                raise RuntimeError(f'Missing complete right eye, got {(w, h, stride, single)}')
            raw = shared[HEADER.size:HEADER.size + h * stride]
            if shared[:HEADER.size] != data:
                continue
            image = Image.frombytes('RGB', (w, h), raw, 'raw', 'BGRX')
            small = image.resize((96, 54)).convert('L')
            dark, bright = small.getextrema()
            if bright - dark < 30 or sum(small.histogram()[30:]) < 120:
                black += 1
                first = frame
                time.sleep(.22)
                continue
            image.save(path)
            print('Diagnostic right eye', frame, image.size, image.getextrema(), 'dark rejected', black, flush=True)
            return
        raise RuntimeError(f'No exposed right eye, rejected {black} dark samples')


def kiosk(root, tracing):
    output = Path(__file__).resolve().parents[1] / 'asterisk-build/lighting'
    output.mkdir(exist_ok=True)
    with composing():
        sim('hand l grip pose -0.33 0.85 -0.19 12 -53 6',
            'hand r grip pose 0.33 0.85 -0.19 -12 -53 -6',
            'spectator pose 0 1.5 0.32 0 -12 0')
        lens(17)
        time.sleep(3)
        photo(output / ('kiosk-rt.png' if tracing else 'kiosk-off.png'))
