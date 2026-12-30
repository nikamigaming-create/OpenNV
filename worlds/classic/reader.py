"""Records a list of lines in the voice studio, ten at once: twice as fast as one by one, and understood as well.

    <python of the voice studio> worlds/classic/reader.py <studio> <folder> [minutes]

The folder holds ``lines.json`` and gets the recordings in ``voices``, exactly as with the Tactics missions
(``worlds/tactics/voices.py``), whose way of cutting a line and whose limits this takes over. What is there already stays.
With a number of minutes it stops in time, and the next run goes on.
"""
import hashlib
import json
import sys
import time
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
ROOM = 10 * 2 ** 30                                     # bytes of the graphics card that ten lines need
AT_ONCE = 10
AHEAD = 6                                               # so many tens are sorted by length, so that lines of one ten end together
BATCH = 45                                              # seconds that ten lines take
SHOWS = 3                                               # lines from which a voice is made


def tactics():
    spec = spec_from_file_location('tactics_voices', HERE/'worlds/tactics/voices.py')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tens(lines):
    """Lines in groups of similar length, without straying far from the order they came in."""
    for at in range(0, len(lines), AT_ONCE * AHEAD):
        near = sorted(lines[at:at + AT_ONCE * AHEAD], key=lambda line: len(line['words']))
        yield from (near[n:n + AT_ONCE] for n in range(0, len(near), AT_ONCE))


class Studio:
    def __init__(self, studio, store):
        import torch
        self.torch, self.studio, self.store = torch, studio, store
        self.booth, self.actor, self.known = tactics().shared(), None, {}

    def model(self, name):
        from qwen_tts import Qwen3TTSModel
        self.actor = None
        self.torch.cuda.empty_cache()
        if self.torch.cuda.mem_get_info()[0] < ROOM:
            raise SystemExit('Too little room on the graphics card')
        self.actor = Qwen3TTSModel.from_pretrained(str(self.studio/name), device_map='cuda:0', dtype=self.torch.bfloat16, attn_implementation='sdpa', local_files_only=True)

    def kept(self, voice):
        return self.store/f"cast-{hashlib.sha1(voice.encode()).hexdigest()[:12]}.wav"

    def cast(self, voice, words):
        """Find a voice from its description and keep it."""
        import numpy as np
        import soundfile as sf
        self.torch.manual_seed(int(hashlib.sha1(voice.encode()).hexdigest()[:6], 16))
        with self.torch.inference_mode():
            sound, rate = self.actor.generate_voice_design(text=words, instruct=voice, language='English', temperature=.85, top_p=.97, top_k=40, max_new_tokens=420)
        sf.write(self.kept(voice), np.asarray(sound[0], 'float32').squeeze(), rate)
        print('cast', voice[:60], flush=True)

    def voice(self, voice, words):
        import soundfile as sf
        if voice not in self.known:
            sound, rate = sf.read(self.kept(voice), dtype='float32')
            self.known[voice] = self.actor.create_voice_clone_prompt(ref_audio=(sound, rate), ref_text=words, x_vector_only_mode=False)[0]
        return self.known[voice]

    def read(self, lines, texts):
        import soundfile as sf
        self.torch.manual_seed(int(hashlib.sha1(lines[0]['take'].encode()).hexdigest()[:6], 16))
        with self.torch.inference_mode():
            sounds, rate = self.actor.generate_voice_clone(text=[line['words'] for line in lines], language=['English'] * len(lines), voice_clone_prompt=[self.voice(line['voice'], texts[line['voice']]) for line in lines],
                                                          temperature=.88, top_p=.97, top_k=40, max_new_tokens=320)
        for line, sound in zip(lines, sounds):
            sf.write(self.store/line['take'], self.booth.level(sound, rate), self.booth.RATE, subtype='PCM_16')


def main():
    studio, folder = map(Path, sys.argv[1:3])
    end = time.time() + 60 * float(sys.argv[3]) if sys.argv[3:] else float('inf')
    store = folder/'voices'
    store.mkdir(exist_ok=True)
    lines = json.loads((folder/'lines.json').read_text(encoding='utf8'))
    todo = [line for line in lines if not (store/line['take']).exists()]
    print(len(todo), 'of', len(lines), 'lines to record', flush=True)
    said = {}
    for line in lines:
        said.setdefault(line['voice'], []).append(line['words'])
    texts = {voice: ' '.join(words[:SHOWS]) for voice, words in said.items()}
    booth = Studio(studio, store)
    new = [voice for voice in dict.fromkeys(line['voice'] for line in todo) if not booth.kept(voice).exists()]
    if new:
        booth.model('Design')
        for voice in new:
            if time.time() > end - BATCH:
                return
            booth.cast(voice, texts[voice])
    if todo:
        booth.model('Base')
    done = 0
    for part in tens(todo):
        if time.time() > end - BATCH:
            break
        booth.read(part, texts)
        done += len(part)
        print(done, 'recorded:', part[0]['words'][:60], flush=True)


if __name__ == '__main__':
    main()
