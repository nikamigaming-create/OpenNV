"""Films animals of the finished land that do as they please: only the camera is led."""
import time

from alive import sheet
from clip import Camera
from game import said

LAND, UNIT = 'HighWater.esp', 70


class Wild(Camera):
    """``title``: what the films of this place are called."""
    def __init__(self, title):
        super().__init__()
        self.title = title

    def find(self, form, name='rIt'): return f'let {name} := GetFormFromMod "{LAND}" "{form}"\n'

    def look(self, form, start, end, seconds, high=60):
        """From one place to another in metres, with the eye on one of them."""
        self.do(self.find(form) + 'player.AuxVarSetRef "*HWEyeAt" rIt')
        self.eye(start, end, seconds, high=high)
        time.sleep(.7)

    def shoot(self, name, seconds, during=lambda: None):
        self.film(f'{self.title}-{name}', seconds)
        during()
        self.tape.communicate()
        sheet(f'{self.title}-{name}', seconds)

    def where(self, form):
        return [round(float(self.game.answer(self.find(form) + f'SetFunctionValue (rIt.GetPos {axis})', 'ref rIt')) / UNIT, 1) for axis in 'XYZ']

    def act(self, form, movement): self.do(self.find(form) + self.find(movement, 'rMod') + 'rIt.PlayIdle rMod')
    def calm(self, form, much=0): self.do(self.find(form) + f'rIt.SetAV Aggression {much}\nrIt.StopCombat')

    def arrive(self, world, x, y, z):
        """In units. The one who holds the camera is not seen, not hurt, and in the way of nobody."""
        said('there', self.game.move(world, x, y, z))
        self.do('SetGlobalValue TimeScale 1\nplayer.SetAV Speedmult 100')
        for line in ('tgm', 'tcl', 'tm'): self.game.console(line)
        self.do('ToggleFirstPerson 1\nlet rStart := CompileScript "HighWaterTrial/Film.txt"\nSetGameMainLoopCallback rStart 1 1 3')

    def leave(self): self.game.console('tcl'), self.game.console('tm')

    def shots(self, table, names):
        for name in names:
            table[name](self)
            said('frames a second', self.game.state().get('fps'))
