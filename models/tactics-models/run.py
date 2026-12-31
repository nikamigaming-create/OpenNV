"""Runs one of our scripts in Blender, one of ours at a time, in one of the three places that all tasks share (local/bench/blender.sh)."""
import subprocess, sys, os, re, time
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(here + '/out', exist_ok=True)
lock = here + '/out/busy'
while True:   # one of ours at a time: wait for the other to end
    try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
    except FileExistsError: time.sleep(2)
live = here + '/out/live.txt'
try:
  with open(live, 'w', errors='replace') as told: p = subprocess.run(['C:/Program Files/Git/usr/bin/bash.exe', os.path.join(os.path.dirname(here), 'bench', 'blender.sh').replace(os.sep, '/'), '-b', '-t', '4', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(here, sys.argv[1]), '--', *sys.argv[2:]], stdout=told, stderr=subprocess.STDOUT, creationflags=subprocess.NORMAL_PRIORITY_CLASS)
finally: os.remove(lock)
lines = [l for l in open(live, errors='replace').read().splitlines() if l.strip() and not re.match(r'^(Fra:|Saved:|Time:|Blender |\d\d:\d\d\.\d+ )', l)]
print('\n'.join(lines[-60:])); sys.exit(p.returncode)
