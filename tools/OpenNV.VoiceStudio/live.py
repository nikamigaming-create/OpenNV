"""Offline audio renderer. The host owns text selection, sequencing and spatial audio.

stdin contains small UTF-8 JSON requests. stdout is binary (id, kind, size,
mono PCM16 at 48 kHz). Only OpenNV's original, preauthored voices are inputs.
No clips, lines, paths or transcripts are saved to disk.
"""
import json
import os
from pathlib import Path
import queue
import random
import re
import struct
import sys
import threading

os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", TOKENIZERS_PARALLELISM="false",
                  TQDM_DISABLE="1", TRANSFORMERS_OFFLINE="1")
# Keep third party status messages out of the binary channel.
pipe = os.fdopen(os.dup(sys.stdout.fileno()), "wb", buffering=0)
os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
requests = queue.Queue(maxsize=16)
lock = threading.Lock()
active = {}
output_lock = threading.Lock()
READY, DATA, END, ERROR, BUSY, BAD_MODEL = range(6)


def send(key, kind, data=b""):
    with output_lock:
        packet = memoryview(struct.pack("<qii", key, kind, len(data)) + data)
        while packet:
            packet = packet[pipe.write(packet):]


def receive():
    for raw in sys.stdin.buffer:
        if len(raw) > 131072:
            raise ValueError("Request too large")
        row = json.loads(raw)
        key = row["id"]
        if row.get("cancel"):
            with lock:
                if key in active:
                    active[key].set()
            continue
        token = threading.Event()
        with lock:
            if key <= 0 or key in active:
                raise ValueError("Invalid speech id")
            active[key] = token
        try:
            requests.put_nowait((key, token, row))
        except queue.Full:
            with lock:
                del active[key]
            send(key, BUSY)


def listen():
    try:
        receive()
    finally:
        # Parent shutdown or broken pipe must release the GPU even mid-render.
        os._exit(0)


def phrases(text):
    # Give long turns breathing room at actual punctuation. Never rewrite,
    # summarize or submit line fragments from the prompt as target text.
    text = " ".join(text.split())
    while len(text) > 235:
        at = max(text.rfind(x, 75, 236) for x in (". ", "! ", "? ", ", ", ": ", "; "))
        if at < 0:
            at = text.rfind(" ", 1, 236)
        if at <= 0:
            raise ValueError("No safe word break")
        yield text[:at + 1].strip()
        text = text[at + 1:].strip()
    if text:
        yield text


def compress(model, torch):
    """Row-scaled int8 weights for memory-bound language layers only."""
    class CompactLinear(torch.nn.Module):
        def __init__(self, layer):
            super().__init__()
            scale = (layer.weight.detach().float().abs().amax(1, keepdim=True) / 127).clamp_min(1.e-10)
            self.register_buffer("packed", (layer.weight.detach().float() / scale).round().clamp(-127, 127).to(torch.int8))
            self.register_buffer("scale", scale.to(layer.weight.dtype))
            self.bias = layer.bias

        def forward(self, x):
            value = torch.nn.functional.linear(x, self.packed.to(x.dtype), None)
            value = value * self.scale.view(-1)
            return value if self.bias is None else value + self.bias

    for block in (model.base_lm, model.residual_lm):
        for part in block.modules():
            for name, layer in part.named_children():
                if isinstance(layer, torch.nn.Linear) and layer.weight.numel() > 65535:
                    setattr(part, name, CompactLinear(layer))
        torch.cuda.empty_cache()


