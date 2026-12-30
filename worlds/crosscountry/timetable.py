"""Route cards and running times from the actual station coordinates and controls.

Distance here means distance along the travel axis, as used by the throttle.
It is independent of which side of the highway the player steers on.
"""
from dataclasses import asdict, dataclass
import json
import math

METRES = .0142875


@dataclass(frozen=True)
class Service:
    number: int
    mode: str
    vehicle: str
    speed: int
    response: float
    origin: int
    end: int
    stations: tuple

    def __post_init__(self):
        if self.speed <= 0 or self.response <= 0 or self.origin <= self.end:
            raise ValueError('Invalid cruising profile')
        points = [y for label, y in self.stations]
        if (not points or points[0] != self.origin or points[-1] != self.end
                or any(b >= a for a, b in zip(points, points[1:]))):
            raise ValueError('Unknown, duplicate or out-of-order stops')

    def seconds(self, y, velocity=0):
        """Continuous solution of dv/dt = response * (cruise - v)."""
        if not self.end <= y <= self.origin or not 0 <= velocity <= self.speed:
            raise ValueError('Position or speed outside the service')
        distance = y - self.end
        delay = (1 - velocity / self.speed) / self.response
        lo, hi = distance / self.speed, distance / self.speed + delay
        for _ in range(44):
            mid = (lo + hi) / 2
            if mid - delay * (1 - math.exp(-self.response * mid)) < distance / self.speed:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def card(self):
        result = asdict(self)
        result['stations'] = []
        for name, y in self.stations:
            passed = self.origin - y
            result['stations'].append(dict(name=name, y=y, metres=round(passed * METRES, 2),
                                           seconds=round(self.seconds(self.end + passed), 2)))
        return result


def services(info):
    stations = [(s['name'], min(info['west'], s['west'])) for s in info['sections']]
    stations.append(('Capital terminal', info['east']))
    yield Service(1, 'LAND', 'Fleet 77', 1850, .42, info['west'], info['east'], tuple(stations))


def display(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    return f'{minutes}m {seconds:02d}s'


def generate(folder, info):
    """Return the dispatch card, reading the modded game clock rate at display time."""
    routes = list(services(info))
    (folder / 'routes.json').write_text(json.dumps([r.card() for r in routes], indent=2) + '\n',
                                        encoding='utf8')
    lines = ['int iRoute', 'int iHours', 'int iMinutes', 'float fMinutes', 'ref rPick',
             'begin function {iRoute}', '    let rPick := CompileScript "FCHighway/Pick.txt"',
             '    if eval !(IsFormValid rPick)', '        return', '    endif',
             '    player.AuxVarSetFlt "*FCHighwayCard" iRoute']
    for n, r in enumerate(routes):
        sec = r.seconds(r.origin)
        km = (r.origin - r.end) * METRES / 1000
        notice = (f'{r.mode}    /    {r.vehicle}%r{r.stations[0][0]} to {r.stations[-1][0]}%r'
                  f'{km:.2f} km    /    {display(sec)} at the controls%r'
                  'About %.0fh %.0fm on your clock at full throttle.')
        lines += [f'    {"elseif" if n else "if"} iRoute == {r.number}',
                  f'        let fMinutes := {sec / 60:.8f} * (GetGlobalValue TimeScale) + 0.5',
                  '        let iHours := Floor (fMinutes / 60)',
                  '        let iMinutes := Floor (fMinutes - 60 * iHours)',
                  f'        MessageBoxExAlt rPick "{notice}|Board {r.vehicle}|Stops and times|Back" iHours iMinutes']
    return '\n'.join([*lines, '    endif', 'end'])


def stops(info):
    routes = list(services(info))
    lines = ['int iRoute', 'ref rPick', 'begin function {iRoute}',
             '    let rPick := CompileScript "FCHighway/Pick.txt"',
             '    player.AuxVarSetFlt "*FCHighwayCard" (100 + iRoute)']
    for n, r in enumerate(routes):
        entries = r.card()['stations'][1:]
        lines += [f'    {"elseif" if n else "if"} iRoute == {r.number}']
        labels = [f'{row["name"]}   {display(row["seconds"])}' for row in entries]
        lines += ['        MessageBoxExAlt rPick "From departure, full throttle%r' +
                  '%r'.join(labels) + '|Return to route"']
    return '\n'.join([*lines, '    endif', 'end'])
