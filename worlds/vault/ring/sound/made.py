"""made.py: everything one hears in the ring, as files for the game and as a list for the plugin: python made.py (needs scipy and soundfile).

It writes ../mod/sound/fx/FCRing and ../sounds_made.hpp. A blow or a cry is a folder, from which the game takes any file; a line that is
spoken is one file, and the list says how long it lasts, so that the next speaker can wait. ring.py makes a record of each one."""
import re
import shutil
from pathlib import Path

import numpy as np
import soundfile
from scipy.signal import resample_poly

import sounds as s
from lines import IN_THE_GAME, OWN
from voices import RATE, THROUGH, close, read, shouts

ROOT = Path(__file__).resolve().parent.parent
FOLDER, LIST = ROOT / 'mod/sound/fx/FCRing', ROOT / 'sounds_made.hpp'
VOICE = 24000                                                           # nothing in a voice of ours is higher than this can hold
LOUD, SPOKEN = .46, 1.05                                                # the game adds everything up, and has no room above its loudest

EFFECTS = {
    'swing': lambda: [s.whoosh(.26, high) * .7 for high in (2100, 2300, 2500)],
    'swing_heavy': lambda: [s.whoosh(.34, high) for high in (1300, 1500)],
    'jab': lambda: [s.punch(weight) * .8 for weight in (.05, .10, .16, .22)],
    'punch': lambda: [s.punch(weight) for weight in (.42, .5, .58)],
    'heavy': lambda: [s.together(2.6, (0, 1.05, s.punch(weight)), (0, .75, s.boom()), (.8, .7, s.clatter())) for weight in (.8, .9, 1)],      # the last part: the word breaks
    'guarded': lambda: [s.punch(weight) * .6 for weight in (.08, .14, .2)],
    'fall': lambda: [s.fall() for _ in range(3)],
    'vanish': lambda: [s.vanishes()],
    'return': lambda: [s.returns()],
    'cold': lambda: [s.cold()],
    'freeze': lambda: [s.freezes()],
    'thaw': lambda: [s.thaws()],
    'steam': lambda: [s.steam()],
    'shot': lambda: [s.shot()],
    'bell': lambda: [s.bell()],
    'chime': lambda: [s.chime()],
    'ding': lambda: [s.ding()],
    'whoosh': lambda: [s.whoosh(.6, 900) * 1.4],
    'stamp': lambda: [s.together(3, (0, 1.2, s.stamp()), (.8, .6, s.clatter(1.7)))],
    'squelch': lambda: [s.squelch()],
    'chop': lambda: [s.chop() for _ in range(4)],
    'steel': lambda: [s.steel(.3)],
    'slam': lambda: [s.steel(weight) for weight in (.7, .85, 1)],
    'creak': lambda: [s.creak()],
    'splash': lambda: [s.splash()],
    'bubbles': lambda: [s.bubbles(2.5)],
    'cough': lambda: [s.cough()],
    'pour': lambda: [s.pour(1.9)],
    'drips': lambda: [s.drips()],
    'cry': lambda: [s.cry()],
}


def write(path, sound, rate, level):
    path.parent.mkdir(parents=True, exist_ok=True)
    sound = sound if rate == RATE else resample_poly(sound, rate, RATE)
    sound = np.tanh(sound * level)
    sound[-rate // 50:] *= np.linspace(1, 0, rate // 50)
    soundfile.write(path, sound, rate, subtype='PCM_16')


def written():
    """Says name, file and seconds of everything."""
    shutil.rmtree(FOLDER, ignore_errors=True)
    known = []
    for name, make in EFFECTS.items():
        for k, sound in enumerate(make()):
            write(FOLDER / name / f'{k}.wav', sound, RATE, LOUD)
        known.append((name, 0))
    for name, (who, _) in IN_THE_GAME.items():
        if name.endswith(('_hits', '_hurts')):
            for k, sound in enumerate(shouts(name)):
                write(FOLDER / name / f'{k}.wav', sound, VOICE, SPOKEN)
            if not (FOLDER / name).exists():
                raise SystemExit(f'nobody cries in {name}')
            known.append((name, 0))
            continue
        write(FOLDER / f'{name}.wav', THROUGH.get(who, close)(read(name)), VOICE, SPOKEN)
        known.append((name, len(read(name)) / RATE))
    return known


def check():
    """What stands on the loudspeaker has to be what is said."""
    shown = ''.join((ROOT / file).read_text(encoding='utf8') for file in ('board.hpp', 'endings.hpp', 'fighters.hpp', 'introduction.hpp'))
    for name, (who, text) in IN_THE_GAME.items():
        if who == 'caller' or re.search('_(hits|hurts|rattles|throws.)$', name):
            continue
        for part in re.split('Agnes Marrow|Deacon Ham|Mister Pleasant|Wick' if who == 'committee' else '$^', text):
            if '_sorry' in name:
                part = OWN[who][name.split('_')[1]]
            if len(part) > 2 and part not in shown:
                raise SystemExit(f'nobody can read what is said: {name}: {part}')


def main():
    check()
    known = written()
    rows = '\n'.join(f'    {{"{name}", {lasts:.2f}f}},' for name, lasts in known)
    LIST.write_text(f"""// Written by sound/made.py: everything one hears in the ring, in the order of its records. Whatever is spoken says how many seconds it lasts.
#pragma once

namespace ring {{
struct Sound {{ const char* name; float lasts; }};
inline constexpr Sound Sounds[] = {{
{rows}
}};
}}
""", encoding='utf8')
    files = list(FOLDER.rglob('*.wav'))
    print(len(known), 'sounds,', len(files), 'files,', round(sum(file.stat().st_size for file in files) / 1e6, 1), 'MB')


main()
