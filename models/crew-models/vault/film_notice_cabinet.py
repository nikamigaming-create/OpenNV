"""Builds the iron cabinet with the overseer's note: a front of old plate with dials, a mesh with radio valves glowing
behind it, a bulldog clip that holds the note, and the open door of the cabinet at the right.

    blender -b --python film_notice_cabinet.py -- [deliver] [renders [film,left,low]]

It is drawn four times as large as it is. The origin lies in the middle of what is seen; the front looks along +Z in the game.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

TITLE, LARGE = 'film_notice_cabinet', 4.
NOTE = (1.56, 2.07)                                                           # the page, wide and high
PIN, LEAN = np.array([-.60, 1.32]), math.radians(4.5)                         # where the page hangs, and how far askew
BAY = (-1.62, .82, -1.62, -.12)                                               # the opening behind the mesh: left, right, foot, head


def front():
    x0, x1, y0, y1 = BAY
    outline = np.array([(-3.6, -2.2), (1.02, -2.2), (1.02, 1.9), (-3.6, 1.9)])
    hole = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    sheet([outline, hole], -.07, .0, 'iron_brown')
    # The upper plate is screwed on, with its corners pressed.
    pressed((-.52, .92), 2.78, 1.62, ((0, 0), (0, .030), (.014, .044), (.05, .044), (.066, .034)), 'rust_dark', .05)
    for x in (-1.84, .80):
        for y in (.18, .92, 1.66):
            bolt((x, y), .038, .028, 'steel', base=.040)
    chips(60, (-1.90, .12), (.86, 1.72), .0345, 'steel_rusty', .05, True, 3)
    chips(26, (-1.8, .2), (.8, 1.6), .0345, 'steel_rusty', .035, False, 4)
    # A maker's plate, half hidden by the page.
    pressed((-1.02, 1.42), 1.36, .30, ((0, .034), (.006, .052), (.03, .052), (.036, .046)), 'brass_dark', .03)
    lettering('FIELD SET 13', (-1.02, 1.35), .13, .047, 'ad_black', middle=True, thick=.008)
    for x in (-1.64, -.40):
        rivets([(x, 1.42)], .016, 'brass', .050)


def dials():
    """Two dials at the left, a louvre and a switch at the right."""
    for y in (.98, .42):
        turned_shaft((-1.52, y), [(.21, .034), (.21, .062), (.195, .072), (.17, .072), (.165, .060), (.0, .060)], 36, 'steel_dark', crease=30)
        turned_shaft((-1.52, y), [(.115, .060), (.112, .16), (.098, .185), (.05, .19), (.0, .19)], 26, 'gun_plastic', crease=30)
        for k in range(26):
            a = 2 * math.pi * k / 26
            box((-1.52 + .115 * math.cos(a), y + .115 * math.sin(a), .115), (.006, .006, .045), 'gun_plastic', turned(z=math.degrees(a)), .001)
        a = math.radians(118 if y > .7 else 64)
        box((-1.52 + .055 * math.cos(a), y + .055 * math.sin(a), .191), (.040, .007, .003), 'ad_cream', turned(z=math.degrees(a)), .001)
        for k in range(11):
            a = math.radians(-40 + 26 * k)
            box((-1.52 + .182 * math.cos(a), y + .182 * math.sin(a), .0725), (.011, .0035, .001), 'ad_cream', turned(z=math.degrees(a)), .0005)
    outer, inner = rounded(.44, .62, .04, 3, (.52, 1.34)), rounded(.34, .50, .025, 3, (.52, 1.34))
    sheet([outer, inner], .036, .075, 'steel_dark')
    box((.52, 1.34, .030), (.18, .26, .004), 'ad_black', chamfer=.001)
    for k in range(6):
        box((.52 - .145 + .058 * k, 1.34, .056), (.004, .25, .018), 'steel_dark', turned(y=28), .001)
    for q in rounded(.39, .57, .03, 1, (.52, 1.34)):
        bolt(q, .015, .010, 'steel', base=.074)
    pressed((.52, .58), .44, .62, ((0, .034), (.0, .070), (.014, .084)), 'steel_dark', .04)
    turned_shaft((.52, .70), [(.075, .083), (.075, .097), (.055, .102), (.055, .098)], 20, 'steel')
    with On((.52, .70, .098), (1, 0, 0), (0, math.cos(.5), math.sin(.5))):
        turned_shaft((0, 0), [(.022, -.01), (.020, .10), (.030, .15), (.026, .185), (.0, .195)], 14, 'gun_chrome')
    lettering('POWER', (.52, .42), .085, .084, 'yellow_faded', middle=True)
    turned_shaft((.68, .84), [(.024, .083), (.022, .10), (.010, .112), (.0, .114)], 12, 'glove_red')


def bay():
    """What glows behind the mesh."""
    x0, x1, y0, y1 = BAY
    deep = -.95
    box(((x0 + x1) / 2, (y0 + y1) / 2, deep - .03), ((x1 - x0) / 2 + .1, (y1 - y0) / 2 + .1, .03), 'rust_dark', chamfer=.004)
    for x in (x0 - .03, x1 + .03):
        box((x, (y0 + y1) / 2, deep / 2 - .04), (.03, (y1 - y0) / 2 + .1, -deep / 2 - .03), 'steel_dark', chamfer=.004)
    for y in (y0 - .03, y1 + .03):
        box(((x0 + x1) / 2, y, deep / 2 - .04), ((x1 - x0) / 2 + .1, .03, -deep / 2 - .03), 'steel_dark', chamfer=.004)
    shelf = y0 + .16
    box(((x0 + x1) / 2, shelf - .03, deep / 2), ((x1 - x0) / 2, .03, -deep / 2 - .06), 'gun_tan', chamfer=.006)
    for x, z, r, tall in ((-1.12, -.42, .175, .98), (-.62, -.60, .15, .82), (-.12, -.40, .19, 1.08), (.42, -.56, .15, .84)):
        bulb((x, shelf, z), r, tall)
    for x, m in ((-1.42, 'gun_copper'), (.68, 'gun_drum')):
        with On((x, shelf, -.50), (1, 0, 0), (0, 0, -1)):
            turned_shaft((0, 0), [(.11, 0), (.11, .50), (.095, .52), (.0, .52)], 20, m, crease=30)
    for a, b, m in (((-1.42, -.55), (-.62, .10), 'glove_red'), ((-.12, -.35), (.68, -.42), 'yellow_faded'), ((-1.12, -.30), (.42, -.18), 'rubber')):
        t = np.linspace(0, 1, 16)
        tube(np.c_[a[0] + (b[0] - a[0]) * t, a[1] - .60 + (b[1] - a[1]) * t - .16 * np.sin(np.pi * t), np.full(16, -.80)], .018, m, 6)


def mesh_wire():
    """Expanded metal in a frame: strands that swing toward each other and touch."""
    x0, x1, y0, y1 = BAY
    wide, high = .215, .37
    rows = int((y1 - y0) / (high / 2)) + 2
    for c in range(int((x1 - x0) / wide) + 2):
        for s in (-1, 1):
            swings = [s * (1 if r % 2 else -1) for r in range(rows)]
            strand = [(np.clip(x0 + c * wide + swing * wide / 4 * .94, x0, x1), min(y0 + r * high / 2, y1), .012 + .010 * s) for r, swing in enumerate(swings)]
            tube(np.array(strand), .0155, 'steel_dark', 5)
    for a, b in (((x0 - .05, y0), (x0 - .05, y1)), ((x1 + .05, y0), (x1 + .05, y1)), ((x0 - .1, y1 + .02), (x1 + .1, y1 + .02))):
        half = (abs(b[0] - a[0]) / 2 + .045, abs(b[1] - a[1]) / 2 + .03, .022)
        box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, .024), half, 'steel', chamfer=.008)
    for x in (x0 - .05, x1 + .05):
        for y in (y1 + .02, y1 - .72):
            bolt((x, y), .036, .030, 'gun_bright', base=.044)


def side():
    """The cabinet's edge with its hinge pipe, and the open door that stands out toward the viewer."""
    for r, (a, b) in ((.105, (-2.2, .16)), (.105, (.24, 1.9))):
        with On((1.34, 0, .16), (1, 0, 0), (0, 0, -1)):
            turned_shaft((0, 0), [(r, a), (r, a + .02), (r, b - .02), (r * .9, b)], 22, 'tin', crease=40)
    box((1.18, -.15, .02), (.16, 2.05, .035), 'iron_brown', chamfer=.01)
    for y in (-1.5, -.5, .95, 1.6):
        bolt((1.15, y), .035, .026, 'steel', base=.055)
    skin([[(1.44, y, .16), (1.62, y, .30), (2.05, y, .62), (2.70, y, .95), (3.6, y, 1.15)] for y in (-2.3, -.9, .5, 1.45)], 'steel_dark', toward=(1.5, 0, 60), around=False, crease=60)


