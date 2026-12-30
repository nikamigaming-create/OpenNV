"""Records what talk.py says: designs each speaker's voice once, reads every line with that one voice, and puts the lines where the game looks.

<python of the voice studio> voices.py <studio> <folder of the mod> [take]        offline, on this PC; a line that is there already stays.
A line that hear.py does not like is deleted and recorded again with another take, 1 or more. The voice stays the same.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'things')]
RATE = 44100


def level(line, rate):
    """Cut to its speech, as loud as every other line, with a breath of quiet at both ends, at the game's own rate."""
    import librosa
    import numpy as np
    line, _ = librosa.effects.trim(np.asarray(line, 'float32').squeeze(), top_db=38)
    line = librosa.resample(line, orig_sr=rate, target_sr=RATE)
    line *= .11 / max(1e-6, float(np.sqrt((line ** 2).mean())))
    line = np.tanh(line * 1.05) / 1.05                         # a loud word bends instead of breaking
    return np.pad(line * min(1., .89 / float(np.abs(line).max())), (int(.12 * RATE), int(.28 * RATE)))


def main():
    studio, mod, take = *map(Path, sys.argv[1:3]), int(*sys.argv[3:4] or (0,))
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    from talk import SPEAKERS, file, spoken
    if torch.cuda.mem_get_info()[0] < 5.5 * 2 ** 30: raise SystemExit('Too little room on the graphics card')
    model = lambda name: Qwen3TTSModel.from_pretrained(str(studio / name), device_map='cuda:0', dtype=torch.bfloat16, attn_implementation='sdpa', local_files_only=True)
    todo = [row for row in spoken() if not (mod / f'{file(row[0], row[1], row[2])}.wav').exists()]
    first = {}
    actor = model('Design')
    for speaker in {row[1].name: row[1] for row in todo}.values():      # by the first three lines, so that the voice stays the same when somebody gets more to say
        text = ' '.join(line.answer for line in speaker.lines[:3])
        torch.manual_seed(1990 + speaker.form)
        with torch.inference_mode(): lines, rate = actor.generate_voice_design(text=text, instruct=speaker.voice, language='English', temperature=.85, top_p=.97, top_k=40, max_new_tokens=340)
        first[speaker.name] = text, np.asarray(lines[0], 'float32').squeeze(), rate
        print(speaker.name, 'cast', round(len(first[speaker.name][1]) / rate, 1), 's', flush=True)
    del actor
    torch.cuda.empty_cache()
    actor = model('Base')
    for number, speaker, topic, line in todo:
        answer = line.answer
        text, voice, rate = first[speaker.name]
        torch.manual_seed(7000 + number + 1000 * take)
        with torch.inference_mode():
            same = actor.create_voice_clone_prompt(ref_audio=(voice, rate), ref_text=text, x_vector_only_mode=False)
            lines, rate = actor.generate_voice_clone(text=answer, language='English', voice_clone_prompt=same, temperature=.88, top_p=.97, top_k=40, max_new_tokens=220)
        path = mod / f'{file(number, speaker, topic)}.wav'
        path.parent.mkdir(parents=True, exist_ok=True)
        done = level(lines[0], rate)
        sf.write(path, done, RATE, subtype='PCM_16')
        print(path.name, round(len(done) / RATE, 1), 's for', len(answer.split()), 'words', flush=True)


if __name__ == '__main__': main()
