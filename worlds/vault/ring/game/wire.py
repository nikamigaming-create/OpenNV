"""Talk to the New Vegas that session.py holds open.

python wire.py state | sight <picture> | console <line> | script <file or text> | wait <field> <value> [seconds] | end
"""
import json, os, subprocess, sys, time
from pathlib import Path
WIRE = Path(__file__).resolve().parent / 'wire'

def state():
    try: return dict(l.split(' ', 1) for l in (WIRE / 'state.txt').read_text(errors='replace').splitlines() if ' ' in l)
    except (FileNotFoundError, PermissionError): return {}

def alive(): return (WIRE / 'state.txt').exists() and time.time() - (WIRE / 'state.txt').stat().st_mtime < 2

def up(seconds=60):
    """Wait for a game that answers now."""
    end = time.time() + seconds
    while time.time() < end and not alive(): time.sleep(.2)
    return alive()

def order(kind, text, seconds=20):
    """Give an order and return what the game answers."""
    number = f'{time.time_ns()}.txt'; fresh = WIRE / 'in' / (number + '.new'); fresh.write_bytes(f'{kind}\n{text}\n'.encode('cp1252')); os.replace(fresh, WIRE / 'in' / number)
    end = time.time() + seconds
    while time.time() < end:
        if (WIRE / 'out' / number).exists(): time.sleep(.02); return (WIRE / 'out' / number).read_text(errors='replace').strip()
        time.sleep(.05)
    return 'no answer: the game is busy, loading or gone'

def script(text, seconds=20): return order("script", text if 'begin function' in text else f'begin function {{}}\nSetFunctionValue ({text})\nend', seconds)

def wait(field, value, seconds=60):
    """Until a field of the state has the value. Says whether it came."""
    end = time.time() + seconds
    while time.time() < end:
        if value in state().get(field, ''): return True
        time.sleep(.2)
    return False

def stop():
    """End the game from outside: told to quit from within the wire, it hangs."""
    if number := state().get('process'): subprocess.run(['taskkill', '/F', '/PID', number], capture_output=True)

def sight(picture):
    """What the game has drawn, as a picture. Says whether there is one."""
    from PIL import Image
    raw = WIRE / 'sight.bmp'; said = order('picture', str(raw))
    if said != 'taken': return said
    Image.open(raw).convert('RGB').save(picture); raw.unlink(); return True

if __name__ == '__main__':
    what, *rest = sys.argv[1:]
    if what == 'state': print('\n'.join(f'{k} {v}' for k, v in state().items()), f'\nage {time.time() - (WIRE / "state.txt").stat().st_mtime:.1f} s'); print((WIRE / 'faults.txt').read_text() if (WIRE / 'faults.txt').exists() else 'no faults')
    elif what == 'sight': print(sight(rest[0]))
    elif what == 'console': print(order('console', ' '.join(rest)))
    elif what == 'script': print(script(Path(rest[0]).read_text() if os.path.isfile(rest[0]) else ' '.join(rest)))
    elif what == 'wait': print(wait(rest[0], rest[1], float(rest[2]) if len(rest) > 2 else 60), state())
    elif what == 'end': (WIRE / 'end').touch(); stop()
