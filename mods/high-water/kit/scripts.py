"""The short scripts that the game itself runs when somebody has answered or a quest goes on, already in the game's own bytes."""
from .records import P, field

PLAYER, CAPS = 0x14, 0xf
ON_PLAYER = 'AddItem', 'RemoveItem'
NUMBERS = {'AddItem': 0x1002, 'SetStage': 0x1039, 'RemoveItem': 0x1052, 'SetObjectiveCompleted': 0x11a2, 'SetObjectiveDisplayed': 0x11a3, 'ForceActiveQuest': 0x11dd}


def script(*calls):
    """Fields of a script that does one thing after the other. A call is the name of a command, a form, and whole numbers."""
    forms, lines, code = [], [], b''
    def place(form):
        if form not in forms: forms.append(form)
        return forms.index(form) + 1
    for name, form, *numbers in calls:
        if name in ON_PLAYER: code += P('<HH', 0x1c, place(PLAYER))
        what = P('<H', 1 + len(numbers)) + b'r' + P('<H', place(form)) + b''.join(b'n' + P('<i', n) for n in numbers)
        code += P('<HH', NUMBERS[name], len(what)) + what
        lines.append(f'{name} {form:08x} {" ".join(map(str, numbers))}')
    return field('SCHR', P('<5IHH', 0, len(forms), len(code), 0, 0, 0, 0)[:16] + P('<HH', 0, 1)) + field('SCDA', code) + field('SCTX', '; ' + '; '.join(lines)) + b''.join(field('SCRO', f) for f in forms)


NOTHING = field('SCHR', bytes(18) + b'\1\0')
