"""Holds a New Vegas open on the wire with nothing but the ring in it: python session.py <minutes>. Start it through try.sh, from a terminal.
A small copy of game-wire/session.py with a folder of its own, so that two sessions do not write over each other.
"""
import shutil, subprocess, sys, threading, time
from pathlib import Path
sys.path[:0] = ['D:/code/ttwvr-seated-controls/tests', 'D:/code/ttwvr-seated-controls']
import flat_game as flat
HERE = Path(__file__).resolve().parent; WIRE = HERE / 'wire'; flat.HOME = HERE / 'organizer'; minutes = float(sys.argv[1])

over = threading.Event()
def know():
    """The loader between us and the game lives only for a moment; whoever misses it does not know the game as its own."""
    while not over.wait(.01 if not (WIRE / 'state.txt').exists() else 1): flat.games()

def close():
    """End the game this session opened, by the number it told us itself."""
    try: number = (WIRE / 'state.txt').read_text().split()[1]
    except (OSError, IndexError): return
    if number.isdigit() and 'FalloutNV.exe' in subprocess.run(['tasklist', '/FI', f'PID eq {number}'], capture_output=True, text=True).stdout: subprocess.run(['taskkill', '/F', '/PID', number], capture_output=True)

shutil.rmtree(WIRE, ignore_errors=True)
for name in ('in', 'out'): (WIRE / name).mkdir(parents=True)
flat.clean(flat.HOME)
PLUGINS = HERE.parent / 'mod/NVSE/Plugins'; PLUGINS.mkdir(parents=True, exist_ok=True); shutil.copy2(HERE.parent / 'obj/FCRing.dll', PLUGINS)      # now, and not when the wait for a turn began
try:
    flat.organizer('new-vegas', {'Wire': HERE.parents[1] / 'game-wire/mod', 'Ring': HERE.parent / 'mod'}, ['FCRing.esp'], {}, {}, size=(1600, 900))
    threading.Thread(target=know, daemon=True).start()
    print(time.strftime('%H:%M:%S'), 'start', flush=True)
    flat.play('new-vegas', minutes, lambda line, number: None, OPENNV_WIRE=str(WIRE))                     # once: a game that falls is a result, not a reason to begin again
finally: over.set(); close(); time.sleep(1.5); flat.clean(flat.HOME)
