"""mix.py <film to write>: cuts the pictures, lays every blow, voice and the band under them, and writes the film."""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile

sys.path.insert(1, str(Path(__file__).resolve().parent.parent / 'sound'))
import music
import sounds as s
from lines import LINES
from story import BEATEN, PIECES, ROOM, STAMPED, STORY, WHOLE, moment
from voices import THROUGH, best, close, read, shouts

HERE = Path(__file__).parent
FILMS = HERE.parent / 'game' / 'films'
out = sys.argv[1]
RATE = s.RATE
effects = np.zeros((int((WHOLE + 3) * RATE), 2))
speech = np.zeros_like(effects)
spoken = []                                                                 # (begins, ends, name), to see whether two talk at once


def put(where, at, sound, strength=1., side=0.):
    i = max(0, int(at * RATE))
    sound = sound[:len(where) - i]
    turn = (side + 1) * np.pi / 4
    where[i:i + len(sound)] += sound[:, None] * strength * 1.41 * np.array([np.cos(turn), np.sin(turn)])


# The voices

def say(name, at, strength=1., side=0.):
    who = LINES[name][0]
    sound = THROUGH.get(who, close)(read(name))
    ends = at + len(read(name)) / RATE
    put(speech, at, sound, strength, side)
    spoken.append((at, ends, name))
    return ends


SILENCE = .95                                                               # measured on a ring announcer of 1953: between .7 and 1.3 s


def announce(at, *names):
    for name in names:
        at = say(name, at) + SILENCE


# What the plugin wrote down while it was filmed

CRIES = {'Agnes': 'agnes', 'Deacon': 'deacon', 'Pleasant': 'pleasant', 'Wick': None}
SHOWN = .04                                                                 # a picture reaches the film a little after the plugin wrote about it
FIGHTERS = dict(agnes=('Agnes', 'Deacon'), deacon=('Deacon', 'Wick'), wick=('Wick', 'Pleasant'), pleasant=('Pleasant', 'Agnes'), fight=('Agnes', 'Deacon'))
WEIGHTS = {'Jab': .05, 'Cross': .25, 'Low kick': .3, 'Khan Trick': .5, 'Haymaker': .8, 'Legion Assault': .8, 'Full Steam': .9, 'Point of Order': .5}
LINE = re.compile(r'^\s*([0-9.]+) (.{9}) who (\d) (.{16}) (\d+) +at (-?\d+) (-?\d+)')
cries, told = {}, {}


def cry(who, what, at, side, strength):
    name = CRIES[who] and f'{CRIES[who]}_{what}'
    if name not in LINES:
        return
    if name not in cries:
        cries[name] = shouts(name)
    told[name] = told.get(name, -1) + 1
    if cries[name]:
        put(speech, at, cries[name][told[name] % len(cries[name])], strength, side)


def blows(piece):
    for row in (HERE / 'run.log').read_text(encoding='utf8', errors='replace').splitlines():
        found = LINE.match(row)
        if not found:
            continue
        film = float(found[1]) - piece.clock + SHOWN
        if not piece.begins <= film < piece.begins + piece.lasts - .05:
            continue
        what, who, move, places = found[2].strip(), int(found[3]), found[4].strip(), (int(found[6]), int(found[7]))
        at = moment(piece.name, film)
        middle = sum(places) / 2
        own, other = (np.clip((places[k] - middle) / 160, -.7, .7) for k in (who, 1 - who))
        hitter, hurt = FIGHTERS[piece.name][who], FIGHTERS[piece.name][1 - who]
        hard = WEIGHTS.get(move, .3)
        if what == 'swing' and move in WEIGHTS and move != 'Full Steam':
            put(effects, at + .1, s.whoosh(.3, 2300 - 900 * hard), .5, own)
            if hard > .4:
                cry(hitter, 'hits', at + .08, own, .7)
        elif what == 'hit':
            if move == 'Small Print':
                put(effects, at, s.punch(.7), .8, other)
            elif move == 'Cold Cut':
                put(effects, at, s.punch(.3), .6, other)
            else:
                put(effects, at, s.punch(hard), .75 + .4 * hard, other)
            cry(hurt, 'hurts', at + .06, other, .9)
        elif what == 'guarded':
            put(effects, at, s.punch(.15), .6, other)
        elif what == 'big':
            put(effects, at, s.boom(), .8)
            put(effects, at + .82, s.clatter(), .75)
        elif what == 'fall':
            put(effects, at + .42, s.fall(), 1, other)
        elif what == 'vanishes':
            put(effects, at, s.vanishes(), 1, own)
        elif what == 'returns':
            put(effects, at - .12, s.returns(), .9, own)
        elif what == 'sends':
            put(effects, at, s.shot() if move == 'Small Print' else s.cold(), 1, own)
        elif what == 'freezes':
            put(effects, at, s.freezes(), 1, own)
        elif what == 'thaws':
            put(effects, at, s.thaws(), .9, own)
        elif what == 'rides':
            put(effects, at - .2, s.steam(), 1.1, own)