def accelerate(model, torch):
    # Cache only the three fixed-size inference kernels. Prompt encoding,
    # sampling and VAE playback retain variable-length execution.
    from functools import wraps

    def captured(fn):
        graph = result = saved = signature = None
        calls = 0

        @wraps(fn)
        def replay(*args, **kwargs):
            nonlocal graph, result, saved, signature, calls
            values = args + tuple(kwargs.values())
            sig = (len(args), tuple(kwargs), tuple((tuple(v.shape), v.dtype, v.device) if torch.is_tensor(v)
                                                    else v for v in values))
            if signature is None:
                signature = sig
            if sig != signature:
                return fn(*args, **kwargs)
            calls += 1
            if calls < 3:
                return fn(*args, **kwargs)
            if graph is None:
                saved = tuple(v.clone() if torch.is_tensor(v) else v for v in values)
                graph = torch.cuda.CUDAGraph()
                with torch.cuda.graph(graph):
                    result = fn(*saved[:len(args)], **dict(zip(kwargs, saved[len(args):])))
            else:
                for dest, src in zip(saved, values):
                    if torch.is_tensor(dest):
                        dest.copy_(src)
            graph.replay()
            return result.clone()
        return replay

    for lm in (model.base_lm, model.residual_lm):
        lm.forward_step = captured(lm.forward_step)
    model.feat_decoder.forward = captured(model.feat_decoder.forward)


def main():
    studio, folder = (Path(p) for p in sys.argv[1:])
    ckpt = studio / "Vox"
    voices = json.loads((folder / "cast.json").read_text(encoding="utf-8"))
    refs = {v["id"]: v["text"] for v in voices["references"]}
    if not refs or not all(re.fullmatch(r"[a-z]+", k) and (folder / (k + ".wav")).is_file() for k in refs):
        send(0, BAD_MODEL)
        return
    meta = json.loads((ckpt / "verified.json").read_text(encoding="utf-8"))
    if (meta.get("repo") != "openbmb/VoxCPM2" or
            meta.get("revision") != "7936080b41163874f38610f46f438e2c0757f9fd"):
        send(0, BAD_MODEL)
        return
    import numpy as np
    import torch
    from voxcpm import VoxCPM
    torch.set_num_threads(4)
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 5.95 * 2**30:
        send(0, BUSY)
        return
    model = VoxCPM(str(ckpt), enable_denoiser=False, zipenhancer_model_path=None,
                   optimize=False, device="cuda")
    if model.tts_model.sample_rate != 48000:
        send(0, BAD_MODEL)
        return

    network = model.tts_model
    # Phrases and their original reference take far less context than a
    # long-form audiobook. Keep the two attention buffers fixed across turns.
    for lm in (network.base_lm, network.residual_lm):
        lm.setup_cache(1, 1536, network.device, torch.bfloat16)
    compress(network, torch)
    accelerate(network, torch)

    def stream(voice, text, seed):
        ref = str(folder / (voice + ".wav"))
        prompt = refs[voice]
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        for part in phrases(text):
            yield from model.generate_streaming(
                text=part, reference_wav_path=ref, prompt_wav_path=ref,
                prompt_text=prompt, cfg_value=2.0, inference_timesteps=4,
                max_len=max(150, len(part) * 3), retry_badcase=False)

    with torch.inference_mode():
        for _ in stream("ledger", "Ready.", 144):
            pass
        torch.cuda.empty_cache()
        threading.Thread(target=listen, daemon=True).start()
        send(0, READY)
        while True:
            key, token, row = requests.get()
            try:
                if token.is_set():
                    continue
                voice, text = row["voice"], row["text"]
                if voice not in refs or not text.strip() or len(text) > 16384:
                    raise ValueError("Invalid speech request")
                rendered = 0
                for part in stream(voice, text, row["seed"]):
                    if token.is_set():
                        break
                    pcm = np.asarray(part).reshape(-1)
                    if not len(pcm):
                        continue
                    if not np.isfinite(pcm).all() or len(pcm) > 48000:
                        raise ValueError("Invalid PCM")
                    rendered += len(pcm)
                    send(key, DATA, np.rint(np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
                if not token.is_set():
                    send(key, END if rendered else ERROR)
            except Exception:
                send(key, ERROR)
            finally:
                with lock:
                    del active[key]


if __name__ == "__main__":
    try:
        main()
    except Exception:
        send(0, ERROR)
        sys.exit(1)
