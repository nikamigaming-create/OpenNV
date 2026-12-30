"""Make the three original Across America dispatch lines with the offline studio."""

import argparse
import gc
import math
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import time
import wave

import numpy as np
from scipy import signal


LINES = {
    "WrenDispatch": "Across America, dispatch. Can you hear me?",
    "WrenPocket": "Look in the front pocket. That license is yours.",
    "WrenLate": "Same face. Same name. Two hundred years late.",
}
DIRECTION = (
    "An American woman in her early forties with a low, warm alto voice and "
    "a little grain around the edges. A night dispatcher speaking quietly into "
    "a close microphone to one driver she knows very well. Unhurried, with "
    "crisp consonants and a dry half-smile. Concern shows through on the question."
)
# This cue makes a new voice in memory. It is never a game line or a recording input.
CUE = "Check your mirrors, driver. I'll stay on this channel until you make it home."
SEED = 207758
RATE = 44100
TAKES = 3


def frame_levels(samples, rate):
    """Root mean square in ten-millisecond frames, including a partial last frame."""
    width = rate // 100
    padded = np.pad(samples, (0, -len(samples) % width))
    frames = padded.reshape(-1, width).astype(np.float64)
    return np.sqrt(np.mean(frames ** 2, axis=1))


def speech_bounds(samples, rate):
    if samples.ndim != 1 or not samples.size or not np.isfinite(samples).all():
        raise ValueError("Expected finite mono audio")
    levels = frame_levels(samples, rate)
    threshold = max(0.001, float(levels.max()) * 0.015)
    active = np.flatnonzero(levels > threshold)
    if not active.size:
        raise ValueError("No speech above the noise floor")
    return levels, active


