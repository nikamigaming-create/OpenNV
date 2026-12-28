"""A save made in the vault: loaded in the same game, then with Continue after the game was closed. Each time: where is the player, do the names answer, does the Mojave begin?"""
import math, time
from pathlib import Path
from wire import WIRE, alive, order, script, sight, state, stop, up
SHOTS = Path(__file__).resolve().parent / 'shots'; MENU = 'StartMenu/NOGLOW_BRANCH/main_container'; NAME = 'FCVaultTest'
PLACES = [(-2.2, 0.16, 0.82), (2.4, 0.42, 0.76), (-2.7, -0.48, 0.62), (-2.42, 1.22, 0.93), (-0.3, 0.55, 0.65), (-0.52, -0.8, 0.63)]      # the middles of the framed names, metres
SAVES = next(p for p in Path('D:/code/ttwvr-seated-controls/work/wire-game/profiles').iterdir() if (p / 'saves').is_dir()) / 'saves'

def ask(text): return script(f'begin function {{}}\nSetFunctionValue ({text})\nend', 4)

def look(k):
    """Turn to a name on the map, and a little up and down, until the use key would take it."""
    x, y, z = PLACES[k]; side, down = math.degrees(math.atan2(x, y + 4.91)), math.degrees(math.atan2(1.88 - z, math.hypot(x, y + 4.91)))
    for more in (0, .5, -.5, 1, -1, 1.5, -1.5, 2, -2):
        script(f'begin function {{}}\nplayer.SetAngle Z {side:.2f}\nplayer.SetAngle X {down + more:.2f}\nSetFunctionValue 1\nend', 3); time.sleep(.35)
        if ask('GetCrosshairRef')[7:] == f'{0xc5b + k:06X} kind 58': return True
    return False

def report(name):
    now = state(); print(name, {k: now.get(k) for k in ('cell', 'x', 'y', 'z', 'any_menu', 'message', 'main_menu')}, 'picture', sight(SHOTS / f'save-{name}.png'), flush=True)
    print('   start quest', ask('GetQuestRunning (GetFormFromMod "OpenNV.esp" "000B00")'), 'reach', ask('GetNumericGameSetting "iActivatePickLength"'), 'says', ask('GetUIString "HUDMainMenu/Messages/*:1/string"'), 'own eyes', ask('IsPC1stPerson'), flush=True)
    print('   names', [look(k) for k in range(6)], flush=True)

def listed(): return sorted(p.name for p in SAVES.iterdir())

def stamp(): return {p.name: p.stat().st_mtime_ns for p in SAVES.iterdir()}

def key(code):
    """A key held for a moment, as a finger does."""
    script(f'begin function {{}}\nHoldKey {code}\nSetFunctionValue 1\nend', 3); time.sleep(.2); return script(f'begin function {{}}\nReleaseKey {code}\nSetFunctionValue 1\nend', 3)

def first(ways, worked):
    """The first of several ways that does it, and its name."""
    for name, way in ways.items():
        said = way()
        for _ in range(12):
            time.sleep(.5)
            if worked(): return name
        print('   no:', name, said, flush=True)
    return None

time.sleep(6); report('before'); old = stamp()
print('saved with', first({'quicksave key': lambda: key(63), 'console': lambda: order('console', f'save {NAME}'), 'AutoSave': lambda: script('begin function {}\nAutoSave\nSetFunctionValue 1\nend', 5), 'ForceSave': lambda: script('begin function {}\nForceSave\nSetFunctionValue 1\nend', 5)}, lambda: stamp() != old), listed(), flush=True)
time.sleep(4); script('begin function {}\nplayer.SetAngle Z 180\nplayer.MoveTo player 0 -120 0\nSetFunctionValue 1\nend', 3); time.sleep(2); there = state().get('y'); print('moved to', there, flush=True)
print('loaded with', first({'quickload key': lambda: key(67), 'console': lambda: order('console', f'load {NAME}', 5)}, lambda: alive() and state().get('y') not in (there, None)), flush=True); time.sleep(8); up(60); time.sleep(4); report('loaded')
stop(); time.sleep(8); print('closed', not alive(), flush=True)
if not up(240): raise SystemExit('no second game')
for _ in range(60):
    rows = {k: str(ask(f'GetUIString "{MENU}/*:{k}/string"')).strip() for k in range(14)}
    if 'Continue' in rows.values(): break
    time.sleep(1)
time.sleep(55); row = next(k for k, word in rows.items() if word == 'Continue'); print('row', row, listed(), flush=True)
script('begin function {}\nSetCursorPos 1530 320\nSetFunctionValue 1\nend', 2); time.sleep(1); print('continue', script(f'ClickMenuButton "{MENU}/*:{row}"', 8), flush=True); time.sleep(3)
asked = MENU.replace('main_', 'confirm_'); rows = {k: str(ask(f'GetUIString "{asked}/*:{k}/string"')).strip() for k in range(6)}; yes = next((k for k, word in rows.items() if word.casefold() == 'yes'), None); print('asked', rows, flush=True)
if state().get('main_menu') == '1' and yes is not None: print('yes', script(f'ClickMenuButton "{asked}/*:{yes}"', 8), flush=True)
time.sleep(15); up(60); time.sleep(4); report('continued')
print('goes to the Mojave', look(0), script('ref rSeen\nbegin function {}\nlet rSeen := GetCrosshairRef\nrSeen.Activate player 1\nSetFunctionValue 1\nend', 4), flush=True); time.sleep(10); up(360); time.sleep(20)
now = state(); print('after it', {k: now.get(k) for k in ('cell', 'x', 'y', 'any_menu')}, 'own eyes', ask('IsPC1stPerson'), 'first quest', ask('GetStage (GetFormFromMod "FalloutNV.esm" "102037")'), sight(SHOTS / 'save-mojave.png'), flush=True)
