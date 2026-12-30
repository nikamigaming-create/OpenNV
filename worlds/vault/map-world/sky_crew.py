"""What the crew of the airship says while somebody climbs its chain on the way to the Midwest.

    python sky_crew.py lines <folder>      the list for the voice studio (worlds/tactics/voices.py <studio> <folder>)
    python sky_crew.py mix <folder>        the recordings as one sound, heard from below through an open hatch: sounds/hook_crew.wav
"""
import json
import sys
from pathlib import Path

import numpy as np

SERGEANT = ('A tired man of fifty-five, a loader sergeant from the Midwest, deep and dry, speaks slowly and flatly over engine noise, raises his voice only as far '
            'as he has to. He has seen everything and signed for it.')
CLERK = ('A young woman of twenty-two, quick and precise, a little too eager, a supply clerk who loves the rules, calls out clearly over engine noise, never joking.')
# who, what, and how many seconds of engine before it
LINES = ((SERGEANT, 'There is a truck on my anchor.', 0), (CLERK, "There's a driver on your chain, Sergeant.", .5), (SERGEANT, 'Cut it.', .9),
         (CLERK, "Can't. Section nine. What we lift, we sign for.", .4), (SERGEANT, 'Then lift him. And put the roof on his bill.', 1.3))
RATE = 24000
OUT = Path(__file__).resolve().parent / 'sounds/hook_crew.wav'


def lines(folder):
    folder.mkdir(parents=True, exist_ok=True)
    rows = [{'voice': who, 'words': words, 'take': f'hook-{k}.wav'} for k, (who, words, _) in enumerate(LINES)]
    (folder / 'lines.json').write_text(json.dumps(rows, indent=1), encoding='utf-8')


def below(sound):
    """Through a hatch and forty metres of air: no chest, no hiss, and the steel floor answers."""
    spectrum = np.fft.rfft(sound, 2 * len(sound))
    pitch = np.fft.rfftfreq(2 * len(sound), 1 / RATE)
    spectrum *= 1 / (1 + (330 / np.maximum(pitch, 1)) ** 4) / (1 + (pitch / 3400) ** 4)
    clear = np.fft.irfft(spectrum)[:len(sound) + RATE // 2]
    for wait, loud in ((.031, .34), (.053, .22), (.097, .13), (.171, .07)):
        k = int(wait * RATE)
        clear[k:] += loud * clear[:-k]
    return clear


def mix(folder):
    import soundfile
    whole = np.zeros(0)
    for k, (_, _, wait) in enumerate(LINES):
        sound, rate = soundfile.read(folder / 'voices' / f'hook-{k}.wav', dtype='float32')
        if rate != RATE:
            sound = np.interp(np.arange(0, len(sound), rate / RATE), np.arange(len(sound)), sound)
        whole = np.concatenate((whole, np.zeros(int(wait * RATE)), sound))
    whole = below(whole)
    whole = np.tanh(1.2 * whole / np.abs(whole).max()) * .8
    OUT.parent.mkdir(exist_ok=True)
    soundfile.write(OUT, whole, RATE, subtype='PCM_16')
    print(OUT.name, round(len(whole) / RATE, 1), 'seconds')


if __name__ == '__main__':
    {'lines': lines, 'mix': mix}[sys.argv[1]](Path(sys.argv[2]))
