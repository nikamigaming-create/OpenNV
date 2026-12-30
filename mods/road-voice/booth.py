"""Audition the dispatcher locally, then direct each dramatic beat separately."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import random
import tempfile
import time

import numpy as np

from voice import use_scratch, speech_bounds

# A private conversation, long enough to hear the speaker change her mind.
# These are new synthetic speakers. No actor recording enters either model.
SIDES = (
    ("I kept that thermos you left in the cab. You know, the ugly one? Still keeps my coffee hot.",
     "An American woman about forty five, a smoky alto with a slight Texas lilt. "
     "Smiling fondly at an old friend, teasing him about the thermos, "
     "then surprised to find herself getting a little sentimental. Natural intimate film dialogue."),
    ("Hey, it's me. You all right? I heard the glass go, and then you just... you went quiet.",
     "American woman in her late thirties from the Nevada desert. Lived in low chest voice. "
     "A catch in her breath. Trying to keep the fear out of her voice while she waits for an answer. "
     "Vulnerable conversational English, quiet close microphone."),
    ("Well, I'll be damned. I'd know that old truck anywhere. Where've you been?",
     "A female truck dispatcher in her mid forties, from rural New Mexico. Warm, slightly husky. "
     "Genuine disbelief, a little laugh of relief, then a sudden soft question. "
     "Spontaneous speech, lightly accented American English. Dry studio sound."),
    ("I made the turn just fine. It's backing that thing into a loading dock that scares me.",
     "American woman around forty, wry and quick witted, a warm low alto with a hint of gravel. "
     "A private joke with the one person who knows her well. Natural American Southwest. "
     "One breath with an understated smile in her voice, relaxed close conversation."),
)
# The other people of the road. Each voice is designed once, and every line is read by that one recording.
OTHERS = {
    "Boy": ("My dad says the truck comes by every night. I just hold the lamp. That's all I do.",
            "A ten year old American boy from the Nevada desert, a small high unbroken child's voice. "
            "Frightened and tired, plain speech, no acting, a little out of breath, close microphone."),
    "Man": ("Put it down over there. Slowly. I am not going to say it a second time.",
            "A man of about fifty with a very low, rough, quiet voice. He never needs to raise it. "
            "Slow, dry, cold and tired. American, close microphone, no shouting."),
}
REFERENCE = {"Boy": "DesignBoy3", "Man": "DesignMan1"}                # which design was chosen: a child's pitch without shouting, and the lowest man
ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "tmp/road-voice/reads"
VOX = "7936080b41163874f38610f46f438e2c0757f9fd"


def read_slot(studio, kind):
    if not studio.is_absolute() or str(studio).startswith(("//", chr(92) * 2)):
        raise ValueError("Local studio required")
    path = studio / kind
    if not (path / "config.json").is_file():
        raise ValueError(f"Missing local {kind} model")
    if kind == "Vox" and json.loads((path / "verified.json").read_text())["revision"] != VOX:
        raise ValueError("Review the local voice model revision")
    return path


def choose_seed(torch, number):
    random.seed(number)
    np.random.seed(number)
    torch.manual_seed(number)


def record(name, signal, rate, **meta):
    import soundfile as sf
    x = np.asarray(signal, dtype=np.float32).squeeze()
    speech_bounds(x, rate)
    if not .25 < len(x)/rate < 18 or not name.isidentifier():
        raise ValueError("Unexpected audition length or tag")
    x *= .97 / max(.97, float(np.abs(x).max()))
    dest = BANK / f"{name}.wav"
    note = dest.with_suffix(".json")
    if dest.exists() or note.exists():
        raise FileExistsError(name)
    with dest.open("xb") as out:
        sf.write(out, x, rate, format="WAV", subtype="PCM_24")
    meta.update(sha256=hashlib.sha256(dest.read_bytes()).hexdigest(), original=True, rate=rate)
    with note.open("x") as out:
        json.dump(meta, out, indent=2)
    print(name, rate, f"{len(x)/rate:.2f}s", flush=True)


def cast(studio, torch, model):
    path = read_slot(studio, model)
    if model == "Vox":
        from voxcpm import VoxCPM
        actor = VoxCPM(str(path), enable_denoiser=False, zipenhancer_model_path=None,
                       optimize=False, device="cuda")
    else:
        from qwen_tts import Qwen3TTSModel
        actor = Qwen3TTSModel.from_pretrained(str(path), device_map="cuda:0", dtype=torch.bfloat16,
                                              attn_implementation="sdpa", local_files_only=True)
    for i, (text, note) in enumerate(SIDES, 1):
        key = f"{model}Wren{i}"
        seed = 147703 + 113 * i
        if (BANK / (key + ".json")).is_file():
            continue
        choose_seed(torch, seed)
        with torch.inference_mode():
            if model == "Vox":
                line = actor.generate(text=f"({note}){text}", cfg_value=2.0, inference_timesteps=15,
                                      max_len=305, retry_badcase=False)
                rate = actor.tts_model.sample_rate
            else:
                lines, rate = actor.generate_voice_design(text=text, instruct=note, language="English",
                                                          temperature=.88, top_p=.976, top_k=40, max_new_tokens=215)
                line = lines[0]
        record(key, line, rate, script=text, direction=note, seed=seed, model=model)


def meet(studio, torch):
    """Design the other voices, three tries each."""
    from qwen_tts import Qwen3TTSModel
    actor = Qwen3TTSModel.from_pretrained(str(read_slot(studio, "Design")), device_map="cuda:0", dtype=torch.bfloat16,
                                          attn_implementation="sdpa", local_files_only=True)
    for who, (text, note) in OTHERS.items():
        for k in range(1, 4):
            key = f"Design{who}{k}"
            if (BANK / (key + ".json")).is_file():
                continue
            seed = 201103 + 197 * k + 31 * len(who + text)
            choose_seed(torch, seed)
            with torch.inference_mode():
                lines, rate = actor.generate_voice_design(text=text, instruct=note, language="English",
                                                          temperature=.88, top_p=.976, top_k=40, max_new_tokens=215)
            record(key, lines[0], rate, script=text, direction=note, seed=seed, model="Design")


def reference_of(name):
    """The one recording that a line's voice is taken from."""
    from direction import VOICES
    who = VOICES.get(name)
    reference = BANK / ((REFERENCE[who] if who else 'DesignWren3') + '.wav')
    info = json.loads(reference.with_suffix('.json').read_text())
    if not info.get('original') or info['script'] != (OTHERS[who][0] if who else SIDES[2][0]) or not who and info['seed'] != 148042:
        raise ValueError('Use the original casting session')
    if hashlib.sha256(reference.read_bytes()).hexdigest() != info['sha256']:
        raise ValueError('Reference changed')
    return reference, info


