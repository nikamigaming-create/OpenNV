"""Field repairs live in the through-road world. Only the fitted part is
vehicle state. Loose sets are ordinary items and a stripped stack stays gone.
"""
from dataclasses import dataclass
import math

from . import industry, rail
from .records import P, group, rec, ref, sub


@dataclass(frozen=True)
class WheelSet:
    form: int
    name: str
    tire: str
    width: int
    half_height: int
    weight: float
    brake: int
    steer: float


ROAD = WheelSet(0x810, 'Road', 'Tire03', 29, 9, 12., 1150, .16)
TRAIL = WheelSet(0x811, 'Trail', 'Tire04', 57, 23, 18., 1650, .12)
SETS = (ROAD, TRAIL)
STACK = 0x0B834D  # TireStack02, five tires on the shoulder
FIRST = 0x820
SHOULDER = 720
LEAD = tuple(side * step for step in range(192, 1985, 64) for side in (1, -1))
FOOTPRINT = 34
AXLES = ('FrontL', 'FrontR', 'RearL', 'RearR')
ICON = r'Interface\Icons\PipboyImages\Weapons\Weapons_Tire_Iron.dds'


def items(own):
    """Use the native loose tire with Havok for the dropped inventory item."""
    parts = b''
    for wheel in SETS:
        x, z = wheel.width, wheel.half_height
        parts += rec('MISC', own + wheel.form, sub('EDID', 'FCHR' + wheel.name + 'Wheels')
                     + sub('OBND', P('<6h', -x, -x, -z, x, x, z))
                     + sub('FULL', f'Jackrabbit - {wheel.name} wheels')
                     + sub('MODL', rf'Clutter\Junk\{wheel.tire}.nif') + sub('ICON', ICON)
                     + sub('DATA', P('<If', 30, wheel.weight)))
    return group('MISC', 0, parts)


def location(surface, offset, verge):
    """Find firm ground beside the sign, clear of the actual signposts.

    The sign is 1.45 times its mesh size. Its nearer post stands 133.4
    units from the centre. A stack directly beside that post impales it.
    """
    sign = surface.r.bound // 4
    obstacles = [(x, y, 185 * scale) for _, x, y, _, _, scale in verge
                 if sign + min(LEAD) - 256 <= y <= sign + max(LEAD) + 256]
    candidates = []
    for advance in LEAD:
        y = sign + advance
        x = surface.route(y)[0] - SHOULDER
        if not rail.clear(surface, x, y, 140) or industry.reserved(surface.industry, x, y, 140):
            continue
        if any(math.hypot(x - u, y - v) < radius + FOOTPRINT for u, v, radius in obstacles):
            continue
        z = [surface.ground(x + dx, y + dy)
             for dx in (-FOOTPRINT, 0, FOOTPRINT) for dy in (-FOOTPRINT, 0, FOOTPRINT)]
        relief = max(z) - min(z)
        candidates.append((relief + abs(advance) / 300 + (advance < 0), x, y + offset, min(z), relief))
    if not candidates or min(candidates)[-1] > 9:
        raise ValueError(f'No clear tire stand in {surface.r.name}')
    _, x, y, floor, _ = min(candidates)
    return x, y, floor


def pile(own, surface, offset, verge):
    region = surface.r.number
    if not 0 < region < 0x30:
        raise ValueError(f'Unallocated roadside stock for {region}')
    return ref(own + FIRST + region, STACK, location(surface, offset, verge), persist=True,
               name=f'FCHRTires{region}')


def switch():
    """APP_CULLED is local to the current 3D. Reapply after streaming or loading."""
    lines = []
    for axle in AXLES:
        for i in range(4):
            hide = 'iTrail' if i < 2 else 'iRoad'
            lines.append(f'    rCab.SetNifBlockFlag "{axle}:{i}" 0 {hide} 0')
    for axle in AXLES:
        for i in range(4):
            hide = 'iTrail' if i < 2 else 'iRoad'
            lines.extend((f'    if eval (rCab.GetNifBlockFlag "{axle}:{i}" 0) != {hide}',
                          '        return', '    endif'))
    return '\n'.join(lines)
