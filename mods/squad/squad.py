"""Build the independent squad packages and scripts in a new mod folder.

python -B mods/squad/squad.py <new folder>
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Only the binary record writer is shared. No High Water plugin, data or NPCs are loaded.
sys.path.insert(0, str(HERE.parent / 'high-water'))
from kit.records import OWN, P, field, group, plugin, record

SLOTS = 5
PLAYER = 0x14
FOLLOW, WANDER, TRAVEL, GUARD = 1, 5, 6, 14
RUN = 0x2000
SWIM = 0x40000
DRAW_WEAPON = 0x800000
NO_WARN_ATTACK = 0x10000000
ORDERS = (
    ('Wait', WANDER, 32, 0),
    ('Move', TRAVEL, 100, RUN | SWIM),
    ('Guard', GUARD, 320, DRAW_WEAPON | NO_WARN_ATTACK),
)


def package(form, name, behavior, radius, flags):
    content = field('EDID', 'FCSquad' + name)
    content += field('PKDT', P('<IBBHI', flags, behavior, 0, 0, 0))
    if behavior != FOLLOW:
        # Each slot gets its own package. The script sets its location to that
        # soldier's marker before applying it, including after a reload.
        content += field('PLDT', P('<iIi', 0, PLAYER, radius))
    content += field('PSDT', P('<bbBBi', -1, -1, 0, 255, 0))
    if behavior == FOLLOW:
        content += field('PTDT', P('<iIiI', 0, PLAYER, radius, 0))
    for event in ('POBA', 'POEA', 'POCA'):
        content += field(event, b'')
        content += field('INAM', 0)
        content += field('SCHR', bytes(18) + P('<H', 1))
        content += field('TNAM', 0)
    return record('PACK', OWN | form, content)


def orders():
    packs = package(0x800, 'Follow', FOLLOW, 200, SWIM | RUN)
    lists = b''
    for index, (name, behavior, radius, flags) in enumerate(ORDERS):
        content = field('EDID', 'FCSquad' + name + 'Posts')
        for slot in range(1, SLOTS + 1):
            form = 0x800 + 16 * index + slot
            packs += package(form, name + str(slot), behavior, radius, flags)
            content += field('LNAM', OWN | form)
        lists += record('FLST', OWN | (0x830 + index), content)
    data = group('PACK', 0, packs) + group('FLST', 0, lists)
    return plugin(data, 0x833, 'Squad orders by Filthy Casuals')


def build(out):
    """Refuse an existing folder. Never replace the user's installed mod."""
    written = orders()
    shutil.copytree(HERE / 'data', out)
    with (out / 'Squad.esp').open('xb') as stream:
        stream.write(written)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    build(Path(sys.argv[1]))
