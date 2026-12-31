"""Place the actual non-grass stands from ClassicCountryGrowth in the Classic world plugins."""
import numpy as np
import struct

from .source import Export, FRAME, M, TURN
from .shape import Pile
from . import target
from ..crosscountry.records import rec, sub, text


def orientations(rows):
    """OpenNV's Y-up basis to the plugin's clockwise XYZ rotations in degrees, with uniform scale."""
    basis = TURN @ rows[:, :3].transpose(0, 2, 1).astype('f8') @ FRAME.T
    scale = np.linalg.norm(basis[:, :, 0], axis=1)
    if not np.isfinite(rows).all() or np.any(scale <= 0):
        raise ValueError('Invalid growth transform')
    basis /= scale[:, None, None]
    if (not np.allclose(basis.transpose(0, 2, 1) @ basis, np.eye(3), atol=2e-5)
            or np.any(np.linalg.det(basis) <= 0) or np.any(np.abs(basis[:, 0, 2]) >= 1)):
        raise ValueError('Growth transform cannot be represented by the plugin')
    pitch = np.arctan2(basis[:, 1, 2], basis[:, 2, 2])
    roll = -np.arcsin(basis[:, 0, 2])
    yaw = np.arctan2(basis[:, 0, 1], basis[:, 0, 0])
    return np.degrees(pitch), np.degrees(roll), np.degrees(yaw), scale


def instances(page, item):
    offset, length = item['rows']
    if (offset < 0 or offset % 4 or length != 12 * item['count'] or length <= 0
            or offset + length * 4 > page.raw.size):
        raise ValueError(f"Invalid instance data for {item['model']}")
    return page.array((offset, item['count']), 12).reshape(-1, 4, 3)


def prepare(campaign, stand):
    """One shared shape per model, including seeded trees and authored signs."""
    page = Export(campaign, 'growth')
    if page.rule != 'opennv-classic-standing/v1' or page.campaign != campaign:
        raise ValueError('Re-export the country with this version of OpenNV')
    if page.unsupported or page.missing:
        raise ValueError(f'Unresolved growth in the runtime export: {page.unsupported} {page.missing}')
    models = {}
    identity = np.eye(4, 3)
    for n, item in enumerate(page.things):
        name = f'{stand.key}_growth_{n:04}'
        models[name] = (item, instances(page, item))
        if '#' in item['model']:
            # The leaves are view-facing cards. Their corners are shader inputs, not mesh positions.
            continue
        pile = Pile()
        stand.surfaces(page, item['shape'], identity, FRAME, True, pile, item)
        if not stand.model(name, pile, hard=item['solid'] > 0):
            raise ValueError(f"No visible material in growth model {item['model']}")
    return models


def trees(models, ids, first):
    """Use the native tree renderer. Share the winning tree when its seed already matches."""
    requested = [(name, item['model'].split('#')) for name, (item, _) in models.items() if '#' in item['model']]
    if not requested:
        return b''
    winners = {}
    for master in target.sources():
        for form, fields in master.named(b'TREE'):
            winners[form] = dict(fields)
    choices = {}
    for form, fields in winners.items():
        if b'MODL' not in fields or b'ICON' not in fields:
            continue
        path = text(fields[b'MODL']).replace('\\', '/').strip('/').lower()
        path = path.removeprefix('meshes/').removeprefix('trees/').removesuffix('.spt')
        icon = text(fields[b'ICON']).replace('\\', '/').strip('/').lower()
        choices.setdefault((path, icon), []).append((form, fields))
    data = bytearray()
    for name, (model, picture, seed) in requested:
        key = (model.lower().removeprefix('trees/'), picture.lower())
        candidates = choices.get(key, [])
        if not candidates:
            raise ValueError(f'No installed tree has both {model} and {picture}')
        selected = struct.pack('<i', int(seed))
        found = next((form for form, row in candidates if row.get(b'SNAM') == selected), None)
        if found is not None:
            ids[name] = found
            continue
        if len(candidates) != 1:
            raise ValueError(f'Ambiguous tree settings for {model}')
        _, source = candidates[0]
        if any(len(source.get(tag, b'')) != size for tag, size in ((b'OBND', 12), (b'CNAM', 32), (b'BNAM', 8))):
            raise ValueError(f'Incomplete tree settings for {model}')
        ids[name] = first
        first += 1
        data += rec('TREE', ids[name], sub('EDID', name) +
                    b''.join(sub(tag.decode(), selected if tag == b'SNAM' else source[tag])
                             for tag in (b'OBND', b'MODL', b'ICON', b'SNAM', b'CNAM', b'BNAM')))
    return bytes(data)


def plant(models, ids, ground, occupied, put):
    """Adjust only for the destination surface and explicit expansion conflicts. Account for every exclusion."""
    land = ground.land
    additions = [land.world(place['at']) for place in land.said['places'] if place.get('of') and not place['under']]
    across, along = land.said['half']
    counts = {}
    for name, (item, rows) in models.items():
        pitch, roll, yaw, scale = orientations(rows)
        x, y = land.world((rows[:, 3, 0].astype('f8'), rows[:, 3, 2].astype('f8')))
        z = ground.z(x, y) + rows[:, 3, 1].astype('f8') * M
        if not np.isfinite(z).all():
            raise ValueError(f"Non-finite destination surface for {item['model']}")
        radius = item['solid'] * scale
        district = np.zeros(len(rows), bool)
        for a, b in additions:
            district |= (np.abs(x - a) < (across + radius) * M) & (np.abs(y - b) < (along + radius) * M)
        conflicts = 0
        placed = 0
        for k in np.flatnonzero(~district):
            if occupied(x[k], y[k], max(2., radius[k])):
                conflicts += 1
                continue
            put(ids[name], x[k], y[k], z[k], yaw[k], float(scale[k]), tilt=(pitch[k], roll[k]))
            placed += 1
        counts[name] = dict(model=item['model'], source=len(rows), district=int(district.sum()),
                            occupied=conflicts, placed=placed)
    return counts