def page():
    """The note under its clip: a little askew, its foot curling away from the mesh."""
    wide, high = NOTE
    rows = []
    for v in np.linspace(0, 1, 34):
        row = []
        for u in np.linspace(-.5, .5, 26):
            curl = .30 * np.clip(v - .72, 0, 1) ** 1.6 * (1 + 1.6 * np.clip(u + .1, 0, 1))
            lift = .105 + .10 * v ** 2 + curl + .018 * math.sin(u * 7 + v * 4) * v + .05 * (abs(u) * 2) ** 3 * v
            x, y = u * wide, -v * high
            row.append((PIN[0] + x * math.cos(LEAN) - y * math.sin(LEAN), PIN[1] + x * math.sin(LEAN) + y * math.cos(LEAN), lift))
        rows.append(row)
    cloth_like(rows, .004, 'note', 'card')


def lay_note():
    """The page's own corners run along its lean, so the picture is laid by its own rows rather than by height."""
    mesh = bpy.data.objects['note'].data
    slot, chart = [m.name for m in mesh.materials].index('note'), mesh.uv_layers.active.data
    for face in mesh.polygons:
        if face.material_index != slot:
            continue
        for corner in face.loop_indices:
            p = np.array(mesh.vertices[mesh.loops[corner].vertex_index].co) * LARGE
            x, y = p[0] - PIN[0], p[2] - PIN[1]
            along, down = x * math.cos(LEAN) + y * math.sin(LEAN), x * math.sin(LEAN) - y * math.cos(LEAN)
            chart[corner].uv = (along / NOTE[0] + .5, 1 - down / NOTE[1])


