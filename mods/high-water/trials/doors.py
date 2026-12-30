"""Goes through the doors as a player does: asks the older sister, takes the boat to Miami, opens the night desk, asks the clerk, and goes back.

python doors.py        while hold.py holds the game
"""
import time

from game import SCRATCH, said
from wild import UNIT, Wild

ARDITH, CLERK = '001436', '002610'
BOAT, RAFT, DESK, OUT = '002604', '002605', '002606', '002607'
ROOF = -26.6 * UNIT, 39.55 * UNIT, 1.6 * UNIT


def main():
    c = Wild('doors')
    game = c.game
    c.do('player.AuxVarSetFlt "*HWBeat" 8')                    # the story of the first night is not what is tried here
    def seen(name): said(name, game.picture(SCRATCH / f'look/doors-{name}.jpg'))
    def through(name, door):
        c.do(c.find(door) + 'rIt.Activate player 1')
        time.sleep(1)
        game.until(lambda: game.state().get('loading') == '0' and game.alive(), 25)
        time.sleep(2.5)
        said(name, {k: game.state().get(k) for k in ('cell', 'x', 'y', 'z')})
        seen(name)
    def speaks(name, form):
        c.do(c.find(form) + 'rIt.Activate player 1')
        time.sleep(1.6)
        said(f'{name} menu', game.state().get('any_menu'))
        seen(f'{name}-greets')
        time.sleep(5)
        seen(f'{name}-asked')
        game.run('CloseAllMenus')
        time.sleep(1)
    said('there', game.move('HWGlades', -63. * UNIT, 23.6 * UNIT, 1.6 * UNIT))
    speaks('ardith', ARDITH)
    c.do(f'player.SetPosEx {-62.6 * UNIT} {13. * UNIT} {.5 * UNIT}')
    time.sleep(1)
    through('miami', BOAT)
    c.do('player.SetPosEx {} {} {}'.format(*ROOF))
    time.sleep(1.5)
    seen('roof')
    through('desk', DESK)
    speaks('clerk', CLERK)
    through('out', OUT)
    c.do(f'player.SetPosEx {-6.6 * UNIT} {22.5 * UNIT} {.5 * UNIT}')
    time.sleep(1)
    through('back', RAFT)


if __name__ == '__main__': main()
