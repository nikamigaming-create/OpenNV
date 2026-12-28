"""First look into the held trial world: does it draw, do the pages of the radio take a press, does the bird walk, does the boat go?

python first_look.py       while hold.py holds the game
"""
import time

from game import SCRATCH, Game
from squad_orders import BUTTONS, CHIEF, FLAMINGO, KNIGHT, ORDERS_MOD, RADIO, WORLD_MOD, Squads

HERE = SCRATCH / 'look'


def said(what, value): print(f'{what}: {value}', flush=True)


def main():
    game = Game([], [], 0)
    said('state', game.state())
    said('picture', game.picture(HERE / 'deck.jpg'))
    squads = Squads.__new__(Squads)
    squads.game, squads.men = game, {}
    squads.set_quest(CHIEF, 'iActiveSquad', 1)
    man = squads.spawn(KNIGHT)
    said('soldier', man)
    said('squad, order, own order', [squads.of(man, f'GetAV Variable0{n}') for n in (4, 5, 3)])
    game.run(f'let rRadio := GetFormFromMod "{ORDERS_MOD}" "{RADIO}"\nResetQuest rRadio\nStartQuest rRadio', 'ref rRadio')
    said('page came', game.until(lambda: game.state().get('message') == '1', 6))
    said('page', game.picture(HERE / 'page.jpg'))
    said('its buttons', [game.answer(f'let s := GetUIString "{BUTTONS}:{n}/string"\nSetFunctionValue s', "string_var s") for n in range(6)])
    said('press', game.run(f'ClickMenuButton "{BUTTONS}:1" 1'))
    time.sleep(1.5)
    said('next page', game.picture(HERE / 'page2.jpg'))
    game.close_messages()
    said('order through the pages', squads.order(1, 'wait'))
    time.sleep(1)
    said('order now', squads.of(man, 'GetAV Variable05'))
    bird = squads.spawn(FLAMINGO, WORLD_MOD, 200)
    said('bird', bird)
    time.sleep(2)
    said('bird stands', game.picture(HERE / 'bird.jpg'))
    said('bones', [game.answer(f'let r := GetForm "{bird}"\nlet a := r.GetNifBlockTranslation "{name}" 0 1\nlet n := a[{axis}]\nSetFunctionValue n', 'ref r\narray_var a\nfloat n') for name in ('Bip01 L Foot', 'Bip01 R Foot') for axis in (0, 1, 2)])


if __name__ == '__main__': main()
