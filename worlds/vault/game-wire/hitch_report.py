"""Name what the game did in its long frames. Reads the notes of hitches.hpp and the game's code that redirects.keep() saved.

python hitch_report.py <hitches.txt> <folder with the saved code>. Its table holds addresses, so it stays on this PC.
"""
from bisect import bisect_right
import collections
from pathlib import Path
import re
import struct
import sys

BASE = 0x400000


def functions(code, base):
    """Where functions begin: every place that is called, and every ordinary opening after padding."""
    begins = {base + match.end() for match in re.finditer(rb'[\xcc\xc3](?=\x55\x8b\xec)', code)}
    for match in re.finditer(rb'(?=\xe8(.{4}))', code, re.S):
        target = base + match.start() + 5 + struct.unpack('<i', match[1])[0]
        if base <= target < base + len(code) and (target & 15) == 0 and code[target - base - 1:target - base] in (b'\xcc', b'\xc3', b'\x90'):
            begins.add(target)
    return sorted(begins)


def frames(text):
    """[(milliseconds, [stack, ...]), ...] of the main thread, each stack from the innermost place outwards."""
    found = []
    for line in text.splitlines():
        if line.startswith('frame '):
            found.append((float(line[6:]), []))
        elif line and found and line[0] != '~':
            found[-1][1].append(line.split())
    return found


def others(text):
    """What the busiest other threads did while the main thread waited: {(its wait, thread): [stack, ...]}."""
    found, waits = collections.defaultdict(list), None
    for line in text.splitlines():
        if line.startswith('~'):
            thread, *stack = line[1:].split()
            found[waits, thread].append(stack)
        elif not line.startswith('frame '):
            waits = tuple(line.split())
    return found


def named(place, begins):
    module, _, offset = place.rpartition('+')
    if module.lower() != 'falloutnv.exe' or not offset:
        return module or place
    address = BASE + int(offset, 16)
    return f'{begins[bisect_right(begins, address) - 1]:08X}' if begins and address >= begins[0] else f'{address:08X}'


def shares(found, begins):
    """The part of the long frames each function was on the stack, and the part it was itself the innermost of the game's own."""
    whole, own = collections.Counter(), collections.Counter()
    for milliseconds, stacks in found:
        for stack in stacks:
            each = milliseconds / len(stacks)
            names = [named(place, begins) for place in stack]
            for name in set(names):
                whole[name] += each
            own[names[0]] += each
    return whole, own


if __name__ == '__main__':
    notes, saved = map(Path, sys.argv[1:3])
    file, = saved.glob('text-*.bin')
    begins = functions(file.read_bytes(), int(file.stem.split('-')[1], 16))
    found = frames(notes.read_text())
    whole, own = shares(found, begins)
    total = sum(ms for ms, stacks in found if stacks)
    print(len(found), 'long frames,', round(total), 'ms,', sum(len(stacks) for _, stacks in found), 'notes; longest', sorted((round(ms) for ms, _ in found), reverse=True)[:8])
    for title, table in (('on the stack', whole), ('innermost', own)):
        print(title)
        for name, ms in table.most_common(45):
            print(f'  {ms / total:6.1%}  {name}')
