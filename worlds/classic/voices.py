"""Give the people of the old towns their voices: python -m worlds.classic.voices fallout-1 [--people killian ...]

Whoever was recorded for the old game speaks with that recording, read from the player's own copy. Everybody else, who
only ever had text, speaks with what the voice studio has recorded for them (``studio``). Both are made on this computer
and stay on it. A line that nobody has recorded yet is silent for as long as it takes to read.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import namedtuple
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..crosscountry.lips import MOUTH, cues_for, lip
from ..home import TOOLS
from . import casting, owned
from .archive import write
from .build import output
from .source import EXPORT
from .target import sources

RATE = 24000
READ = .36                                              # seconds somebody needs for one word
LONGEST = 40                                            # words that the studio reads in one breath
PAUSE = .16                                             # seconds between two breaths of one line
OLD_RATE = 22050                                        # the old files call themselves stereo, yet hold one voice at this rate
ASIDE = re.compile(r'\[[^\]]*\]|::[^:]*::|\*[^*]*\*')   # what the text says about the speaker
NOISE = re.compile(r'\((?!I\W|I\b)[^)]*\)')            # the same in round brackets, where somebody's hidden meaning can stand as well
FFMPEG = ('ffmpeg', '-nostdin', '-v', 'error')
# Names and short forms that a stranger reads wrong, as they sound.
READ_AS = {'Aradesh': 'Arra-desh', 'Skum Pitt': 'Scum Pit', 'Radscorpion': 'Rad-scorpion', 'radscorpion': 'rad-scorpion', 'Radscorpions': 'Rad-scorpions', 'radscorpions': 'rad-scorpions', 'NCR': 'N C R',
           'RadAway': 'Rad-Away', 'Rad-X': 'Rad X', 'GECK': 'Geck', 'G.E.C.K.': 'Geck', 'Stimpak': 'Stim-pack', 'stimpak': 'stim-pack', 'Stimpaks': 'Stim-packs', 'stimpaks': 'stim-packs', 'FEV': 'F E V', 'BOS': 'B O S'}
SPELLED = re.compile(r'(?<!\w)(' + '|'.join(map(re.escape, sorted(READ_AS, key=len, reverse=True))) + r')(?!\w)')
Line = namedtuple('Line', 'file script text recording kinds')
phonemes = None


# ---- words
def spoken(text):
    """What is said aloud: no stage directions, no spaced dots."""
    text = ASIDE.sub(' ', text).replace('$', '')
    text = NOISE.sub(' ', text)
    text = re.sub(r'(\s*\.){2,}', '...', text)
    return re.sub(r'\s+', ' ', text).strip(' "')


def read_out(words):
    """The same words as the studio has to see them to say the names right."""
    return SPELLED.sub(lambda found: READ_AS[found[0]], words)


def breaths(text):
    """The parts of a line that the studio reads in one breath each: whole sentences as long as they fit."""
    parts = []
    for sentence in re.split(r'(?<=[.!?…])\s+', spoken(text)):
        words = sentence.split()
        for piece in [' '.join(words[n:n+LONGEST]) for n in range(0, len(words), LONGEST)]:
            if parts and len(parts[-1].split()) + len(piece.split()) <= LONGEST: parts[-1] += ' ' + piece
            else: parts.append(piece)
    return [read_out(part) for part in parts if re.search('[a-zA-Z0-9]', part)]


def take(voice, words):
    """What the studio calls its recording of these words in this voice."""
    return hashlib.sha1(f'{voice} {words}'.encode()).hexdigest()[:20] + '.flac'


# ---- sounds
def start():
    """Learn to read, for the movements of the mouth. Without the reader mouths follow only how loud a line is."""
    global phonemes
    sys.path.insert(0, str(TOOLS/'py'))
    try:
        import espeakng_loader
        import phonemizer
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
    except ImportError:
        return
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    phonemes = lambda words: phonemizer.phonemize(words, 'en-us', preserve_punctuation=True, with_stress=True).strip()


def heard(order, **given):
    """The samples that ffmpeg makes of something."""
    got = subprocess.run([*FFMPEG, *order, '-ac', '1', '-ar', str(RATE), '-f', 'f32le', 'pipe:1'], capture_output=True, **given)
    y = np.frombuffer(got.stdout, '<f4').astype(float)
    if len(y) < RATE // 5: raise RuntimeError((order, got.stderr[-200:]))
    return y


def old_recording(campaign, name):
    """A recording of the old game."""
    raw = subprocess.run([*FFMPEG, '-f', 'acm', '-i', 'pipe:0', '-f', 's16le', 'pipe:1'], input=owned.read(campaign, name), capture_output=True).stdout
    return heard(('-f', 's16le', '-ar', str(OLD_RATE), '-ac', '1', '-i', 'pipe:0'), input=raw)


def mouth(y, words):
    """The movements of a mouth that says these words in these samples."""
    if not phonemes: return b''
    shape = lambda sound: next((n for n, sounds in MOUTH.items() if sound in sounds), 0)
    cues = [(start + .05, end + .05, shape(sound), 1. if shape(sound) == 2 else .84) for sound, start, end in cues_for(phonemes(words), y) if sound.strip() and shape(sound)]
    return lip(y * 1.5, cues) if cues else b''


def finish(y, words, path):
    """Write a line and its mouth for the game. Answers how long it is."""
    y = np.concatenate([np.zeros(1200), y, np.zeros(3600)])
    subprocess.run([*FFMPEG, '-y', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', 'pipe:0', '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '4', path + '.ogg'], input=y.astype('<f4').tobytes(), check=True)
    Path(path + '.lip').write_bytes(mouth(y, words) if words else b'')
    return round(len(y) / RATE, 2)


def one(job):
    """Make one line: from the old game, from the studio's takes, or as a silence."""
    path, campaign, _, takes, text, recording = job
    words = spoken(text)
    if recording: y = old_recording(campaign, recording)
    elif takes:
        gap = np.zeros(int(PAUSE * RATE))
        y = np.concatenate([part for take in ([takes] if isinstance(takes, str) else takes) for part in (heard(('-i', take)), gap)][:-1])
    else: return finish(np.zeros(int(RATE * READ * (1 + len(words.split())))), '', path)
    voiced = y[np.abs(y) > .01]
    loud = np.sqrt(np.mean(voiced ** 2)) if len(voiced) else .1
    return finish(np.tanh(.17 * y / max(.015, loud)) * .62, words, path)


