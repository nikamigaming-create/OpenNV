"""speak.py <studio>: speaks the lines that are new or changed, three takes of each, into voice/. Runs on this PC only.
first/ keeps the first words of everybody, from which all their lines take the voice; delete a file there for another voice."""
import gc, json, os, random, sys, time
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', TOKENIZERS_PARALLELISM='false', TQDM_DISABLE='1')
import numpy as np
import soundfile
import torch
from qwen_tts import Qwen3TTSModel

from lines import FIRST, LINES, VOICES

NEEDS, TAKES, SEED = 5.15 * 2 ** 30, 3, 1957
MORE = 9                                                                    # takes of a name, which is what an announcer is for
HERE, STUDIO = Path(__file__).parent, Path(sys.argv[1])
HOW = dict(language='English', temperature=.85, top_p=.965, top_k=40, max_new_tokens=130)


def model(name):
    while torch.cuda.mem_get_info()[0] < NEEDS:
        time.sleep(3)
    return Qwen3TTSModel.from_pretrained(str(STUDIO / name), device_map='cuda:0', dtype=torch.bfloat16, attn_implementation='sdpa', local_files_only=True)


def same_luck(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def save(path, sound, rate):
    soundfile.write(path, np.asarray(sound).squeeze(), rate, subtype='PCM_16')
    print(path.name, round(len(np.asarray(sound).squeeze()) / rate, 1), flush=True)


torch.set_num_threads(4)
for folder in ('first', 'voice'):
    (HERE / folder).mkdir(exist_ok=True)
unheard = [who for who in VOICES if not (HERE / 'first' / f'{who}.wav').exists()]
if unheard:
    design = model('Design')
    same_luck(SEED)
    with torch.inference_mode():
        sounds, rate = design.generate_voice_design(text=[FIRST[who] for who in unheard], instruct=[VOICES[who] for who in unheard],
                                                    **{**HOW, 'language': ['English'] * len(unheard)})
    for who, sound in zip(unheard, sounds):
        save(HERE / 'first' / f'{who}.wav', sound, rate)
    del design
    gc.collect()
    torch.cuda.empty_cache()

book = HERE / 'voice' / 'said.json'
said = json.loads(book.read_text()) if book.exists() else {}
base = model('Base')
for who in VOICES:
    heard = HERE / 'first' / f'{who}.wav'
    age = heard.stat().st_mtime
    names = [name for name, (speaker, text) in LINES.items() if speaker == who and (said.get(name) != [text, age] or not list(HERE.glob(f'voice/{name}-?.wav')))]
    if not names:
        continue
    sound, rate = soundfile.read(heard, dtype='float32')
    voice = base.create_voice_clone_prompt(ref_audio=(sound, rate), ref_text=FIRST[who], x_vector_only_mode=False)
    for i in range(0, len(names), 6):                                      # line by line, so that whatever breaks this off loses little
        for take in range(MORE):
            some = [name for name in names[i:i + 6] if take < TAKES or name.endswith('_name')]
            if not some:
                break
            same_luck(SEED + take)
            with torch.inference_mode():
                sounds, rate = base.generate_voice_clone(text=[LINES[name][1] for name in some], voice_clone_prompt=voice * len(some),
                                                         **{**HOW, 'language': ['English'] * len(some)})
            for name, sound in zip(some, sounds):
                save(HERE / 'voice' / f'{name}-{take}.wav', sound, rate)
        said.update({name: [LINES[name][1], age] for name in names[i:i + 6]})
        book.write_text(json.dumps(said, indent=1))
print('all spoken', flush=True)
