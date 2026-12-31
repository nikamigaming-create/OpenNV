"""Build the optional door patch after both standalone mods, never into either one.

python -B ring_link.py hall/OpenNV.esp ../ring/mod/FCRing.esp new-folder
Load OpenNV.esp and FCRing.esp before FCVaultRing.esp.
"""
from pathlib import Path
import struct
import sys

import build
import own
from wastes.crosscountry.records import group, rec, sub
from wastes.plugin_records import body, fields, records

PATCH = 'FCVaultRing.esp'
HALL = 0x01000800
RING = 0x02000800
INWARD = 0x03000800
OUTWARD = 0x03000801
BASE = 0x03000802
DOOR = r'Dungeons\Vault\Doors\VDoorSliding02.NIF'


def source(path, editor_id, need_wall=False):
    data = path.read_bytes()
    cell = None
    wall = None
    for kind, number, flags, offset, length, parents in records(data, tops=(b'CELL',)):
        if kind not in (b'TES4', b'CELL', b'REFR'):
            continue
        raw = body(data, flags, offset, length)
        if kind == b'TES4':
            masters = [v for k, v in fields(raw) if k == b'MAST']
            if masters != [b'FalloutNV.esm\0'] or not flags & 1:
                raise ValueError(f'Unexpected masters or flags for {path.name}')
        if kind == b'CELL' and number == HALL:
            if dict(fields(raw))[b'EDID'] != editor_id + b'\0':
                raise ValueError('Unexpected interior')
            cell = raw
        if kind == b'REFR' and need_wall and (6, struct.pack('<I', HALL)) in parents:
            row = dict(fields(raw))
            if row.get(b'DATA') == struct.pack('<6f', -256, -1792, 0, 0, 0, 0):
                if wall is not None or row.get(b'NAME') != struct.pack('<I', 0x04063E):
                    raise ValueError('South wall is occupied or changed')
                wall = build.ref(number, 0x040643, (-256, -1792, 0))
    if not cell or need_wall and not wall:
        raise ValueError(f'Missing interior or wall in {path.name}')
    return cell, wall


def plugin(hall, ring):
    hall_data, wall = source(hall, b'FCVault', True)
    ring_data, _ = source(ring, b'FCRing')
    inward = own.leads(INWARD, BASE, (-256, -1920, 0, 0), OUTWARD, (175, -315, 2, 270))
    outward = own.leads(OUTWARD, BASE + 1, (286, -315, 0, 90), INWARD, (-256, -1792, 2, 0))
    vault = rec('CELL', HALL, hall_data) + group(HALL, 6, group(HALL, 8, inward) + group(HALL, 9, wall))
    arena = rec('CELL', RING, ring_data) + group(RING, 6, group(RING, 8, outward))
    doors = own.door(BASE, 'FCConflictDoor', 'Conflict Resolution Room', DOOR)
    doors += own.door(BASE + 1, 'FCConflictReturn', 'The vault', DOOR)
    data = group('DOOR', 0, doors) + group('CELL', 0, group(8, 2, group(4, 3, vault + arena)))
    count = sum(1 for _ in build.every(data))
    header = sub('HEDR', struct.pack('<fII', 1.34, count, 0x804)) + sub('CNAM', 'Filthy Casuals')
    for master in ('FalloutNV.esm', 'OpenNV.esp', 'FCRing.esp'):
        header += sub('MAST', master) + sub('DATA', bytes(8))
    return rec('TES4', 0, header) + data


def write(hall, ring, folder):
    result = plugin(hall, ring)
    folder.mkdir(parents=True)
    with (folder / PATCH).open('xb') as output:
        output.write(result)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    write(*map(Path, sys.argv[1:]))
