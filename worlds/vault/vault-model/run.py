"""Runs one of our scripts in Blender, one at a time and below normal priority."""
import subprocess, sys, os, re, time
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(here + '/out', exist_ok=True)
lock = here + '/out/busy'
while True:   # one of ours at a time: wait for the other to end
    try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
    except FileExistsError: time.sleep(2)
try: p = subprocess.run(['D:/SteamLibrary/steamapps/common/Blender/blender.exe', '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(here, sys.argv[1]), '--', *sys.argv[2:]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
finally: os.remove(lock)
lines = [l for l in p.stdout.splitlines() if l.strip() and not re.match(r'^(Fra:|Saved:|Time:|Blender |\d\d:\d\d\.\d+ )', l)]
print('\n'.join(lines[-60:])); sys.exit(p.returncode)
