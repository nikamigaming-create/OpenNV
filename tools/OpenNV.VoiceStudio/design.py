"""Design the original voice references, offline. No game data is read."""
import argparse
import json
import os
from pathlib import Path
import random
import time

os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", TOKENIZERS_PARALLELISM="false", TQDM_DISABLE="1")

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("studio", type=Path)
    cmd.add_argument("--only", nargs="+")
    opts = cmd.parse_args()
    folder = Path(__file__).resolve().parents[2] / "art" / "voices"
    cast = json.loads((folder / "cast.json").read_text(encoding="utf-8"))
    ckpt = opts.studio / "Design"
    if json.loads((ckpt / "verified.json").read_text(encoding="utf-8"))["revision"] != cast["revision"]:
        raise ValueError("Voice design checkpoint has a different revision")
    torch.set_num_threads(4)
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 5.15 * 2**30:
        raise RuntimeError("Voice design needs a free CUDA device")
    model = Qwen3TTSModel.from_pretrained(str(ckpt), device_map="cuda:0", dtype=torch.bfloat16,
                                         attn_implementation="sdpa", local_files_only=True)
    for row in cast["references"]:
        if not row["id"].isalpha():
            raise ValueError("Invalid reference name")
        destination = folder / (row["id"] + ".wav")
        if destination.exists() or (opts.only and row["id"] not in opts.only):
            continue
        start = time.perf_counter()
        seed = row["seed"]
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        with torch.inference_mode():
            takes, rate = model.generate_voice_design(
                text=row["text"], language="English", instruct=row["direction"],
                temperature=.83, top_p=.965, top_k=40, max_new_tokens=230)
        pcm = np.asarray(takes[0]).squeeze()
        if (rate != 24000 or pcm.ndim != 1 or not np.isfinite(pcm).all() or
                np.max(np.abs(pcm)) < .035 or not 2.5 <= len(pcm)/rate <= 14):
            raise RuntimeError(f"Unusable line for {row['id']}")
        tmp = destination.with_suffix(".part")
        try:
            sf.write(tmp, pcm, rate, subtype="PCM_16", format="WAV")
            tmp.rename(destination)
        finally:
            tmp.unlink(missing_ok=True)
        print(row["id"], f"{len(pcm)/rate:.2f}s, took {time.perf_counter()-start:.2f}s", flush=True)


if __name__ == "__main__":
    main()
