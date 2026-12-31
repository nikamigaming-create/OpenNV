"""In which order the people of a game matter to its story: those of the main story first, then all other tasks by town, passers-by last."""
from functools import lru_cache

from . import cast, events, export, owned, quests
from .ways import Ways, belonging

# The tasks of the main story, as the player comes to them, by the number the old game keeps for each.
MAIN = {'fallout-1': (101, 31, 29, 188, 238, 43, 103, 108, 139, 140, 109, 308, 309),
        'fallout-2': (183, 9, 480, 619, 100, 85, 82, 396, 397, 487, 488, 169, 473, 474, 475, 476, 343, 512, 533, 534, 532)}
TOWNS = {'fallout-1': ('Vault 13', 'Shady Sands', 'Vault 15', 'Raiders', 'Junktown', 'Hub', 'Necropolis', 'Brotherhood', 'Glow', 'Boneyard', 'Cathedral', 'Military Base'),
         'fallout-2': ('Arroyo', 'Klamath', 'Den', 'Modoc', 'Ghost Farm', 'Vault City', 'Gecko', 'Broken Hills', 'New Reno', 'NCR', 'Vault 15', 'Vault 13', 'Redding', 'San Francisco', 'Navarro')}
LAST = 99


def place(row, what):
    return row.index(what) if what in row else LAST


@lru_cache(None)
def _homes(campaign):
    """The town of every old map."""
    return {floor[0]: town for town, floors in belonging(export.places(campaign), Ways(campaign)).items() for floor in floors}


@lru_cache(None)
def _tasks(campaign):
    return {variable for rows in quests.tasks(campaign).values() for _, variable, _, _ in rows}


@lru_cache(None)
def rank(campaign, script):
    """Smaller comes first: (what kind of person, which task or town, which town, the script)."""
    does = {deed.what[1] for deed in events.deeds(campaign, script) if deed.what[0] == 'set_global_var' and isinstance(deed.what[1], int)}
    town = min((place(TOWNS[campaign], _homes(campaign).get(stem)) for stem, _ in events.places(campaign).get(script, ())), default=LAST)
    main = min((place(MAIN[campaign], variable) for variable in does), default=LAST)
    if main < LAST:
        return 0, main, town, script
    if does & _tasks(campaign):
        return 1, town, 0, script
    known = owned.called(campaign, script) or script in {person for game, person in cast.everybody() if game == campaign}
    return 2 if known else 3, town, 0, script
