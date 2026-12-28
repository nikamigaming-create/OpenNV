"""High Water in the headset, through the VR kit that is already there. The kit takes one add-on, under a name of its own.

python headset.py stage <folder>        puts the mod together for the kit; then: kit.py open <folder>
python headset.py boat                  while the kit holds the game: drives the airboat with the left stick, counts and takes pictures
"""
import math
import shutil
import sys
import time
from pathlib import Path

from game import SCRATCH, said

KIT = Path('D:/code/OpenNV/local/game-wire')
OURS, THE_KITS = 'HighWater.esp', 'OpenNV.esp'
STORY = Path(__file__).parents[1] / 'data'
START = (210, -7000, 60)                                                # where the airboat lies
COURSE = (('away', 0, 1, 5), ('to the left', -1, 1, 4), ('straight', 0, 1, 2), ('to the right', 1, 1, 6), ('half a push', 0, .5, 4), ('let go', 0, 0, 3), ('backwards', 0, -1, 3))      # stick to the right, stick ahead, seconds


def stage(folder):
    if folder.exists(): shutil.rmtree(folder)
    for part in (SCRATCH / 'mod', STORY): shutil.copytree(part, folder, dirs_exist_ok=True)
    (folder / OURS).rename(folder / THE_KITS)
    for script in folder.rglob('*.txt'): script.write_text(script.read_text(encoding='utf-8').replace(OURS, THE_KITS), encoding='utf-8')
    said('staged', f'{sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) >> 20} MB')


class Headset:
    def __init__(self):
        sys.path.insert(0, str(KIT))
        import kit
        self.kit = kit
        kit.SHOTS = SCRATCH / 'look'

    def at(self): return tuple(float(str(v).split()[-1]) for v in self.kit.ask('player.GetPos X', 'player.GetPos Y', 'player.GetPos Z'))
    def picture(self, name): said(name, self.kit.picture(f'vr-{name}'))

    def drive(self, name, right, ahead, seconds):
        """Holds the stick for some seconds and says how far that went and which way."""
        start = self.at()
        self.kit.xr(f'stick l {right} {ahead}')
        time.sleep(seconds)
        end = self.at()
        self.kit.xr('stick l 0 0')
        said(name, f'{math.dist(start[:2], end[:2]):.0f} units towards {math.degrees(math.atan2(end[0] - start[0], end[1] - start[1])):.0f} degrees, height {start[2]:.0f} to {end[2]:.0f}')


def boat():
    headset = Headset()
    headset.kit.do('player.MoveToCell HWMiami {} {} {}'.format(*START))
    time.sleep(12)
    headset.kit.xr('spectator off', 'capture layers off', 'capture size 1920 1440')
    said('answers', headset.kit.ask('player.GetPos X', 'player.GetPos Y', 'player.GetPos Z', 'GetLeftStickY', 'GetActiveMenuMode'))
    headset.picture('boat0')
    for n, leg in enumerate(COURSE):
        headset.drive(*leg)
        if n in (0, 3): headset.picture(f'boat{n + 1}')


if __name__ == '__main__':
    if sys.argv[1] == 'stage': stage(Path(sys.argv[2]))
    else: {'boat': boat}[sys.argv[1]]()
