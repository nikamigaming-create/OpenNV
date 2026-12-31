"""Preserve the real times of 3840x2160 game images and label their measured cadence."""
from bisect import bisect_right
import json
import math
from pathlib import Path
import subprocess
import re

import video
from video import FPS, QUIET
import OpenNVGraphics
import door_video


def stats(times, now):
    end = bisect_right(times, now)
    begin = bisect_right(times, now-1)
    values = [min(now, times[i])-max(now-1, times[i-1]) for i in range(max(1, begin), end)]
    if end and end < len(times):
        values.append(now-max(now-1, times[end-1]))
    return end-begin, max(values, default=0.) * 1000


def lookup(pts, start=0):
    # With a binary expression the filter evaluates log2(N) comparisons.
    if len(pts) == 1:
        return str(pts[0])
    k = len(pts)//2
    return f'if(lt(N,{start+k}),{lookup(pts[:k], start)},{lookup(pts[k:], start+k)})'


def stamp(value):
    n = int(round(value*100))
    return f'{n//360000}:{(n//6000)%60:02d}:{(n//100)%60:02d}.{n%100:02d}'


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 3840
PlayResY: 2160
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Text,Segoe UI,52,&H00F4F6F3,&H000000FF,&H00161410,&H50161410,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def panel(row, place, door):
    if not re.fullmatch(r"[\w .'-]{1,32}", place):
        raise ValueError('Unexpected caption')
    meta = row['route']
    result = meta['result']
    base = row['pictures'][0]
    times = [t-base for t in row['pictures']]
    duration = times[-1] + 1/FPS
    events = [HEADER]
    mint, muted, white, amber = 'BFE797', 'C6C3BC', 'F6F9F7', '78BDFF'

    def put(x, y, text, size=52, colour=white, a=0, b=duration, layer=1):
        style = f'{{\\pos({x},{y})\\fs{size}\\1c&H{colour}&}}'
        events.append(f'Dialogue: {layer},{stamp(a)},{stamp(b)},Text,,0,0,0,,{style}{text}\n')

    def rect(x, y, w, h, c, alpha='27'):
        put(x, y, f'{{\\1a&H{alpha}&\\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}', 24, c, layer=0)

    # Leave the game's own interaction prompts and HUD unobscured.
    left, top = 2960, 60
    rect(left, top, 820, 310, '19140F')
    rect(left, top, 8, 310, mint, '00')
    left += 42
    preset = meta['look'].upper() + (' + RAY AO' if meta['rays'] else '')
    put(left, top+20, 'TTW   /   OpenNV DXVK   /   4K   /   '+preset, 37, mint)
    put(left, top+164, place, 47)
    put(left, top+253, 'Private recording   •   Last second of game frames', 33, muted)
    origin = row['start']-base
    for i in range(math.ceil(duration*10)):
        t, end = i/10, min((i+1)/10, duration)
        if stamp(t) == stamp(end):
            continue
        count, worst = stats(times, t)
        fps = str(count) if t >= 1 else '…'
        put(left, top+65, fps+' FPS', 89, white, t, end)
        worst_label = f'{worst:.1f} ms peak' if t >= 1 else 'Measuring'
        put(left+347, top+100, worst_label, 48, amber if worst > 25 and t >= 1 else muted, t, end)
        elapsed = t-origin
        if door:
            state = ('At the door' if elapsed < result['use_s'] else 'Loading' if elapsed < result['ready_s']
                     else 'Area loaded' if elapsed < result['moving_s'] else 'Movement confirmed')
            phase = 'Entering' if meta['direction'] == 'entry' else 'Returning to the Strip'
            caption = phase+'   /   '+state
        else:
            crossings = bisect_right(result['crossing_s'], elapsed)
            caption = f'On foot   /   {crossings} of 4 cell boundaries crossed'
        put(left, top+217, caption, 35, mint, t, end)
    return ''.join(events)


def compose(folder, output, args, mod):
    doors = args.door is not None
    clips = ([folder / f'door{args.door}-{label}-after.mp4' for label in ('entry', 'return')] if doors else
             [folder / f'site{k}-arrival-after.mp4' for k in range(len(args.corner))])
    if sorted(folder.glob('*.mp4')) != clips:
        raise ValueError('Unexpected route footage')
    expected = OpenNVGraphics.digest(mod / OpenNVGraphics.FLAT)
    export = folder / 'reel.mp4'
    statement = []
    command = ['ffmpeg', '-v', 'error', '-xerror', '-y', '-filter_complex_threads', '6']
    total = 0.
    for k, path in enumerate(clips):
        row = json.loads(path.with_suffix('.json').read_text())
        video.validate_clocks([row])
        video.check_clip(path, row)
        meta = row['route']
        if (meta['size'] != [3840, 2160] or meta['renderer'] != expected or not meta['smooth'] or meta['base']
                or not meta['inputs'] or meta['look'] != args.look or meta['rays'] is not bool(args.rays)):
            raise ValueError('Wrong backbuffer, settings or renderer')
        result = meta['result']
        if doors:
            if meta['index'] != args.door or meta['direction'] != ('entry', 'return')[k]:
                raise ValueError('Unexpected door')
            result['visible_ms'] = door_video.visible(path, row)
        elif (meta['site'] != args.corner[k] or result['cells_seen'] != 4 or result['changes'] != 4
              or not result['returned'] or not 345 <= abs(result['yaw']) <= 375):
            raise ValueError('Incomplete four-cell route')
        name = args.name[0 if doors else k]
        frames = row['pictures']
        duration = frames[-1]-frames[0]
        if duration < 1 or duration > 28:
            raise ValueError('Unexpected camera length')
        total += duration
        print('Reel', name, len(frames), 'captured at', round((len(frames)-1)/duration, 2),
              'FPS', 'game loop', round(1000*len(row['intervals'])/sum(row['intervals']), 2),
              'FPS', json.dumps(result, separators=(',', ':')), flush=True)
        pts = [round((n-frames[0])*1000000) for n in frames]
        (folder/f'hud{k}.ass').write_text(panel(row, name, doors), encoding='utf-8')
        command += ['-i', path.name]
        statement.append(f"[{k}:v]settb=1/1000000,setpts='{lookup(pts)}',"
                         f"fps=fps=60:start_time=0:round=up,ass=hud{k}.ass,setsar=1[v{k}]")
    statement.append(''.join(f'[v{k}]' for k in range(len(clips)))+f'concat=n={len(clips)}:v=1:a=0[outv]')
    (folder / 'clock.txt').write_text(';\n'.join(statement), encoding='utf-8')
    command += ['-/filter_complex', 'clock.txt', '-map', '[outv]', '-an', '-c:v', 'h264_nvenc',
                '-preset', 'p5', '-rc', 'vbr', '-cq', '16', '-b:v', '39M', '-maxrate', '54M',
                '-bufsize', '54M', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', export.name]
    subprocess.run(command, cwd=folder, check=True, timeout=200, **QUIET)
    probe = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', export], **QUIET))
    stream, = probe['streams']
    if (stream['codec_type'] != 'video' or stream['width'] != 3840 or stream['height'] != 2160
            or stream['avg_frame_rate'] != '60/1' or abs(int(stream['nb_frames'])-total*60) > 3*len(clips)):
        raise ValueError('Encoded size, clock or duration changed')
    for at in (.1, total/2, max(.2, total-.15)):
        subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-ss', str(at), '-i', export,
                        '-frames:v', '1', '-f', 'null', '-'], check=True, timeout=12, **QUIET)
    export.rename(output)
    print('Verified native 4K reel', output, flush=True)
