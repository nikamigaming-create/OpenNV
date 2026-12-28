"""Finds the lines of our scripts that the game does not understand. Each line is compiled alone and never runs.

python lines.py [script]...        while hold.py holds the game
"""
import re
import sys
from pathlib import Path

from game import Game

HERE = Path(__file__).parent
SCRIPTS = [*sorted((HERE.parent / 'data/nvse/user_defined_functions/HighWater').glob('*.txt')), *sorted((HERE / 'scripts').glob('*.txt'))]
DECLARED = re.compile(r'(ref|int|float|string_var|array_var)\s')
CLOSED = {'if': 'if {}\nendif', 'elseif': 'if {}\nendif', 'while': 'while {}\nbreak\nloop'}


def faults(game, path):
    """(number, line) of everything that does not compile alone."""
    lines = [line.strip() for line in path.read_text().splitlines()]
    declared, wrong = '\n'.join(line for line in lines if DECLARED.match(line)), []
    for number, line in enumerate(lines, 1):
        word, _, rest = line.partition(' ')
        if not line or line[0] == ';' or DECLARED.match(line) or word in ('scn', 'begin', 'end', 'else', 'endif', 'loop', 'return'): continue
        tried = CLOSED[word].format(rest) if word in CLOSED else line
        if game.answer(f'if 0\n{tried}\nendif\nSetFunctionValue 1', declared) != '1': wrong.append((number, line))
    return wrong


def main(*names):
    game = Game([], [], 0)
    for path in SCRIPTS:
        if names and path.stem not in names: continue
        whole = game.answer(f'let rScript := CompileScript "{path.parent.name if path.parent.name != "scripts" else "HighWaterTrial"}/{path.name}"\nSetFunctionValue rScript', 'ref rScript')
        print(f'{path.stem}: {"good" if whole.startswith("form") else "refused"}', flush=True)
        if not whole.startswith('form'):
            for number, line in faults(game, path): print(f'   {number}: {line}', flush=True)


if __name__ == '__main__': main(*sys.argv[1:])