def direct(studio, torch, model, number, names):
    from direction import BEATS
    path = read_slot(studio, model)
    reads = {}
    for name in names or BEATS:
        idx = tuple(BEATS).index(name)
        text, note = BEATS[name]
        key = f"{name}{model}{number}"
        reference, info = reference_of(name)
        if model == 'Vox' and number == 1:
            raise ValueError('First warm-ups are retired. Start Vox auditions at take 2.')
        if (BANK / (key + '.json')).is_file():
            prior = json.loads((BANK / (key + '.json')).read_text())
            if prior['script'] != text or prior['direction'] != note or prior['reference'] != info['sha256']:
                raise FileExistsError('Retake needs a new index')
            continue
        reads[key] = text, note, 770100 + number * 173 + idx * 11, reference, info
    if not reads:
        return
    if model == "Vox":
        from voxcpm import VoxCPM
        actor = VoxCPM(str(path), enable_denoiser=False, zipenhancer_model_path=None,
                       optimize=False, device="cuda")
    else:
        from qwen_tts import Qwen3TTSModel
        import soundfile as sf
        actor = Qwen3TTSModel.from_pretrained(str(path), device_map="cuda:0", dtype=torch.bfloat16,
                                              attn_implementation="sdpa", local_files_only=True)
    for key, (text, note, seed, reference, info) in reads.items():
        choose_seed(torch, seed)
        with torch.inference_mode():
            if model == "Vox":
                # Match the cast's natural delivery first. A direction plus a
                # prompt can leak into the recorded words. Never ship that read.
                extra = dict(prompt_text=info['script'], prompt_wav_path=str(reference)) if number != 3 else {}
                prompt_text = text if number != 3 else f"({note}){text}"
                line = actor.generate(text=prompt_text, cfg_value=2.0, inference_timesteps=12,
                                      reference_wav_path=str(reference), max_len=225, retry_badcase=False, **extra)
                rate = actor.tts_model.sample_rate
            else:
                prompt = actor.create_voice_clone_prompt(ref_audio=sf.read(reference, dtype='float32'),
                                                         ref_text=info['script'], x_vector_only_mode=False)
                lines, rate = actor.generate_voice_clone(text=text, language="English", voice_clone_prompt=prompt,
                                                          temperature=.90, top_p=.976, top_k=40, max_new_tokens=160)
                line = lines[0]
        record(key, line, rate, script=text, direction=note, seed=seed, model=model, reference=info['sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studio", type=Path)
    parser.add_argument('--take', type=int, choices=range(1, 10))
    parser.add_argument('--model', choices=('Vox', 'Base'))
    parser.add_argument('--names', nargs='+')
    parser.add_argument('--meet', action='store_true', help='Design the voices of the other people')
    args = parser.parse_args()
    if BANK.resolve() != BANK:
        raise ValueError("Unexpected output folder")
    BANK.mkdir(exist_ok=True, parents=True)
    os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
    with tempfile.TemporaryDirectory(dir=BANK) as temp:
        use_scratch(Path(temp))
        import torch
        torch.set_num_threads(4)
        if args.meet:
            meet(args.studio, torch)
            return
        models = ("Vox", "Design") if not args.take else ((args.model,) if args.model else ('Vox', 'Base'))
        for model in models:
            limit = time.monotonic() + 90
            while torch.cuda.mem_get_info()[0] < 5.5 * 2 ** 30:
                if time.monotonic() > limit:
                    raise RuntimeError("Insufficient VRAM for local auditions")
                time.sleep(3)
            if args.take:
                direct(args.studio, torch, model, args.take, args.names)
            else:
                cast(args.studio, torch, model)
            gc.collect()
            torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
