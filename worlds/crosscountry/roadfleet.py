"""First-party road vehicles for the through service.

Positions are metres relative to the road under the driver. Y is forward.
Each moving part has its own origin. The same dimensions set the position
of the travelling collision floor and the rotation rate of the tyres.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Vehicle:
    route: int
    name: str
    model: str
    slot: int
    speed: int
    response: float
    floor: int
    radius: float
    # The origin is below the driver. Local +Y points forward.
    left: float
    right: float
    front: float
    rear: float

    @property
    def eye(self):
        return (self.floor + 116) / 70

    def hubs(self):
        for end, y in (('Front', self.front), ('Rear', self.rear)):
            for side, x in (('L', self.left), ('R', self.right)):
                yield end + side, x, y


CAR = Vehicle(4, 'Jackrabbit', 'Jackrabbit', 7, 2670, .59, 18, .425, -52.307, 110.845, 132.237, -136.285)
BUS = Vehicle(5, 'Pioneer coach', 'Pioneer', 9, 1430, .32, 55, .515, -.556 * 70, 1.906 * 70,
              -.62 * 70, -6.88 * 70)
FLEET = (CAR, BUS)


def settings():
    """Emit the branch bodies for Drive from the same fleet as the route cards."""
    lines = []
    for v in FLEET:
        lines += [f'    elseif iRoute == {v.route}',
                  f'        let iOffset := {v.slot}',
                  f'        let fCruise := {v.speed}',
                  f'        let fResponse := {v.response}',
                  f'        let fFloor := {v.floor}',
                  f'        let fFront := ({v.front:.3f})',
                  f'        let fRear := ({v.rear:.3f})',
                  f'        let fRadius := {v.radius * 70:.3f}']
    return '\n'.join(lines)


def springs():
    """Unroll four named hub transforms. No per-frame strings or arrays."""
    lines = []
    for index, v in enumerate(FLEET):
        lines.append(f'    {"elseif" if index else "if"} iRoute == {v.route}')
        for name, x, y in v.hubs():
            # The coach's left front tire is under the driver's platform.
            # Cast from below the platform even when pitching downhill.
            origin = 'fHub - 12' if v == BUS and name == 'FrontL' else 'fHub + 6'
            lines.extend((f'        let fSide := ({x:.3f})',
                          f'        let fArm := ({y:.3f})',
                          '        let fLateral := fArm * fC - fSide * fS',
                          '        let fA := fX + fSide * fC + fArm * fS',
                          '        let fB := fY + fLateral * fLevel + fRadius * fRise',
                          '        let fHub := fZ - fLateral * fRise + fRadius * fLevel',
                          f'        let fRange := GetP2PRayCastRange fA fB ({origin}) fA fB (fHub - 380) 6',
                          '        let fTravel := (fRange - 380) * fLevel + fRadius',
                          '        if abs fTravel > 65',
                          '            let iGaps += 1',
                          '            let fTravel := 0',
                          '        elseif fTravel > 12',
                          '            let fTravel := 12',
                          '        elseif fTravel < -16',
                          '            let fTravel := 0 - 16',
                          '        endif',
                          f'        rCab.SetNifBlockTranslation "{name}" fSide fArm (fRadius + fTravel) 0'))
    return '\n'.join(lines + ['    else', '        return', '    endif'])


def running_gear(kit, vehicle, at, side):
    part = kit.Build()
    r = vehicle.radius
    face = kit.turn('y', side * 90)
    part.turned('rubber', [(0, -.137), (r - .07, -.137), (r, -.104), (r, .104),
                           (r - .07, .137), (0, .137)], way=face, sides=28)
    part.turned('steel', [(0, .137), (.67*r, .137), (.65*r, .155), (.28*r, .155),
                          (.24*r, .196), (0, .196)], way=face)
    for n in range(6):
        angle = n * math.pi / 3
        part.turned('rust', [(0, .154), (.019, .154), (.018, .167), (0, .167)],
                    (0, .4*r*math.cos(angle), .4*r*math.sin(angle)), face, 6)
    return at, part


def instruments(kit, b, vehicle, nodes):
    """A mechanical speedometer, a fuel gauge, a steering wheel and worn switchgear."""
    c = vehicle.eye - .37
    y = .82
    b.box('rubber', (-.41, y, c-.2), (.43, y+.22, c+.14), .068)
    for x, radius, name in ((-.125, .12, 'Speed'), (.157, .079, 'Range')):
        b.turned('steel', [(0, 0), (radius, 0), (radius, .028),
                           (radius-.008, .035), (0, .035)], (x, y, c), kit.turn('x', 90), 32)
        b.turned('rubber', [(0, .035), (radius-.012, .035), (radius-.012, .039), (0, .039)],
                 (x, y, c), kit.turn('x', 90), 32)
        for i in range(21):
            a = math.radians(i * 13 - 130)
            b.rod('letters' if i < 17 or name == 'Range' else 'red',
                  [(x + r*math.sin(a), y-.042, c + r*math.cos(a))
                   for r in (radius * (.61 if i % 5 == 0 else .75), radius * .86)], .003, 6)
        needle = kit.Build()
        needle.rod('yolk', [(0, 0, -.014), (0, 0, radius * .81)], .005, 6)
        nodes[name] = ((x, y-.047, c), needle)
    for i in range(4):
        x = .338 + .061 * i
        b.turned('steel', [(0, 0), (.018, 0), (.018, .04), (0, .04)], (x, y+.04, c-.09), kit.turn('x', 90))
        b.turned(('red', 'yolk', 'rubber', 'letters')[i], [(0, .04), (.023, .04),
                 (.023, .068), (0, .068)], (x, y+.04, c-.09), kit.turn('x', 90))
    centre = (0, .48, c - .138)
    b.rod('steel', [centre, (0, y+.06, c-.21)], .041)
    wheel = kit.Build()
    radius = .274
    rim = [(radius * math.cos(a*math.pi/20), 0, radius * math.sin(a*math.pi/20)) for a in range(40)]
    wheel.rod('leather', rim, .018, 9, closed=True)
    for i in (1, 19, 30):
        wheel.rod('steel', [(0, 0, 0), rim[i]], .012, 7)
    wheel.turned('yolk', [(0, -.03), (.05, -.03), (.05, .025),
                 (.04, .04), (0, .04)], way=kit.turn('x', 90))
    nodes['Steering'] = (centre, wheel)


def coach(kit):
    """Intercity coach used until the original bus donor fits the rig."""
    vehicle = BUS
    b = kit.Build(vehicle.route)
    nodes = {}
    eye = vehicle.eye
    left, right = (-.62, 1.97)
    front, rear = (1.31, -8.82)
    low = .66
    top = eye + .71
    sill = eye - .53
    colour = 'yolk'
    axles = vehicle.front / 70, vehicle.rear / 70
    b.box('tar', (left+.19, rear+.09, .36), (right-.19, front-.05, low), .043)
    b.box(colour, (left, rear, low), (right, front, sill), .093)
    b.box('leather', (left+.035, .71, sill-.03), (right-.035, 1.19, sill+.084), .04)
    b.box('hull', (left, rear+.05, top), (right, .935, top+.103), .064)
    # Two front seats. The driver's view clears the seat back in the coach.
    for x in (0, 1.27):
        b.box('leather', (x-.28, -.41, eye-.83), (x+.28, .09, eye-.68), .052)
        b.box('leather', (x-.28, -.52, eye-.79), (x+.28, -.396, eye-.072), .038)
    for side, x in ((-1, left), (1, right)):
        for tag, y in zip(('Front', 'Rear'), axles):
            hub = vehicle.left if side < 0 else vehicle.right
            nodes[tag + ('L' if side < 0 else 'R')] = running_gear(
                kit, vehicle, (hub / 70, y, vehicle.radius), side)
            b.box('hull', (x-.146, y-.572, vehicle.radius*2+.031),
                  (x+.146, y+.572, vehicle.radius*2+.114), .036)
        b.rod('hull', [(x, .925, sill), (x, .71, top+.018)], .042)
        b.rod('hull', [(x, rear+.1, sill), (x, rear+.1, top)], .047)
        b.rod('hull', [(x+.012*side, rear+.1, sill-.096),
                       (x+.012*side, front-.11, sill-.096)], .023)
        # Scissor arms and rectangular mirrors.
        far = x+.26*side
        b.rod('steel', [(x, .78, sill), (far, .89, eye-.064), (x, .76, eye+.125)], .019)
        b.box('rubber', (far-.103, .81, eye-.157), (far+.103, .905, eye+.15), .03)
        b.box('glass', (far-.089, .802, eye-.133), (far+.089, .818, eye+.125), .009)
        b.turned('steel', [(0, 0), (.146, 0), (.146, .068), (0, .068)],
                 (x-side*.196, front-.03, .997), kit.turn('x', -90))
        b.turned('lamplight', [(0, .068), (.109, .068), (.102, .081), (0, .091)],
                 (x-side*.196, front-.03, .997), kit.turn('x', -90))
        b.box('red', (x-side*.2-.06, rear-.011, 1.07), (x-side*.2+.06, rear+.01, 1.196))
    for y in (front, rear):
        b.box('steel', (left-.05, y-.065, .492), (right+.05, y+.065, .645), .038)
    # The destination visor, a split screen and seven double rows.
    b.box('rubber', (left+.025, .82, top-.222), (right-.025, 1.063, top+.05), .035)
    b.rod('steel', [(.57, 1.18, sill), (.57, .905, top)], .024)
    b.rod('steel', [(.641, .346, sill), (.641, .346, top)], .017)
    for s in (left, right):
        b.rod('steel', [(s*.79, -8.42, top-.142), (s*.79, .1, top-.142)], .025)
        for n in range(1, 8):
            y = -n*1.114
            b.box('hull', (s-.029, y-.04, sill), (s+.029, y+.04, top))
            x = s+.45 if s == left else s-.45
            b.box('awning', (x-.405, y-.37, 1.16), (x+.405, y+.19, 1.27), .04)
            b.box('awning', (x-.405, y-.42, 1.19), (x+.405, y-.286, 1.95), .06)
    # Rubber wiper blades rest just above the dashboard.
    for x in (0, 1.2):
        b.rod('rubber', [(x-.27, 1.115, sill+.078), (x+.024, 1.037, sill+.176),
                         (x+.383, 1.01, sill+.207)], .012, 7)
    for i in range(5):
        x = left+.15+i*.571
        b.box('lamplight', (x-.055, .924, top+.04), (x+.055, .964, top+.089))
    instruments(kit, b, vehicle, nodes)
    return b, nodes