# ---- everything somebody says
def said(campaign):
    """The plugin's name and its lines, each with the recording of the old game if there is one and the kinds of people who say it."""
    want = json.loads((output(campaign).parent/'voices.json').read_text(encoding='utf8'))
    real = {(file, number): name for file, number, name in want['spoken']}
    lines = [Line(stem, script, text, key and real.get(tuple(key)), sorted({tuple(k) for k in want['voices'].get(script) or [(0x2d, 0, 'any')]})) for stem, script, text, key in want['lines']]
    return want['esp'], lines


def for_studio(campaign):
    """Every breath that no actor of the old game recorded, once for each voice that says it: script, take, voice, words."""
    rows = {}
    for line in said(campaign)[1]:
        if line.recording: continue
        for _, female, kind in line.kinds:
            voice = casting.speaker(campaign, line.script, female, kind)
            for words in breaths(line.text): rows.setdefault(take(voice, words), dict(take=take(voice, words), voice=voice, words=words, script=line.script))
    return list(rows.values())


def studio(campaign):
    """Where the studio keeps what it has recorded for a game."""
    return EXPORT/campaign/'speech'


def folders():
    """The folder the game looks in for each kind of voice, a ghoul's or a child's as well."""
    return {i: dict(row)[b'EDID'].strip(b'\0').decode('cp1252') for i, row in next(sources()).named(b'VTYP')}


def sources_of(campaign, line, female, kind):
    """What a line is made of: the takes for it, or nothing while one of them is missing."""
    if line.recording: return ()
    voice = casting.speaker(campaign, line.script, female, kind)
    takes = [studio(campaign)/'voices'/take(voice, words) for words in breaths(line.text)]
    return tuple(map(str, takes)) if takes and all(t.is_file() for t in takes) else ()


def make(campaign, people=(), workers=5):
    """Make every line that is not there yet and pack them all."""
    esp, lines = said(campaign)
    store, folder = EXPORT/campaign/'voices', folders()
    store.mkdir(exist_ok=True, parents=True)
    jobs, links = {}, []
    for line in lines:
        for form, female, kind in line.kinds:
            takes = sources_of(campaign, line, female, kind)
            # All that nobody speaks yet and that takes as long to read is one silence.
            sound = (line.recording,) if line.recording else tuple(Path(t).name for t in takes) or ('silence', len(spoken(line.text).split()))
            tag = hashlib.sha1(repr(('mouths', sound)).encode()).hexdigest()[:20]
            links.append((store/tag, folder[form], line.file, bool(line.recording or takes)))
            if not (store/(tag + '.lip')).is_file() and (not people or line.script in people): jobs[tag] = str(store/tag), campaign, '', takes, line.text, line.recording
    voiced = sum(link[3] for link in links)
    print(f'{len({link[0] for link in links})} different sounds, {len(jobs)} to make; {voiced} of {len(links)} lines have a voice', flush=True)
    with ProcessPoolExecutor(workers, initializer=start) as pool: print(round(sum(pool.map(one, jobs.values(), chunksize=2))), 's of speech made', flush=True)
    pack(campaign, esp, links)


def pack(campaign, esp, links):
    """One archive instead of thousands of small files: the game starts faster, and the same words are kept once."""
    files = {f'sound\\voice\\{esp}\\{folder}\\{stem}{end}': Path(str(source) + end) for source, folder, stem, _ in links for end in ('.ogg', '.lip') if Path(str(source) + end).is_file()}
    archive = output(campaign)/f'{Path(esp).stem} - Voices.bsa'
    names, _ = write(archive, files)
    print(names // 2, 'spoken responses in', archive.name, f'{archive.stat().st_size / 1e6:.0f} MB', flush=True)


if __name__ == '__main__':
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('campaign')
    ask.add_argument('--people', nargs='*', default=())
    ask.add_argument('--workers', type=int, default=5)
    ask = ask.parse_args()
    make(ask.campaign, ask.people, ask.workers)
