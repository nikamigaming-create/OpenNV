"""Build the short, silent project preview from local captures, at source speed.

Keep the edit list in the tree. Footage, chapter timing reports and all
intermediate frames remain private. Run after the selected takes have passed
inspection. A changing input or short decode never replaces an existing cut.
"""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HOME = Path(__file__).resolve().parents[2]
OUT = HOME / 'outputs'
SCRATCH = HOME / 'tmp/hill'
TARGET = OUT / 'asterisk/open-road.mp4'
FPS = 30

# Source, source in-point, duration, place, type. Separate archived area views
# from current route tests and other engines. Every shot runs at source speed.
CHAPTERS = [
    ('the-long-haul-across-america-rt', 10.6, 3.1, 'THE LONG HAUL', 'THE WAR ROOM    /    MAP TABLE'),
    ('across-america-license-rt', 49.95, 3.0, 'Your first licence', 'WAR ROOM    /    EARLIER BUILD'),
    ('driver-drivables-departure', 17.6, 3.6, 'Sandy Valley', 'JACKRABBIT    /    CAB VIEW'),
    ('driver-drivables-runner', 3.6, 2.5, 'Needleback', 'CHASSIS TEST    /    CHASE VIEW'),
    ('driver-drivables-span', 5.5, 4.0, 'Rustwater', 'BRIDGE TEST    /    CAB VIEW'),
    ('driver-night-mail-chase', 51.9, 3.6, 'Night Mail', 'GUIDED RAIL    /    EARLIER BUILD'),
    ('driver-night-mail-chase', 65.7, 2.1, 'Night Mail', 'GUIDED RAIL    /    EARLIER BUILD'),
    ('driver-drivables-runway', 12.4, 7.7, 'The western strip', 'DRIVABLES    /    TEST TAKEOFF'),
    ('Older worlds/Flight over the Fallout 1 land', 22.9, 3.3, 'Southern California', 'FALLOUT 1    /    EARLIER FLYOVER'),
    ('Older worlds/Flight over the Fallout 2 land', 26.4, 3.3, 'New California', 'FALLOUT 2    /    EARLIER FLYOVER'),
    ('OpenNV the program/New Vegas from the air', 32.0, 3.0, 'The Mojave', 'OPENNV    /    SEPARATE ENGINE TEST'),
    ('OpenNV the program/Fallout 3 from the air', 84.7, 3.0, 'Washington, DC', 'OPENNV    /    SEPARATE ENGINE TEST'),
    ('driver-survey-fct01', 2.0, 3.5, 'Brahmin Wood', 'TACTICS    /    CAMERA SURVEY'),
    ('driver-survey-fct02', 2.0, 3.2, 'Freeport', 'TACTICS    /    CAMERA SURVEY'),
    ('driver-survey-fct03', 2.0, 3.2, 'Rock Falls', 'TACTICS    /    CAMERA SURVEY'),
    ('driver-drivables-canaveral', 17.4, 4.9, 'Cape Canaveral', 'DRIVABLES    /    OPEN WATER TEST'),
    ('High Water/The fight in the swamp', 6.5, 3.5, 'The Glades', 'HIGH WATER    /    EARLIER ENCOUNTER'),
    ('High Water/The pelican and the flamingos in Miami', 9.0, 3.0, 'Miami', 'HIGH WATER    /    EARLIER BUILD'),
    ('High Water/The pelican and the flamingos in Miami', 19.6, 3.5, 'Miami', 'HIGH WATER    /    EARLIER BUILD')
]

CHAPTERS = [(name if '/' in name else 'asterisk/' + name, offset, length, place, label)
            for name, offset, length, place, label in CHAPTERS]
TOTAL = sum(round(length * FPS) for _, _, length, _, _ in CHAPTERS)


def run(*args):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-n', *map(str, args)],
                   check=True, timeout=180)


def probe(path):
    info = subprocess.check_output(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
         'stream=nb_frames,duration:format=duration', '-of', 'json', path], timeout=12)
    data = json.loads(info)
    video = data['streams'][0]
    return float(video.get('duration') or data['format']['duration']), int(video.get('nb_frames') or 0)


def title(text, x, y, size, style='impact', colour='FFF1CC'):
    if not re.fullmatch('[a-zA-Z0-9 ,./]+', text):
        raise ValueError(f'Unexpected caption {text}')
    return (r"drawtext=fontfile='C\:/Windows/Fonts/" + style +
            f".ttf':text='{text}':x={x}:y={y}:fontsize={size}:fontcolor=0x{colour}:"
            "shadowcolor=black@0.58:shadowx=1:shadowy=2:expansion=none")


