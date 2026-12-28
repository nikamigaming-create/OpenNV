"""try.py studio out lines.json: speaks lines with voices designed from a description. lines.json: [{"file","direction","seed","text"}]. No game data is read."""
import json, os, random, sys, time
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", TOKENIZERS_PARALLELISM="false", TQDM_DISABLE="1")
import numpy as np, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
studio, out, lines = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text(encoding="utf8"))
for wait in range(60):
    if torch.cuda.mem_get_info()[0] > 5.15 * 2**30: break
    time.sleep(5)
torch.set_num_threads(4)
model = Qwen3TTSModel.from_pretrained(str(studio / "Design"), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa", local_files_only=True)
out.mkdir(parents=True, exist_ok=True)
for row in lines:
    seed = row["seed"]
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    with torch.inference_mode():
        takes, rate = model.generate_voice_design(text=row["text"], language="English", instruct=row["direction"],
                                                  temperature=row.get("heat", .83), top_p=.965, top_k=40, max_new_tokens=500)
    pcm = np.asarray(takes[0]).squeeze()
    sf.write(out / row["file"], pcm, rate, subtype="PCM_16")
    print(row["file"], f"{len(pcm)/rate:.1f}s", flush=True)