def prepare(raw, rate):
    """Preserve pauses and word endings, leaving headroom for the game mixer."""
    sound = np.asarray(raw, dtype=np.float64).squeeze()
    levels, active = speech_bounds(sound, rate)
    if np.mean(np.abs(sound) >= 0.999) > 0.0001:
        raise ValueError("Source is clipped")
    first = max(0, (active[0] - 4) * (rate // 100))
    last = min(len(sound), (active[-1] + 9) * (rate // 100))
    sound = sound[first:last]
    highpass = signal.butter(2, 70, "highpass", fs=rate, output="sos")
    sound = signal.sosfilt(highpass, sound)
    divisor = math.gcd(RATE, rate)
    sound = signal.resample_poly(sound, RATE // divisor, rate // divisor)

    fade = np.linspace(0, 1, min(RATE // 160, len(sound) // 2))
    if len(fade):
        sound[:len(fade)] *= fade
        sound[-len(fade):] *= fade[::-1]
    levels, active = speech_bounds(sound, RATE)
    rms = np.sqrt(np.mean(levels[active] ** 2))
    peak = np.max(np.abs(sound))
    sound *= min(0.1 / rms, 0.78 / peak)
    sound = np.pad(sound, (RATE // 25, RATE // 12))
    return np.rint(sound * 32767).astype("<i2")


def inspect_pcm(pcm, shortest=1.5):
    sound = pcm.astype(np.float64) / 32768
    levels, active = speech_bounds(sound, RATE)
    duration = len(pcm) / RATE
    peak = np.max(np.abs(sound))
    rms = np.sqrt(np.mean(levels[active] ** 2))
    if not shortest <= duration <= 6.0:
        raise ValueError("Duration outside the pilot's speech window")
    if peak >= 0.99 or rms < 0.035 or rms > 0.18:
        raise ValueError("Invalid speech level")
    gaps = np.diff(active) - 1
    longest = int(gaps.max(initial=0))
    if longest > 90 or len(active) < len(levels) * 0.38:
        raise ValueError("Too much silence")
    lead = int(active[0])
    tail = len(levels) - int(active[-1]) - 1
    if not 2 <= lead <= 25 or not 5 <= tail <= 35:
        raise ValueError("Unexpected silence at clip boundaries")
    return (
        f"{duration:.3f}s peak {20 * math.log10(peak):.1f}dBFS "
        f"active {20 * math.log10(rms):.1f}dBFS "
        f"lead {10 * lead}ms tail {10 * tail}ms max pause {10 * longest}ms"
    )


def write_checked(path, pcm, shortest=1.5):
    with path.open("xb") as output:
        with wave.open(output, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(pcm.tobytes())
    with wave.open(str(path), "rb") as wav:
        if wav.getparams()[:3] != (1, 2, RATE) or wav.getcomptype() != "NONE":
            raise ValueError("Wrong WAV format")
        readback = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    if not np.array_equal(readback, pcm):
        raise ValueError("WAV samples changed")
    print(path.name, inspect_pcm(readback, shortest), flush=True)


def refuse_network(event, args):
    if event in {"socket.connect", "socket.sendto", "socket.sendmsg",
                 "socket.getaddrinfo", "socket.gethostbyname"}:
        raise RuntimeError("The dispatch studio runs offline")


def use_scratch(scratch):
    for name in ("TMP", "TEMP", "TMPDIR", "XDG_CACHE_HOME", "HF_HOME", "TORCH_HOME",
                 "MPLCONFIGDIR", "NUMBA_CACHE_DIR", "CUDA_CACHE_PATH", "TRITON_CACHE_DIR",
                 "TORCHINDUCTOR_CACHE_DIR"):
        os.environ[name] = str(scratch)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false",
                      TQDM_DISABLE="1")
    sys.addaudithook(refuse_network)


def speak(studio, output, lines=None):
    if lines is None:
        lines = LINES
    import torch
    from qwen_tts import Qwen3TTSModel

    if not torch.cuda.is_available():
        raise RuntimeError("Studio CUDA device unavailable")
    torch.set_num_threads(4)

    def seed(value):
        random.seed(value)
        np.random.seed(value)
        torch.manual_seed(value)

    def load(name):
        deadline = time.monotonic() + 180
        while torch.cuda.mem_get_info()[0] < 5.2 * 2 ** 30:
            if time.monotonic() > deadline:
                raise RuntimeError("Insufficient free video memory for the studio")
            time.sleep(3)
        print("Loading", name, flush=True)
        return Qwen3TTSModel.from_pretrained(
            str(studio / name), device_map="cuda:0", dtype=torch.bfloat16,
            attn_implementation="sdpa", local_files_only=True,
        )

    options = dict(temperature=0.82, top_p=0.96, top_k=40, max_new_tokens=135)
    design = load("Design")
    seed(SEED)
    with torch.inference_mode():
        reference, rate = design.generate_voice_design(
            text=CUE, instruct=DIRECTION, language="English", **options,
        )
    voice = np.asarray(reference[0], dtype=np.float32).squeeze()
    speech_bounds(voice, rate)
    if not 2 < len(voice) / rate < 10:
        raise RuntimeError("Unexpected voice design cue duration")
    del design
    gc.collect()
    torch.cuda.empty_cache()

    base = load("Base")
    takes = {name: [] for name in lines}
    with torch.inference_mode():
        prompt = base.create_voice_clone_prompt(
            ref_audio=(voice, rate), ref_text=CUE, x_vector_only_mode=False,
        )
        for number in range(1, TAKES + 1):
            seed(SEED + number)
            waveforms, rate = base.generate_voice_clone(
                text=list(lines.values()), language=["English"] * len(lines),
                voice_clone_prompt=prompt * len(lines), **options,
            )
            for name, waveform in zip(lines, waveforms, strict=True):
                try:
                    pcm = prepare(waveform, rate)
                    print(name, "take", number, inspect_pcm(pcm), flush=True)
                except ValueError as error:
                    print(name, "rejected", number, error, flush=True)
                    continue
                takes[name].append((len(pcm), number, pcm))

    if not all(takes.values()):
        raise RuntimeError("A pilot line has no usable takes")
    for name, candidates in takes.items():
        candidates.sort(key=lambda take: take[0])
        _, chosen, pcm = candidates[(len(candidates) - 1) // 2]
        print(name, "selected take", chosen, flush=True)
        write_checked(output / f"{name}.wav", pcm)


def main():
    from opening import SCENES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studio", type=Path)
    parser.add_argument("--slot", default="pilot")
    parser.add_argument("--scene", choices=SCENES)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.slot):
        parser.error("Use a new scratch directory name")
    if not args.studio.is_absolute() or str(args.studio).startswith(("\\\\", "//")):
        parser.error("The studio must be on a local drive")
    for model in ("Design", "Base"):
        if not (args.studio / model / "config.json").is_file():
            parser.error(f"Missing local {model} model")

    root = Path(__file__).resolve().parents[2]
    output = root / "tmp" / "road-voice" / args.slot
    if output.resolve() != output:
        parser.error("Scratch path is redirected")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        use_scratch(Path(temp))
        speak(args.studio, output, SCENES.get(args.scene))


if __name__ == "__main__":
    main()
