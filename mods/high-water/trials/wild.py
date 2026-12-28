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

    def glide(self, to):
        """To a far place in metres, high over the land: a long way in one jump leaves the ground undrawn."""
        at = [float(self.game.state()[axis]) / UNIT for axis in 'xy']
        far = max(abs(to[0] - at[0]), abs(to[1] - at[1]))
        self.do('player.AuxVarErase "*HWEyeAt"')
        self.eye((*at, 16), (*to[:2], 16), far / 16 + .1)
        time.sleep(far / 16 + .6)

    def shoot(self, name, seconds, during=lambda: None):
        self.film(f'{self.title}-{name}', seconds)
        during()
        self.taped()
        sheet(f'{self.title}-{name}', seconds)

    def where(self, form):
        return [round(float(self.game.answer(self.find(form) + f'SetFunctionValue (rIt.GetPos {axis})', 'ref rIt')) / UNIT, 1) for axis in 'XYZ']

    def act(self, form, movement): self.do(self.find(form) + self.find(movement, 'rMod') + 'rIt.PlayIdleEx rMod')
    def calm(self, form, much=0): self.do(self.find(form) + f'rIt.SetAV Aggression {much}\nrIt.StopCombat')

    def arrive(self, world, x, y, z):
        """In units. The one who holds the camera is not seen, not hurt, and in the way of nobody."""
        # The way leads through Miami. There the story would set the player into the boat, and the last film would pull the eye back.
        self.do('player.AuxVarSetFlt "*HWBeat" 8\nplayer.AuxVarSetFlt "*HWEyeLasts" 0')
        self.leave_boat()
        said('there', self.game.move(world, x, y, z))
        self.take()

    def shots(self, table, names):
        for name in names:
            table[name](self)
            said('frames a second', self.game.state().get('fps'))
