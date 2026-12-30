"""Checks that the recordings are speech and say what they should: how long, how loud, how much quiet, and what Windows hears in them.

python hear.py <mod folder>
"""
import re
import subprocess
import sys
import wave
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from talk import file, spoken

HERE = Path(__file__).parent
PACE = 1.3, 4.5                 # words in a second: slower is a stutter or a hole, faster is a line cut short
LOUD = -24., -14.               # decibels, over the whole line
HEARD = .55                     # how much of a line a machine has to understand. It is worse at old voices than people are


def words(text): return re.findall(r"[a-z']+", text.lower().replace('-', ' '))


def main(mod):
    voices = mod / 'sound/voice/highwater.esp'
    said = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(HERE / 'hear.ps1'), str(voices)], capture_output=True, text=True).stdout
    heard = dict(line.split('\t', 1) for line in said.splitlines() if '\t' in line)
    bad = 0
    for number, speaker, topic, line in spoken():
        path = mod / f'{file(number, speaker, topic)}.wav'
        if not path.exists():
            print('MISSING', path.name)
            bad += 1
            continue
        with wave.open(str(path)) as f: rate, wave_ = f.getframerate(), np.frombuffer(f.readframes(f.getnframes()), '<i2') / 32768
        long, loud = len(wave_) / rate, 20 * np.log10(np.sqrt((wave_ ** 2).mean()) + 1e-9)
        frames = np.sqrt((wave_[:len(wave_) // 441 * 441].reshape(-1, 441) ** 2).mean(1)) > .01
        quiet = max(map(len, ''.join('.' if on else ' ' for on in frames).split('.'))) / 100
        pace, like = len(words(line.answer)) / long, SequenceMatcher(None, words(line.answer), words(heard.get(path.name, ''))).ratio()
        fine = PACE[0] < pace < PACE[1] and LOUD[0] < loud < LOUD[1] and quiet < 1.6 and like > HEARD
        bad += not fine
        print(f"{'fine ' if fine else 'CHECK'} {speaker.name:7}{long:5.1f} s {pace:4.1f} words/s {loud:6.1f} dB, longest quiet {quiet:.2f} s, understood {like:.0%}: {heard.get(path.name, '')}")
    return bad


if __name__ == '__main__': sys.exit(bool(main(Path(sys.argv[1]))))
