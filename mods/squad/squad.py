"""One squad for every land: up to five soldiers who follow, wait, go where the player looks, guard, attack, hold fire, crouch, and lend the
player their body. Whoever falls lies there until somebody helps. Needs New Vegas, xNVSE and JIP LN NVSE, and nothing else.

A land calls it like this. ``first`` is a whole form number with the land's own first byte; ROOM numbers from there on belong to the squad.

    sys.path.insert(0, 'mods/squad')
    import squad
    orders = squad.records(first, 'Tac')     # {'PACK': bytes, 'FLST': bytes}: put them into the groups of the plugin
    squad.ship(mod_folder)                   # copies the scripts, the same ones for every land

Then a script of the land lets somebody join, who has to stand in the world and have an NPC_ record of their own:

    let rOrders := GetFormFromMod "Land.esp" "002740"        ; the number that was ``first``
    let rCall := CompileScript "FCSquad/Join.txt"
    let iPlace := Call rCall rSoldier rOrders                ; 1 to 5, or 0 if nobody can join any more

From there on the player gives the orders: by using a soldier, or with G, or Back and the left shoulder of a controller.
A script gives them too. The numbers are in Tell.txt, and the player in the first place means everybody:

    let rCall := CompileScript "FCSquad/Order.txt"
    let iGiven := Call rCall rSoldier 3 rPlace               ; go to rPlace, any thing or marker

``FCSquad/Scene.txt rSoldier 1`` lets the orders rest while a scene needs that soldier, and 0 lets them go on; the player means everybody.
``FCSquad/Leave.txt rSoldier`` lets somebody go. ``rSoldier.AuxVarGetFlt "_FCSqDown"`` is above 0 while they lie on the ground.
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent / 'high-water') not in sys.path: sys.path.append(str(HERE.parent / 'high-water'))
from kit.records import P, field, record

PLACES, ROOM = 5, 0x20
PLAYER = 0x14
FOLLOW, WANDER, TRAVEL, GUARD = 1, 5, 6, 14                                      # kinds of package of the game
RUN, SWIM, ARMED, NO_WARNING = 0x2000, 0x40000, 0x800000, 0x10000000
# What needs a place: name, kind of package, how far from the place, how it is done.
POSTS = ('Wait', WANDER, 32, 0), ('Go', TRAVEL, 100, RUN | SWIM), ('Guard', GUARD, 320, ARMED | NO_WARNING)


def package(form, name, kind, radius, manner, place=PLAYER):
    """What somebody does until another order comes. Apply.txt tells the game where, when the order is given."""
    said = field('EDID', name) + field('PKDT', P('<IBBHI', manner, kind, 0, 0, 0))
    if kind != FOLLOW: said += field('PLDT', P('<iIi', 0, place, radius))
    said += field('PSDT', P('<bbBBi', -1, -1, 0, 255, 0))                          # at every hour of every day
    if kind == FOLLOW: said += field('PTDT', P('<iIiI', 0, PLAYER, radius, 0))
    for moment in ('POBA', 'POEA', 'POCA'):                                      # begins, ends, changes: nothing happens
        said += field(moment, b'') + field('INAM', 0) + field('SCHR', bytes(18) + P('<H', 1)) + field('TNAM', 0)
    return record('PACK', form, said)


def listed(form, name, forms): return record('FLST', form, field('EDID', name) + b''.join(field('LNAM', f) for f in forms))


def records(first, key):
    """The packages and lists, by kind. ``first`` is the list of all orders; ``key`` begins the names in the game's editor."""
    if not (0 < first < 0xFF000000) or (first & 0xFFFFFF) + ROOM > 0x1000000:
        raise ValueError("The squad needs a contiguous range in its own plugin")
    follow = first + 1
    packages, lists = package(follow, f'{key}SquadFollow', FOLLOW, 300, SWIM | RUN), b''
    posts = []
    for n, (name, kind, radius, manner) in enumerate(POSTS):
        row = first + 2 + n * (PLACES + 1)
        posts.append(row)
        mine = [row + 1 + place for place in range(PLACES)]
        packages += b''.join(package(form, f'{key}Squad{name}{place + 1}', kind, radius, manner) for place, form in enumerate(mine))
        lists += listed(row, f'{key}Squad{name}', mine)
    return {'PACK': packages, 'FLST': listed(first, f'{key}SquadOrders', [follow, *posts]) + lists}


def ship(mod):
    """Copies the scripts into the folder of a mod."""
    shutil.copytree(HERE / 'data', mod, dirs_exist_ok=True)