def endings():
    def fx(name, seconds, sound, strength=1., side=0.):
        put(effects, moment(name, seconds), sound, strength, side)

    fx('fight', BEATEN, s.boom(), .9)
    fx('fight', STAMPED - .55, s.whoosh(.6, 900), 1.2, .2)
    fx('fight', STAMPED, s.stamp(), 1.5)
    fx('fight', STAMPED + .7, s.clatter(1.7), .8)
    fx('fight', 32.83, s.squelch(), .9)

    begins = 4.17
    fx('hotwater', begins + 1.0, s.steel(.4), .8, .2)
    fx('hotwater', begins + 1.1, s.steam(1.3), .9, .2)
    fx('hotwater', begins + 1.75, s.whoosh(.5, 1200), 1, .2)
    fx('hotwater', begins + 2.2, s.splash(), 1, .2)
    fx('hotwater', begins + 2.75, s.steel(1), 1.1, .2)
    fx('hotwater', begins + 3.1, s.bubbles(2.6), .9, .2)
    fx('hotwater', begins + 5.6, s.cough(), 1.1)
    for k in range(2):
        fx('hotwater', begins + 6.2 + k * .16, s.fall(), .6, .1)
    fx('hotwater', begins + 6.5, s.ding(), .8)

    begins = 4.35
    fx('claim', begins + .5, s.creak(), 1, .2)
    fx('claim', begins + 1.5, s.steel(.2), .7, .2)
    for k in range(3):
        at = begins + 2.3 + k * .62
        fx('claim', at - .16, s.whoosh(), .7, -.1)
        fx('claim', at, s.punch(.55 + .2 * k), 1, .2)
        cry('Deacon', 'hurts', moment('claim', at + .05), .2, .8)
    for k in range(3):
        fx('claim', begins + 4.53 + k * .5, s.steel(.5 + .25 * k), .8 + .15 * k, .2)
    fx('claim', begins + 6.05, s.ding(), .8)

    begins = 4.17
    fx('childhood', begins + 1.2, s.creak(.4), 1)
    fx('childhood', begins + 1.75, s.pour(1.1), 1, .2)
    fx('childhood', begins + 2.62, s.steam(1.3), .9, .1)
    fx('childhood', begins + 2.7, s.vanishes(), .8)
    fx('childhood', begins + 2.9, s.drips(), 1, .2)
    fx('childhood', begins + 4.95, s.cry(), .9, .1)


def talk():
    announce(.35, 'ladies', 'grievance')
    for name in ('agnes', 'deacon', 'wick', 'pleasant'):
        announce(PIECES[name].at + .1, f'{name}_is0', f'{name}_name')
    for name, film in (('resolve', .80), ('deacon_down0', 2.75), ('agnes_down0', 6.75), ('big0', 10.15), ('ice', 14.35), ('behind', 16.45),
                       ('big1', 19.0), ('big2', 23.75), ('conclude', BEATEN + .15), ('kindly', 28.1), ('agnes_motion', 29.8),
                       ('agnes_carried', 33.5), ('denied', 34.45), ('friday', 35.4)):
        say(name, moment('fight', film), side=-.2 if name in ('agnes_motion', 'agnes_carried') else 0)
    say('wick_hot', moment('hotwater', 4.25), side=-.2)
    say('wick_second', moment('hotwater', 7.9), side=-.2)
    say('restored', moment('hotwater', 9.7))
    say('pleasant_drawer', moment('claim', 4.85), side=-.2)
    say('pleasant_closed', moment('claim', 10.35), side=-.2)
    say('childhood', moment('childhood', 6.95))
    say('wick_member', moment('childhood', 9.0) - .1)
    announce(PIECES['goodbye'].at + .3, 'goodbye', 'nobody', 'leaves')


