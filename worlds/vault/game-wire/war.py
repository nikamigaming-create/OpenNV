"""Stories of the small people on the map, in the running game, one after another: how do they look, how fast do they run?"""
import sys, time
from room import SHOTS, enter
from wire import WIRE, order, script, sight, state, stop
import flat_game as flat
SAID = flat.GAME / 'OpenNVStage.log'
def playing(): return script('begin function {}\nSetFunctionValue (player.AuxVarGetFlt "*FCPlaying")\nend', 4)

enter(); order('console', 'tm'); every = float(sys.argv[1])
for story in sys.argv[2:]:
    print(story, script(f'begin function {{}}\nplayer.AuxVarSetStr "*FCPlay" "{story}"\nSetFunctionValue 1\nend', 5), flush=True); before = SAID.read_text(errors='replace').count('Everybody is dressed')
    for _ in range(60):
        if SAID.read_text(errors='replace').count('Everybody is dressed') > before: break
        time.sleep(.25)
    began = time.time(); ends = SAID.read_text(errors='replace').count('The story is over')
    for k in range(int(130 / every)):
        time.sleep(max(0, began + k * every - time.time())); print(k, round(time.time() - began, 1), state().get('fps'), sight(SHOTS / f'{story}-{k:02d}.png'), flush=True)
        if SAID.read_text(errors='replace').count('The story is over') > ends: break
print(SAID.read_text(errors='replace'), flush=True)
for name in ('faults.txt', 'stuck.txt'): print(name, (WIRE / name).read_text(errors='replace')[:600] if (WIRE / name).exists() else 'none', flush=True)
stop(); (WIRE / 'end').touch()
