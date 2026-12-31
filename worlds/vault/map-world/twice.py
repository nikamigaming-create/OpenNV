"""Finds records of a plugin that share one number: the game keeps only one of them."""
import struct
import sys
from collections import defaultdict
from pathlib import Path

HEAD = 24


def doubles(plugin):
    """Every number that more than one record has, with the kinds and names of those records."""
    seen, at = defaultdict(list), 0
    while at < len(plugin):
        kind, size = plugin[at:at + 4], struct.unpack_from('<I', plugin, at + 4)[0]
        if kind == b'GRUP':
            at += HEAD
            continue
        number, body = struct.unpack_from('<I', plugin, at + 12)[0], plugin[at + HEAD:at + HEAD + size]
        name = body[6:6 + struct.unpack_from('<H', body, 4)[0]].rstrip(b'\0').decode('latin1') if body[:4] == b'EDID' else ''
        seen[number].append(f'{kind.decode()} {name}'.strip())
        at += HEAD + size
    return {number: records for number, records in seen.items() if len(records) > 1}


if __name__ == '__main__':
    for number, records in sorted(doubles(Path(sys.argv[1]).read_bytes()).items()): print(f'{number:08X}', records)
