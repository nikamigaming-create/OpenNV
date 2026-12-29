"""Create FCArcade.esp in a fresh folder after building the hall and machines.

python -B arcade_link.py hall/OpenNV.esp path/to/FCPinball.esp new-folder
"""
from pathlib import Path
import struct
import sys

import build
import funhouse
from wastes.crosscountry.records import group, rec, sub
from wastes.plugin_records import body, fields, records

PATCH = 'FCArcade.esp'
ACTIVATORS = {0x800: b'FCPinballTable', 0x806: b'FCPinballNightHaul', 0x807: b'FCPinballScrapBoxers'}


def inspect(path, kind):
    data = path.read_bytes()
    result = {}
    for tag, number, flags, start, size, _ in records(data, tops=[kind]):
        if tag == b'TES4':
            if [v for k, v in fields(data[start:start + size]) if k == b'MAST'] != [b'FalloutNV.esm\0']:
                raise ValueError(f'Unexpected masters in {path.name}')
        elif tag == kind:
            result[number] = body(data, flags, start, size)
    return result


def plugin(hall, cabinets):
    cell = inspect(hall, b'CELL').get(funhouse.CELL, b'')
    if dict(fields(cell)).get(b'EDID') != b'FCFunhouse\0':
        raise ValueError('Rebuild the hall with the Funhouse first')
    forms = inspect(cabinets, b'ACTI')
    placed = b''
    for index, (number, x, y) in enumerate(funhouse.MACHINES):
        base = forms.get(0x01000000 | number, b'')
        if dict(fields(base)).get(b'EDID') != ACTIVATORS[number] + b'\0':
            raise ValueError(f'Missing cabinet {number:06X}')
        placed += build.ref(0x03000810 + index, 0x02000000 | number, (x, y, 0), persist=True)
    key = funhouse.CELL & 0xFFFFFF
    block = rec('CELL', funhouse.CELL, cell) + group(funhouse.CELL, 6, group(funhouse.CELL, 8, placed))
    data = group('CELL', 0, group(key % 10, 2, group(key // 10 % 10, 3, block)))
    header = sub('HEDR', struct.pack('<fII', 1.34, sum(1 for _ in build.every(data)), 0x813))
    header += sub('CNAM', 'Filthy Casuals')
    for name in ('FalloutNV.esm', 'OpenNV.esp', 'FCPinball.esp'):
        header += sub('MAST', name) + sub('DATA', bytes(8))
    return rec('TES4', 0, header) + data


def write(hall, cabinets, folder):
    result = plugin(hall, cabinets)
    folder.mkdir(parents=True)
    with (folder / PATCH).open('xb') as output:
        output.write(result)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    write(*map(Path, sys.argv[1:]))
