"""Drive the night road in the flat game: does it run smoothly, does it steer and brake, and how does it look?"""
import time
from pathlib import Path
from room import SHOTS, do, enter
from wire import WIRE, script, sight, state, stop
def ask(text): return script(f'begin function {{}}\nSetFunctionValue ({text})\nend', 4)
def hold(push, steer): return do('player.AuxVarSetFlt "*FCRoadTrial" 1', f'player.AuxVarSetFlt "*FCRoadTrial" {push} 1', f'player.AuxVarSetFlt "*FCRoadTrial" {steer} 2')
def said(name):
    now = state(); print(f'{name:10}', {k: now.get(k) for k in ('cell', 'fps', 'any_menu', 'x', 'y', 'z')}, 'speed', ask('player.AuxVarGetFlt "*FCRoadSpeed"'), 'side', ask('player.AuxVarGetFlt "*FCRoadSide"'), 'gone', ask('player.AuxVarGetFlt "*FCRoadGone"'), sight(SHOTS / f'road-{name}.png'), flush=True)

enter('FCRoad')
print('set', do('set GameHour to 23', 'player.SetPos X 0', 'player.SetPos Y 0', 'player.SetPos Z 45', 'player.SetAngle X 4', 'player.SetAngle Z 0', 'DisablePlayerControls 1 1 1 0 0 0 0', 'ForceWeather (GetFormFromMod "FalloutNV.esm" "176574") 1'), 'pieces', ask('player.AuxVarGetFlt "*FCRoadCount"'), 'hour', ask('GameHour'), flush=True); time.sleep(4)
said('still'); hold(1, 0); time.sleep(4); said('start'); time.sleep(12); said('fast')
frames = [script('begin function {}\nSetFunctionValue (GetSecondsPassed)\nend', 3) for _ in range(40)]; print('frames', frames, flush=True)
hold(1, -1); time.sleep(3); said('left'); hold(1, 1); time.sleep(4); said('right'); do('player.SetAngle Z 70'); time.sleep(1); said('window'); do('player.SetAngle Z 0')
hold(-1, 0); time.sleep(3.5); said('stopped')
for name in ('faults.txt', 'stuck.txt'): print(name, (WIRE / name).read_text(errors='replace')[:600] if (WIRE / name).exists() else 'none', flush=True)
stop(); (WIRE / 'end').touch()