def clip():
    with On((*(PIN - (0, .02)), .10), (math.cos(LEAN), math.sin(LEAN), 0), (-math.sin(LEAN), math.cos(LEAN), 0)):
        for z in (.03, -.03):
            loft([np.array([(x, .17, z * .3), (x, .13, z * 2.6), (x, .0, z * 1.5), (x, -.05, z * .9), (x, -.05, z * .5), (x, .0, z * 1.1), (x, .13, z * 2.2), (x, .16, z * .1)]) for x in (-.26, .26)], 'gun_chrome', crease=40)
        with On((-.27, .155, 0), (0, 1, 0), (0, 0, 1)):
            turned_shaft((0, 0), [(.05, 0), (.05, .54)], 16, 'gun_chrome')
        for s in (-1, 1):
            tube([(s * .10, .13, .055), (s * .12, .22, .10), (s * .085, .34, .12), (0, .38, .125)], .013, 'gun_steel', 7)


def rusted(corners, n, kind, shade, worn, light):
    """Rust creeps out from under the plates and runs down; hands have rubbed the edges."""
    run = np.clip(ruinkit.noise3(corners * (1, 1, .16) + 30, .16) * 1.6 - .1, 0, 1)
    cloud = np.clip(ruinkit.noise3(corners + 7, .5) * 1.5, 0, 1)
    return shade * (1 - .35 * run) * (1 - .30 * cloud), worn + .35 * np.clip(ruinkit.noise3(corners + 60, .22) * 1.5 - .3, 0, 1)


def main():
    begin()
    with On((0, 0, 50.), (1, 0, 0), (0, 0, 1)):
        front()
        dials()
        bay()
        mesh_wire()
        side()
        clip()
    keep('cabinet', (0, 0, 50))
    with On((0, 0, 50.), (1, 0, 0), (0, 0, 1)):
        page()
    keep('note', (0, 0, 50))
    finish(TITLE, .9, [(0, -6, 50), (-2, -5, 51), (2, -5, 49)], ((-1.6, 1.2), (-.2, .2), (48.9, 51.5)), .012, rusted, 1 / LARGE, (0, 0, 50))
    lay_note()
    deliver(TITLE)
    show_picture('note', 'overseer_note.png')
    CLEAR_GLASS['valve_glass'] = .16
    GLOWS['valve_glow'] = ((1., .36, .07), 9.)
    lights = [((-.55, .55, .75), 26, (1, .90, .74), .05), ((-.28, -.24, -.10), 1.6, (1, .45, .12), .04), ((-.03, -.24, -.08), 1.6, (1, .45, .12), .04), ((.8, .1, .5), 5, (.6, .75, 1), .1)]
    photograph(TITLE, {'film': ((.02, .0, 1.12), (-.02, .0, 0), 40, HD), 'left': ((-.45, .1, .7), (-.1, 0, 0), 40, HD), 'low': ((.0, -.32, .45), (-.1, -.2, 0), 40, HD)}, lights, (.16, .18, .2), .15)


main()
