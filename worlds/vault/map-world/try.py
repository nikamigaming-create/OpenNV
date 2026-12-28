"""Walk into the vault in the flat game and take pictures. Start it through run.sh, from a terminal.

python try.py <new-vegas|ttw> <picture folder> <minutes> <mod folder>
Uses the private test game of the old worlds, in a folder of its own. Nothing of the owner's is touched.
"""
import shutil, sys, threading, time
from pathlib import Path
sys.path[:0] = ['D:/code/ttwvr-seated-controls/tests', 'D:/code/ttwvr-seated-controls']
import flat_game as flat

flat.HOME = flat.ROOT / 'work/vault-game'
target, shots, minutes, mod = sys.argv[1], Path(sys.argv[2]).resolve(), float(sys.argv[3]), Path(sys.argv[4]).resolve()
FIRST, SETTLE, STAND, LOOK = 20, 24, 6, 4        # steps of half a second
# name, where one stands, how far one looks down, which way one looks
VIEWS = [('step', 0, -300, 42, 24, 0), ('west', -290, -250, 2, 14, 42), ('door', 0, 200, 2, -4, 0), ('back', 0, 250, 2, 12, 180), ('garage', 200, 180, 2, 0, 45)]

def write(said, *values): return f'WriteStringToFile "{flat.REPORT}" 1 "{said}" ' + ' '.join(values)
PLACE = ['fcX', 'fcY', 'fcZ']; WHERE = [f'let fc{axis} := player.GetPos {axis}' for axis in 'XYZ']

def walk():
    """The function the game calls every half second: into the vault, then from view to view."""
    steps = [(FIRST, [write('begins'), 'Console "coc FCVault"'])]; at = FIRST + SETTLE
    steps.append((at, ['let fcCell := player.GetParentCell', 'let fcThings := GetNumRefs 32 0', *WHERE, write('inside %n with %.0f things at %.0f %.0f %.0f', 'fcCell', 'fcThings', *PLACE)])); at += 2
    steps.append((at, ['DisablePlayerControls 1 1 1 1 1 1 1', 'Console "tm"'])); at += 2
    for name, x, y, z, down, turn in VIEWS:
        steps.append((at, [f'player.SetPos X {x}', f'player.SetPos Y {y}', f'player.SetPos Z {z}', f'player.SetAngle X {down}', f'player.SetAngle Z {turn}'])); at += STAND
        steps.append((at, [*WHERE, write(name + ' at %.0f %.0f %.0f', *PLACE)])); at += LOOK
    steps.append((at, [flat.stop('Vault'), write('done'), 'Console "qqq"']))
    rows = ['float fcStep', 'float fcX', 'float fcY', 'float fcZ', 'int fcThings', 'ref fcCell', 'begin function {}',
            '    let fcStep := 1 + player.AuxiliaryVariableGetFloat "*FCVault"', '    player.AuxiliaryVariableSetFloat "*FCVault" fcStep', *('    ' + l for l in flat.ANSWERED)]
    for when, lines in steps: rows += [f'    if fcStep == {when}', *('        ' + l for l in lines), '    endif']
    return '\n'.join(rows + ['end', ''])

def told(line, number):
    print(f'  {time.strftime("%H:%M:%S")} {line}', flush=True); flat.picture(shots / f'{number:02}-{line.split()[0]}.png')

over = threading.Event()
def watch():
    """Knows every process of the game from its start, and keeps the last sight of the window."""
    begun = time.time()
    while not over.wait(.01 if time.time() - begun < 20 else .3):      # the loader between us and the game lives only for a moment
        flat.games()
        if time.time() - begun < 20: continue
        if int(time.time()) % 6 == 0: flat.picture(shots / 'last.png'); time.sleep(1)

shutil.rmtree(shots, ignore_errors=True); shots.mkdir(parents=True); flat.clean(flat.HOME)
begin, starts = flat.beginning(target, 'Vault', flat.TICKS); said = []
try:
    flat.organizer(target, {'OpenNV': mod}, ['OpenNV.esp'], {**begin, 'Vault': walk()}, starts, size=(1600, 900))
    threading.Thread(target=watch, daemon=True).start(); said = flat.play(target, minutes, told)
finally:
    over.set(); time.sleep(1.5); flat.clean(flat.HOME)
log = (flat.GAME / 'nvse.log').read_text(errors='replace').splitlines()
wrong = [f'{log[i - 1]} | {l}' for i, l in enumerate(log) if 'FCTest' in l and 'successfully' not in l]
print('script faults:', wrong or 'none'); good = 'done' in said and any(l.startswith('inside') and '-1 things' not in l for l in said)
print('PASS' if good else 'FAIL', len(said), 'lines'); sys.exit(not good)
