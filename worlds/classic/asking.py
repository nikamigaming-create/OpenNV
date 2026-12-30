"""Old values and questions as New Vegas's own scripts write them."""
from collections import Counter

from . import intcode as I
from .speech import CARRIES, CLOCK, GLOBAL, VALUE

# What New Vegas calls the numbers of what somebody is and can do.
CALLED = dict(zip(range(5, 12), ('Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck'))) | dict(zip(
    range(32, 46), ('Barter', 'BigGuns', 'EnergyWeapons', 'Explosives', 'Lockpick', 'Medicine', 'MeleeWeapons', 'Repair', 'Science', 'Guns', 'Sneak', 'Speech', 'Survival', 'Unarmed'))) | {54: 'RadiationRads'}


class Asking:
    """Values as text, for the one script that ``speech`` has taken up."""

    def __init__(self, speech):
        self.s = speech
        self.lost = Counter()

    def name(self, form):
        """What scripts call a variable, given its number."""
        return next((name for name, (number, _) in self.s.vars.items() if number == form), None)

    def item(self, form):
        """What scripts call something one can carry, given its number."""
        return next((name for name, number in self.s.items.items() if number == form), None) or next((ed for number, ed, _ in self.s.own_items.values() if number == form), None)

    def value(self, e):
        """An old value as text, or nothing."""
        known = self.s.measure(e)
        if isinstance(known, (int, float)):
            return self.number(known)
        plain = known and self.measured(*known[:2])
        if plain:
            return f'({plain} + {self.number(known[3])})' if known[3] else plain
        if isinstance(e, tuple) and e[0] in ('+', '-', '*', '/', '%'):
            a, b = self.value(e[1]), self.value(e[2])
            return None if a is None or b is None else f'({a} {e[0]} {b})'
        made = self.s.worth(e)
        return None if made is None else self.formula(made)

    def measured(self, kind, what):
        """How a script asks for what a condition of a conversation asks for."""
        if kind == GLOBAL:
            return self.name(what)
        if kind == VALUE and what in CALLED:
            return f'(player.GetActorValue {CALLED[what]})'
        if kind == CARRIES and self.item(what):
            return f'(player.GetItemCount {self.item(what)})'
        return '(GameHour * 100)' if kind == CLOCK else None

    def number(self, n):
        return str(n) if n >= 0 else f'(0 - {-n})'

    def formula(self, e):
        if isinstance(e, (int, float)):
            return self.number(e)
        if e[0] == 'form':
            return self.name(e[1])
        return f'({self.formula(e[1])} {e[0]} {self.formula(e[2])})'

    def known(self, e, yes):
        """One question as text where the event itself holds the answer, or nothing."""

    def asked(self, e, yes):
        """One question as text, or True or False when its answer is settled."""
        text = self.known(e, yes)
        if text is not None:
            return text
        if isinstance(e, (int, float)):
            return bool(e) == yes
        if e[0] == 'not':
            return self.asked(e[1], not yes)
        if e[0] in ('and', 'or'):
            return self.several(e, yes)
        op, a, b = e if e[0] in I.OPPOSITE else ('!=', e, 0)
        fixed = [self.s.measure(x) for x in (a, b)]
        if all(isinstance(x, (int, float)) for x in fixed):
            return bool(I.DO[op](*fixed)) == yes
        a, b = self.value(a), self.value(b)
        if a is None or b is None:
            self.lost['ask ' + I.show(e)[:60]] += 1
            return not yes
        return f'{a} {op if yes else I.OPPOSITE[op]} {b}'

    def several(self, e, yes):
        """Questions that have to hold together, or of which one is enough."""
        both = (e[0] == 'and') == yes
        parts = [self.asked(x, yes) for x in e[1:]]
        if (not both) in parts:
            return not both
        parts = [x for x in parts if x is not both]
        return '(' + (' && ' if both else ' || ').join(parts) + ')' if parts else both

    def settled(self, e):
        """The answer that nothing in New Vegas can change, or nothing."""
        got = self.asked(e, True)
        return got if isinstance(got, bool) else None
