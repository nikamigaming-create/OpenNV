"""Read-only Fleet 77 survey for an existing private TTW worker.

Call probe(profile, "springvale") or probe(profile, "fairfax") after the
corresponding stretch of road has loaded. No movement, input, saves or captures.
Terrain excludes objects, bridges, actors and navigation. Walk and aim in game
before choosing a site.
"""
from dataclasses import dataclass
import math
from pathlib import Path


@dataclass(frozen=True)
class Shoulder:
    x: int
    y: int
    alternate_x: int
    yaw: int
    sensor: tuple
    road_z: int


# The second x follows the dispatch arrival lane in crosscountry/gates.py.
SITES = {
    "springvale": Shoulder(-8550, -13424, -8058, 90, (-8974, -13056), 12340),
    "fairfax": Shoulder(-10400, -48580, -10910, 270, (-9824, -48960), 13560),
}

TYRES = [(side, 121) for side in (-69, 69)]
TYRES += [(side, forward) for forward in (-153, -231) for side in (-69, -49, 49, 69)]
# Feet, pivot in the truck's own frame and relative view heading.
CONTROLS = (
    ("door", (-175, 14), (-77, 14, 108), 90),
    ("grille", (0, 272), (0, 174, 90), 180),
    ("rear", (0, -376), (0, -278, 92), 0),
)


def apron_gap(centre, sign, point):
    """Distance to the truck's bounds with 80 units for walking."""
    x, y = centre
    front = (point[0] - x) * sign
    side = abs(point[1] - y)
    return math.hypot(max(-370 - front, 0, front - 276), max(0, side - 187))


def measure(site, x, marker, terrain, eyes=117.4):
    sign = 1 if site.yaw == 90 else -1
    centre = (x, site.y)

    def at(side, forward):
        return x + sign * forward, site.y - sign * side

    def height(position):
        z = terrain(*position)
        if not math.isfinite(z) or abs(z - site.road_z) > 1024:
            raise ValueError("Expected loaded Capital terrain near the dispatch road")
        return z

    levels = [height(at(*tyre)) for tyre in TYRES]
    # Fit a level truck halfway between the highest and lowest tyre.
    z = (min(levels) + max(levels)) / 2
    support = max(abs(level - z) for level in levels)
    poses = {}
    for label, stand, pivot, turn in CONTROLS:
        feet = at(*stand)
        floor = height(feet)
        distance = math.dist(stand, pivot[:2])
        pitch = math.degrees(math.atan2(floor + eyes - z - pivot[2], distance))
        poses[label] = (*feet, round(floor, 1), (site.yaw + turn) % 360, round(pitch, 1))

    return {
        "centre": (*centre, round(z, 1)),
        "offset": tuple(round(value - relative, 1) for value, relative in zip((*centre, z), marker)),
        "yaw": site.yaw,
        "tyre_error": round(support, 2),
        "sensor_gap": round(apron_gap(centre, sign, site.sensor), 1),
        "marker_gap": round(apron_gap(centre, sign, marker), 1),
        "feet_yaw_pitch": poses,
    }


def _wire(profile):
    import flat_desktop
    import flat_game
    import wire

    flat_desktop.guard()
    root = wire.WIRE.parent
    expected = root / "organizer" / "profiles" / "ttw"
    if (not root.name.startswith("private-wire-") or wire.WIRE.name != "wire"
            or flat_game.HOME != root / "organizer" or Path(profile) != expected
            or any(not p.is_dir() or p.resolve() != p for p in
                   (expected, wire.WIRE / "in", wire.WIRE / "out"))):
        raise RuntimeError("Use the private TTW worker")
    state = wire.state()
    if not wire.alive() or int(state.get("process", 0)) not in flat_game.games():
        raise RuntimeError("No private game owned by this worker")
    if any(state.get(key) != "0" for key in ("main_menu", "loading", "any_menu")):
        raise RuntimeError("Wait for gameplay")
    return wire


def _query(wire, expression):
    # Do not bake the load order into a reference. Read the live marker
    # transform even when measuring the second location.
    result = wire.script(f'''ref rMarker
ref rWorld
begin function {{}}
let rMarker := GetFormFromMod "Fallout3.esm" "01D4E3"
let rWorld := GetFormFromMod "Fallout3.esm" "07EA1F"
if eval !(IsReference rMarker) || !(IsFormValid rWorld) || player.IsInInterior || MenuMode
    return
endif
if eval (player.GetParentWorldspace) != rWorld || (rMarker.GetParentWorldspace) != rWorld
    return
endif
SetFunctionValue ({expression})
end''', 5)
    value = float(result)
    if not math.isfinite(value):
        raise ValueError("Unexpected wire result")
    return value


def probe(profile, location):
    site = SITES[location]
    wire = _wire(profile)
    position = tuple(_query(wire, "player.GetPos " + axis) for axis in "XY")
    if math.dist(position, (site.x, site.y)) > 3000:
        raise ValueError("Load the nearby Capital exterior before probing")
    marker = tuple(_query(wire, "rMarker.GetPos " + axis) for axis in "XYZ")
    if not 10000 < marker[2] < 15000:
        raise ValueError("Expected a valid Springvale marker")

    def terrain(x, y):
        return _query(wire, f"GetTerrainHeight (0 - {-x}) (0 - {-y})")

    rows = []
    for x in (site.alternate_x, site.x):
        row = measure(site, x, marker, terrain)
        print("Diagnostic", location, row, flush=True)
        rows.append(row)
    return rows
