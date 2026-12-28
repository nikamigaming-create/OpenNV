"""The stop over the vault from all sides, by day: does everything stand on the ground, and which way does it face?"""
import math, sys, time
from room import SHOTS, do, enter
from wire import WIRE, order, sight, state, stop
enter('FCStop'); order('console', 'tm'); order('console', 'tcl'); time.sleep(3)
VIEWS = [(2050, -3600, 160, 700, 600, 200), (2700, 700, 260, 400, 500, 150), (1500, -900, 140, 300, 200, 150), (1500, 2150, 150, 260, 2150, 120), (-1400, 700, 260, 600, 600, 150),
         (260, 4300, 300, 500, 600, 100), (700, 900, 1500, 600, 700, 0), (700, -100, 130, 0, 0, 120), (900, 2300, 130, 260, 2150, 120), (1000, -2300, 200, 300, -1700, 100)]
for k, (x, y, z, to_x, to_y, to_z) in enumerate(VIEWS):
    turn = math.degrees(math.atan2(to_x - x, to_y - y)) % 360; tip = math.degrees(math.atan2(z - to_z, math.hypot(to_x - x, to_y - y)))
    do(f'player.SetPos X {x}', f'player.SetPos Y {y}', f'player.SetPos Z {z - 110}', f'player.SetAngle Z {turn:.1f}', f'player.SetAngle X {tip:.1f}' if tip >= 0 else f'player.SetAngle X (0 - {-tip:.1f})'); time.sleep(1.5)
    now = state(); print(k, {q: now.get(q) for q in ('cell', 'x', 'y', 'z', 'fps')}, sight(SHOTS / f'yard-{k:02d}.png'), flush=True)
stop(); (WIRE / 'end').touch()
