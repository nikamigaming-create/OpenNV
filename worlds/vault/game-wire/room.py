"""What every test in the vault begins with: into the room, with the greetings of the add-ons put away."""
import os, sys, time
from pathlib import Path
from wire import order, script, state, up
sys.path.insert(0, 'D:/code/ttwvr-seated-controls/tests')
SHOTS = Path(__file__).resolve().parent / 'shots'

def do(*lines, refs=''): return script(refs + 'begin function {}\n' + '\n'.join(lines) + '\nSetFunctionValue 1\nend', 6)

def quiet():
    """The add-ons greet a player who starts in the middle: their quests stop, and their boxes close."""
    if os.environ.get('FC_TTW_ONLY') != '1':
        print('quiet', do('let rGifts := CompileScript "FCVault/Gifts.txt"', 'Call rGifts 0', refs='ref rGifts\n'), flush=True)
    for _ in range(12):
        if state().get('any_menu') == '0': time.sleep(1.5)
        if state().get('any_menu') == '0': return
        do('CloseActiveMenu'); time.sleep(.8)
    print('still a menu', flush=True)

def enter(place='FCVault'):
    if not up(1200): raise SystemExit('no game')
    began, steady = time.time(), 0
    while time.time() - began < 90 and steady < 4: steady = steady + 1 if script('MenuMode 1013', 3) in ('1', '1.0') else 0; time.sleep(1)      # the main menu stands, and goes on standing
    print('menu after', round(time.time() - began), 's', order('console', 'coc ' + place), flush=True); time.sleep(6); up(60); quiet()