def follows(sound, fast=.012, slow=.28):
    """How loud something is, quick to rise and slow to fall, a hundred times a second."""
    step = RATE // 100
    level = np.sqrt((sound[:len(sound) // step * step] ** 2).mean(1).reshape(-1, step).mean(1))
    whole, now = np.empty(len(level)), 0.
    for k, value in enumerate(level):
        now += (value - now) * (1 - np.exp(-.01 / (fast if value > now else slow)))
        whole[k] = now
    return np.interp(np.arange(len(sound)) / step, np.arange(len(level)), whole)[:, None]


def cut(sound_file):
    """One cut after the other, all of them on the beat."""
    inputs, steps = [], []
    for k, piece in enumerate(STORY):
        look = 'fps=60,format=yuv420p,setpts=PTS-STARTPTS'
        if piece.film == ROOM:                                              # one picture, and the camera goes closer
            inputs += ['-ss', str(piece.begins), '-t', '0.0167', '-i', str(FILMS / 'fight.mp4')]
            pictures = round(piece.lasts * 60)
            grows = f'1.34+0.30*on/{pictures}' if k == 0 else f'1.64-0.30*on/{pictures}'
            look = f"trim=end_frame=1,scale=3840:2160:flags=lanczos,zoompan=z='{grows}':x='iw/2-iw/zoom/2':y='(ih-ih/zoom)*0.30':d={pictures}:s=1280x720:fps=60,format=yuv420p,setpts=PTS-STARTPTS"
        else:
            inputs += ['-ss', f'{piece.begins:.4f}', '-t', f'{piece.lasts:.4f}', '-i', str(FILMS / f'{piece.film}.mp4')]
        steps.append(f'[{k}:v]{look}[v{k}]')
    joined = ''.join(f'[v{k}]' for k in range(len(STORY)))
    steps.append(f'{joined}concat=n={len(STORY)}:v=1,fade=in:d=0.5,fade=out:st={WHOLE - .35:.3f}:d=0.35[out]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-i', str(sound_file), '-filter_complex', ';'.join(steps), '-map', '[out]',
                    '-map', f'{len(STORY)}:a', '-c:v', 'h264_nvenc', '-preset', 'p6', '-cq', '32', '-c:a', 'aac', '-b:a', '256k',
                    '-t', f'{WHOLE:.3f}', '-movflags', '+faststart', out], check=True)


for piece in STORY:
    if piece.clock and piece.name in FIGHTERS:
        blows(piece)
endings()
talk()
spoken.sort()
for (_, ends, one), (begins, _, other) in zip(spoken, spoken[1:]):
    if ends > begins:
        print(f'{one} still speaks {ends - begins:.2f} s into {other}')
for begins, ends, name in spoken:
    print(f'{name:14} {begins:5.1f} to {ends:5.1f}  {best(name).name}')
tune = music.play()
tune = tune / (1 + 5 * follows(speech) + 1.4 * follows(effects))
effects = effects / (1 + 2.5 * follows(speech))
whole = .95 * tune + .62 * effects + .85 * speech
whole = np.tanh(whole[:int(WHOLE * RATE)] * 1.15) * .93
whole[-RATE // 4:] *= np.linspace(1, 0, RATE // 4)[:, None]
track = HERE / 'sound.wav'
soundfile.write(track, whole.astype('f'), RATE)
for name, part in (('music', .95 * tune), ('effects', .62 * effects), ('speech', .85 * speech), ('whole', whole)):
    print(name, 'power', round(20 * np.log10(np.sqrt((part ** 2).mean())), 1), 'peak', round(float(np.abs(part).max()), 2))
cut(track)
