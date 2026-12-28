"""High Water in the headset, through the VR kit that is already there. The kit takes one add-on, under a name of its own.

python headset.py stage <folder>        puts the mod together for the kit, with the wire in it; then: kit.py open <folder>
python headset.py boat                  while the kit holds the game: drives the airboat with the left stick, counts and takes pictures
python headset.py opening               the same for the whole opening: only the sticks and the head move
"""
import math
import shutil
import sys
import time
from pathlib import Path

from game import SCRATCH, WIRE, WIRE_PLUGIN, Game, said
from play import BOAT, Player, opening

KIT = Path('D:/code/OpenNV/local/game-wire')
OURS, THE_KITS = 'HighWater.esp', 'OpenNV.esp'
STORY = Path(__file__).parents[1] / 'data'
START = (210, -7000, 60)                                                # where the airboat lies
COURSE = (('away', 0, 1, 5), ('to the left', -1, 1, 4), ('straight', 0, 1, 2), ('to the right', 1, 1, 6), ('half a push', 0, .5, 4), ('let go', 0, 0, 3), ('backwards', 0, -1, 3))      # stick to the right, stick ahead, seconds


def stage(folder):
    if folder.exists(): shutil.rmtree(folder)
    for part in (SCRATCH / 'mod', STORY, WIRE_PLUGIN): shutil.copytree(part, folder, dirs_exist_ok=True)
    (folder / OURS).rename(folder / THE_KITS)
    for script in folder.rglob('*.txt'): script.write_text(script.read_text(encoding='utf-8').replace(OURS, THE_KITS), encoding='utf-8')
    shutil.rmtree(WIRE, ignore_errors=True)
    for name in ('in', 'out'): (WIRE / name).mkdir(parents=True)
    said('staged', f'{sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) >> 20} MB')


class Wearer(Player):
    """Somebody with the headset on. The boat and the feet take the left stick, the eyes the head."""
    LAND = THE_KITS

    def __init__(self, game):
        super().__init__(game)
        sys.path.insert(0, str(KIT))
        import kit
        self.kit, kit.SHOTS = kit, SCRATCH / 'look'
        self.kit.xr('spectator off', 'capture layers off', 'capture size 1920 1440')

    def steer(self, push, side): self.kit.xr(f'stick l {side:.2f} {push:.2f}')
    def picture(self, name):
        self.shots += 1
        said(name, self.kit.picture(f'vr-{self.shots:02d}-{name}'))

    def look(self, way, down=0):
        """The body turns, and the head nods. In the boat the body looks where the boat goes, so the head turns there."""
        off = (way - self.value('player.GetAngle Z') + 180) % 360 - 180 if self.beat < 5 else 0
        if self.beat >= 5: self.game.run(f'player.SetAngle Z {way}')
        self.kit.xr(f'head pose 0 1.65 0 {off:.0f} {-down} 0')

    def walk(self, places, near=.8, seconds=14):
        """Walks from one place to the next with the stick. Says where it got stuck."""
        for place in places:
            end = time.time() + seconds
            while math.dist(self.at(), place) > near:
                if time.time() > end:
                    self.steer(0, 0)
                    return said('stuck', f'at {self.at()} on the way to {place}, height {self.value("player.GetPos Z"):.0f}')
                self.look_at(*place)
                self.steer(.6 if math.dist(self.at(), place) < 2 else 1, 0)
                self.watch()
        self.steer(0, 0)
        return True


def boat(wearer):
    """The course of the trial, with the stick held for some seconds at a time."""
    time.sleep(4)
    wearer.picture('boat')
    for n, (name, right, ahead, seconds) in enumerate(COURSE):
        start = wearer.at()
        wearer.steer(ahead, right)
        time.sleep(seconds)
        end = wearer.at()
        said(name, f'{math.dist(start, end):.0f} m towards {math.degrees(math.atan2(end[0] - start[0], end[1] - start[1])):.0f} degrees, the boat looks {wearer.of(BOAT, "GetAngle Z"):.0f}, stick {wearer.value("GetLeftStickY")}, {wearer.game.state().get("fps")} frames')
        if n in (0, 3): wearer.picture(f'boat-{name.replace(" ", "-")}')
    wearer.steer(0, 0)


if __name__ == '__main__':
    if sys.argv[1] == 'stage': stage(Path(sys.argv[2]))
    else:
        held = Game([], [], 0)
        said('the game answers', held.until(held.alive, 90))
        held.console('tgm')
        said('arrived', held.move('HWMiami', *START))
        {'boat': boat, 'opening': opening}[sys.argv[1]](Wearer(held))