def rect(x, y, w, h, colour):
    return f'drawbox=x={x}:y={y}:w={w}:h={h}:c=0x{colour}:t=fill'


def render(index, clip, tmp, start):
    name, at, sec, where, part = clip
    count = round(sec * FPS)
    source = OUT / (name + '.mp4')
    if source.resolve() != source or probe(source)[0] < at + sec:
        raise ValueError(f'Clipped or linked source {source}')
    filters = [f'fps={FPS}:round=near', 'scale=1920:1080:flags=lanczos', 'setsar=1', 'format=yuv420p']
    if index == 0:
        filters.extend([
            rect(0, 0, 1920, 1080, '061B1F@0.32'), rect(659, 372, 602, 4, 'F4B343'),
            title('F  I  L  T  H  Y      C  A  S  U  A  L  S', '(w-tw)/2', 316, 24, 'consolab', 'FFE19B'),
            title(where, '(w-tw)/2', 421, 148), rect(659, 626, 602, 4, 'F4B343'),
            title('FIELD FOOTAGE    /    MULTIPLE BUILDS', '(w-tw)/2', 665, 33, 'consolab', 'FFF3D4'),
            'fade=in:0:7'])
    else:
        x = 84
        y = 82 if index in (1, 2, 3, 4, 6, 7, 15) else 826
        width = max(len(part)*14+61, len(where)*28+65, 460)
        filters.extend([rect(x, y, width, 125, '091B1D@0.87'), rect(x, y, 7, 125, 'F5AC46'),
                        title(part, x+26, y+19, 23, 'consolab', 'FFC867'), title(where.upper(), x+25, y+53, 49)])
        if index + 1 == len(CHAPTERS):
            filters.append(f'fade=out:st={sec-.4}:d=0.4')
    filters.extend([rect(0, 1074, 1920, 6, '0E171C@0.72'),
                    rect(0, 1074, round(1920*(start+count)/TOTAL), 6, 'F6AC47')])
    path = tmp / f'take{index}.mp4'
    run('-threads', 3, '-ss', at, '-i', source, '-an', '-sn', '-dn', '-map', '0:v:0',
        '-filter_threads', 3, '-vf', ','.join(filters), '-frames:v', count, '-c:v', 'h264_nvenc',
        '-preset', 'p5', '-rc', 'vbr', '-cq', 16, '-b:v', '14M', '-maxrate', '24M',
        '-bufsize', '36M', '-g', 60, '-pix_fmt', 'yuv420p', '-video_track_timescale', 30000, path)
    size = probe(path)[1]
    if size != count:
        raise ValueError(f'{source} produced {size}/{count} frames')
    print(index, where, start/FPS, count, flush=True)
    return path


def signature(path):
    s = path.stat()
    return [s.st_size, s.st_mtime_ns]


def make():
    if SCRATCH.resolve() != SCRATCH or TARGET.resolve() != TARGET:
        raise ValueError('Unexpected linked project output')
    SCRATCH.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='current-cut-', dir=SCRATCH) as tmp:
        work = Path(tmp)
        log, final = work / 'shots.txt', work / 'packed.mp4'
        marks, files, frames = [], [], 0
        sources = {name + '.mp4': signature(OUT / (name + '.mp4')) for name, *_ in CHAPTERS}
        for i, clip in enumerate(CHAPTERS):
            path = render(i, clip, work, frames)
            files.append(f"file '{path.name}'\n")
            marks.append([frames/FPS, *clip])
            frames += round(clip[2]*FPS)
        log.write_text(''.join(files), encoding='ascii')
        run('-f', 'concat', '-safe', '1', '-i', log, '-map', '0:v:0', '-c', 'copy', '-movflags', '+faststart', final)
        run('-threads', 3, '-i', final, '-f', 'null', '-')
        seconds, count = probe(final)
        if count != TOTAL or abs(seconds-TOTAL/FPS) > .04 or final.stat().st_size > 260_000_000:
            raise ValueError('Unexpected duration or size')
        if any(signature(OUT / key) != value for key, value in sources.items()):
            raise ValueError('Take changed during the cut')
        final.replace(TARGET)
        report = dict(timeline=marks, sources=sources, film=signature(TARGET))
        (SCRATCH / 'current-edit.json').write_text(json.dumps(report), encoding='utf8')
        print('Final', TOTAL, 'frames', TOTAL/FPS, 'seconds', TARGET.stat().st_size, flush=True)


if __name__ == '__main__':
    make()
