"""What the driver has around him, seen in one frame of the running game: rays in every direction, what he looks at, and what is there to use."""
import math

import wire

RAYS, REACH = 48, 900
HEIGHTS = 50, 100                           # over a doorstep, and at the chest
# The game answers with what is left of a ray behind the place it hits, and with next to nothing when it hits nothing.
CAST = ' '.join(f'(GetP2PRayCastRange fX fY (fZ + {up}) (fX + {REACH} * (Sin fA)) (fY + {REACH} * (Cos fA)) (fZ + {up}) 6)' for up in HEIGHTS)
KINDS = (21, 22, 23, 27, 28, 200)           # activators, talking ones, terminals, containers, doors, people
FAN = f'''let i := 0
while i < {RAYS}
    let fA := i * {360 / RAYS}
    let sAll += sv_Construct "{' %.0f' * len(HEIGHTS)}" {CAST}
    let i += 1
loop
'''
THINGS = ''.join(f'''let rIt := GetFirstRef {kind} iDeep
while IsReference rIt
    if rIt != player && rIt.GetDisabled == 0 && (rIt.GetDistance player) < 1400
        let sAll += sv_Construct "|%i~%n~%.0f~%.0f~%.0f~%.0f" rIt rIt (rIt.GetPos X) (rIt.GetPos Y) (rIt.GetPos Z) (rIt.GetDistance player)
    endif
    let rIt := GetNextRef
loop
''' for kind in KINDS)


def look(face=None, things=False):
    """One look. ``face`` turns the head first. ``things`` also lists what can be used near by."""
    turn = '' if face is None else f'player.SetAngle Z {face % 360:.2f}\n'
    said = wire.script(f'''string_var sAll
ref rIt
ref rAim
int i
int iDeep
float fA
float fX
float fY
float fZ
begin function {{}}
{turn}let fX := player.GetPos X
let fY := player.GetPos Y
let fZ := player.GetPos Z
let iDeep := (player.IsInInterior) == 0
let rAim := GetCrosshairRef
let sAll := sv_Construct "%.1f %.1f %.1f %.1f %.1f %.0f " fX fY fZ (player.GetAngle Z) (player.GetAngle X) (GetActiveMenuMode)
if IsFormValid rAim
    let sAll += sv_Construct "%i" rAim
else
    let sAll += "0"
endif
{FAN}{THINGS if things else ''}SetFunctionValue sAll
end''', 6)
    head, *rows = said.split('|')
    words = head.split()
    if len(words) != 7 + RAYS * len(HEIGHTS):
        raise RuntimeError(f'No sight: {said[:120]}')
    x, y, z, facing, down, menu = map(float, words[:6])
    left = list(map(float, words[7:]))
    rays = [REACH - max(left[i:i + len(HEIGHTS)]) for i in range(0, len(left), len(HEIGHTS))]
    seen = {'at': (x, y, z), 'facing': facing, 'down': down, 'menu': int(menu), 'aim': words[6], 'rays': rays}
    if things:
        seen['things'] = [dict(zip(('id', 'name', 'x', 'y', 'z', 'far'), [n, name, *map(float, rest)])) for n, name, *rest in (row.split('~') for row in rows)]
        for one in seen['things']:
            one['name'] = one['name'].replace('<no name>', '')
    return seen


def bearing(here, there):
    return math.degrees(math.atan2(there[0] - here[0], there[1] - here[1])) % 360


def apart(a, b):
    return abs((a - b + 180) % 360 - 180)


def open_way(seen, wanted, far, before=None):
    """The free direction closest to the wanted one. A body needs room on both sides, and he keeps to the side he has begun to pass on."""
    need = min(far, 100)
    step = 360 / RAYS
    rays = seen['rays']

    def free(i):
        return rays[i] >= need and min(rays[i - 1], rays[(i + 1) % RAYS]) >= min(need, 50)
    best = [(apart(i * step, wanted) + (.3 * apart(i * step, before) if before is not None else 0), i * step) for i in range(RAYS) if free(i)]
    if not best:
        return max(range(RAYS), key=lambda i: rays[i]) * step
    _, way = min(best)
    return wanted if apart(way, wanted) <= step else way
