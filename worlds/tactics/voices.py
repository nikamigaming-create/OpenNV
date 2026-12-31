"""Records what the people of the missions say. Every speaker gets one voice, designed once, and reads all lines with it.

    <python of the voice studio> worlds/tactics/voices.py <studio> <built-tactics> [take]

Offline, on this PC. ``build`` leaves the list ``lines.json`` and takes a recording from ``voices`` wherever there is one, so
build once, record, and build again. What is there already stays. Delete a bad line and record it with another take; where the
voice itself is bad, delete its ``cast-`` file and all its lines.
"""
import hashlib
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
ROOM = 5.5 * 2 ** 30                      # bytes of the graphics card that the studio needs


def shared():
    """Florida's booth, which already knows how to cut and level a line."""
    spec = spec_from_file_location('booth', HERE / 'mods/high-water/voices.py')
    booth = module_from_spec(spec)
    spec.loader.exec_module(booth)
    return booth


def main():
    studio, built, take = *map(Path, sys.argv[1:3]), int(*sys.argv[3:4] or (0,))
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    booth, store = shared(), built / 'voices'
    store.mkdir(exist_ok=True)
    lines = json.loads((built / 'lines.json').read_text(encoding='utf8'))
    todo = [line for line in lines if not (store / line['take']).exists()]
    print(len(todo), 'of', len(lines), 'lines to record', flush=True)
    if not todo: return
    if torch.cuda.mem_get_info()[0] < ROOM: raise SystemExit('Too little room on the graphics card')
    model = lambda name: Qwen3TTSModel.from_pretrained(str(studio / name), device_map='cuda:0', dtype=torch.bfloat16, attn_implementation='sdpa', local_files_only=True)
    said = {}
    for line in lines: said.setdefault(line['voice'], []).append(line['words'])
    texts = {voice: ' '.join(words[:3]) for voice, words in said.items()}        # enough to hear who it is
    kept = lambda voice: store / f"cast-{hashlib.sha1(voice.encode()).hexdigest()[:12]}.wav"
    actor = model('Design')
    for number, voice in enumerate(texts):
        if kept(voice).exists() or voice not in {line['voice'] for line in todo}: continue
        torch.manual_seed(2197 + number + 1000 * take)
        with torch.inference_mode(): sound, rate = actor.generate_voice_design(text=texts[voice], instruct=voice, language='English', temperature=.85, top_p=.97, top_k=40, max_new_tokens=420)
        sf.write(kept(voice), np.asarray(sound[0], 'float32').squeeze(), rate)
        print('cast', voice[:60], flush=True)
    del actor
    torch.cuda.empty_cache()
    actor = model('Base')
    for number, line in enumerate(todo):
        sound, rate = sf.read(kept(line['voice']), dtype='float32')
        torch.manual_seed(5000 + number + 1000 * take)
        with torch.inference_mode():
            same = actor.create_voice_clone_prompt(ref_audio=(sound, rate), ref_text=texts[line['voice']], x_vector_only_mode=False)
            sound, rate = actor.generate_voice_clone(text=line['words'], language='English', voice_clone_prompt=same, temperature=.88, top_p=.97, top_k=40, max_new_tokens=320)
        done = booth.level(sound[0], rate)
        sf.write(store / line['take'], done, booth.RATE, subtype='PCM_16')
        print(line['take'], round(len(done) / booth.RATE, 1), 's for', len(line['words'].split()), 'words:', line['words'][:50], flush=True)


if __name__ == '__main__': main()
