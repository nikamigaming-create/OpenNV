"""A quest of the game: its stages, and the goals that the player sees."""
from .records import P, field, record
from .scripts import script

ENDS = 1


def quest(form, name, title, stages, goals):
    """``stages``: (stage, ENDS or 0, what happens then). ``goals``: (number, words, what the arrow points at)."""
    said = field('EDID', name) + field('FULL', title) + field('DATA', P('<BB2xf', 1, 55, 0))
    for stage, ends, calls in stages: said += field('INDX', P('<H', stage)) + field('QSDT', bytes((ends,))) + script(*calls)
    for goal, words, who in goals: said += field('QOBJ', P('<I', goal)) + field('NNAM', words) + field('QSTA', P('<II', who, 0))
    return record('QUST', form, said)
