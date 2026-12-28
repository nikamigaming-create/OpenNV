"""loud.py: how loud the sounds of the small war are in the game's own files, and after what hall.py takes off. Reads them in memory only."""
import io, sys, wave, numpy as np
sys.argv = ['x', 'x']; source = open('D:/code/OpenNV/local/bench/shape.py', encoding='utf-8').read(); exec(source[:source.index('\ndef mesh')])
sys.path.append('D:/code/OpenNV/local/map-world'); import re, subprocess
said = open('D:/code/OpenNV/local/map-world/hall.py', encoding='utf-8').read(); exec(re.search(r'^SOUNDS = .*?\n\n', said, re.S | re.M)[0])
every = subprocess.run([sys.executable, 'models.py', 'sound', '--all'], capture_output=True, text=True).stdout.splitlines()
for file, quieter in SOUNDS:
    paths = [p for p in every if p.startswith('sound\\fx\\' + file) and '\\' not in p[len('sound\\fx\\' + file):]]
    for path, raw in taken(set(paths)).items():
        w = wave.open(io.BytesIO(raw)); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) if w.getsampwidth() == 2 else np.zeros(1); a = a.reshape(-1, w.getnchannels())
        print(f'{path.split(chr(92))[-1]:48s} {w.getnframes() / w.getframerate():5.1f} s  {w.getnchannels()} ch {w.getframerate()} Hz  peak {np.abs(a).max() / 32768:.2f}  rms {a.std() / 32768:.3f}  heard {a.std() / 32768 * 10 ** (-quieter / 20):.4f}')
