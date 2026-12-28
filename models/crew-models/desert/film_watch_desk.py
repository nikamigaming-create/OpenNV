"""Where somebody sits who watches the vault's water: a small steel desk, two screens that lean toward the chair, and the chair.

    blender -b -P film_watch_desk.py [-- look]

Two things, each at its own origin on the floor. The desk's front looks along -Y; the chair is sat on looking along +Y, the pelvis over its origin.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from housings import *

NAME = 'film_watch_desk'
green, dark, black = enamel('desk_green', srgb('46524a'), 1.), enamel('desk_dark', srgb('2a2d2a'), 1.1), plain('desk_black', (srgb('1b1a18'), srgb('0c0b0a')), .45, grain=90, relief=.0002, wear=.5)
chrome, paper, hide = metal('desk_chrome', srgb('8f8b80'), srgb('4a3a26'), .34, .5, .6), plain('desk_paper', (srgb('b3a988'), srgb('7d7050')), .9, relief=.0002), leather('chair_hide', srgb('5b3a22'), srgb('20120a'), srgb('8c6440'))
r = np.random.default_rng(5)


def box(size, mat, at, edge=.006, turn=None):
    p = rboxed(size, mat, edge); return p.move(np.array(at, float), turn if turn is not None else np.eye(3))


def screen(at, tilt, wide, high, deep):
    """A housing with a sunken glass. It leans back by its tilt; the glass comes back as a part of its own."""
    T = turned(x=tilt); at = np.array(at, float); put = lambda p, q=(0, 0, 0): p.move(at + T @ np.array(q, float), T); rim = .034; out = [put(box((wide, deep, high), green, (0, deep / 2 + .012, 0), .016))]
    for s in (-1, 1): out.append(put(box((rim, .05, high + .004), green, (s * (wide / 2 - rim / 2), 0, 0), .010))); out.append(put(box((wide - .004, .05, rim), green, (0, 0, s * (high / 2 - rim / 2)), .010)))
    out.append(put(box((wide * .7, deep * .7, high * .7), dark, (0, deep + .03, 0), .03)))
    for k in range(7): out.append(put(box((wide * .55, .006, .010), dark, (0, deep * .9, high * .2 - k * .022), .002)))
    for k in range(3): out.append(put(lathe([(.009, 0), (.009, .010), (.006, .013), (.001, .013)], 12, black).move((0, 0, 0), turned(x=90)), (wide / 2 - .05 - k * .03, -.024, -high / 2 + rim / 2)))
    a, b = wide / 2 - rim + .002, high / 2 - rim + .002; n = 9; u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n)); u, v = u.ravel(), v.ravel(); q = np.stack([u * a, .012 * (u * u + v * v) / 2 - .010, v * b], 1); return out, (at + q @ T.T, np.stack([(u + 1) / 2, 1 - (v + 1) / 2], 1), n)


def desk():
    out = [box((1.20, .60, .035), dark, (0, .30, .725), .008), box((1.16, .03, .11), green, (0, .025, .66), .006), box((.36, .54, .60), green, (.40, .31, .40), .010), box((.05, .54, .70), green, (-.55, .31, .36), .008), box((1.05, .02, .42), green, (-.05, .57, .48), .004)]
    for k in range(3): out.append(box((.31, .016, .17), green, (.40, .036, .60 - .19 * k), .006)); out.append(tube(smooth_path([(.33, .028, .60 - .19 * k), (.34, .002, .60 - .19 * k), (.46, .002, .60 - .19 * k), (.47, .028, .60 - .19 * k)], 14), .0055, 7, chrome))
    # A sloping board of keys and lamps before the screens.
    T = turned(x=14); at = np.array([-.10, .16, .762]); out.append(box((.62, .21, .035), green, at, .008, T))
    for i in range(12):
        for j in range(4): out.append(box((.030, .030, .014), black if r.random() > .12 else paper, at + T @ np.array([-.265 + .041 * i, -.070 + .040 * j, .024]), .004, T))
    for j in range(4): out.append(lathe([(.010, 0), (.010, .014), (.007, .018), (.001, .018)], 12, chrome).move(at + T @ np.array([.265, -.070 + .040 * j, .017]), T))
    low, glass_low = screen((-.10, .33, .965), -16, .46, .36, .20); high, glass_high = screen((-.10, .40, 1.50), 14, .46, .36, .18)
    # The upper screen hangs on a post with an arm.
    out += low + high + [tube(np.array([(.27, .50, .74), (.27, .50, 1.78)]), .022, 14, chrome), lathe([(.06, 0), (.06, .012), (.028, .020), (.024, .04)], 18, dark).move((.27, .50, .742)), tube(smooth_path([(.27, .50, 1.55), (.16, .56, 1.56), (0, .58, 1.54), (-.08, .56, 1.52)], 12), .020, 10, chrome), box((.07, .07, .07), dark, (.27, .50, 1.55), .010)]
    for s in (-1, 1): out.append(tube(smooth_path([(-.10 + .1 * s, .58, 1.45), (-.05 + .14 * s, .60, 1.2), (.05 + .1 * s, .58, .95), (.1 + .06 * s, .585, .2)], 20), .007, 6, black))
    for k in range(6): out.append(box((.20, .28, .0014), paper, (.42 + r.uniform(-.012, .012), .20 + r.uniform(-.012, .012), .7435 + .0015 * k), .0004, turned(z=r.uniform(-9, 9))))
    out.append(lathe([(.001, .001), (.036, 0), (.040, .004), (.041, .088), (.043, .092), (.040, .093), (.0375, .088), (.036, .010), (.001, .008)], 24, enamel('desk_mug', srgb('a8a08a'), .6)).move((.52, .44, .744))); return out, glass_low, glass_high


def chair():
    seat = lambda q: block(q, (0, .02, .415), (.215, .205, .022), .030, turned(x=2)) + .010 * np.exp(-(q[:, 0] ** 2 + (q[:, 1] - .02) ** 2) / .02) * (q[:, 2] > .4); back = lambda q: block(q - np.stack([0 * q[:, 0], .40 * q[:, 0] ** 2, 0 * q[:, 0]], 1), (0, -.235, .735), (.190, .018, .135), .026, turned(x=-8))
    out = [sculpt(seat, (-.27, -.24, .37), (.27, .28, .47), .006, 900, hide), sculpt(back, (-.25, -.33, .56), (.25, -.10, .91), .006, 900, hide), box((.26, .24, .02), dark, (0, .01, .382), .006)]
    for s in (-1, 1): out.append(tube(smooth_path([(.05 * s, -.02, .372), (.055 * s, -.20, .372), (.06 * s, -.275, .42), (.06 * s, -.285, .60), (.06 * s, -.262, .74)], 20), .011, 8, chrome))
    out.append(lathe([(.030, .07), (.030, .25), (.022, .26), (.020, .375)], 16, chrome)); out.append(lathe([(.05, .05), (.055, .065), (.05, .10), (.032, .115)], 18, dark))
    for k in range(5):
        a = k / 5 * 2 * math.pi + .3; d = np.array([math.cos(a), math.sin(a), 0]); out.append(tube(smooth_path([d * .03 + (0, 0, .085), d * .16 + (0, 0, .080), d * .275 + (0, 0, .055)], 8), [.017, .016, .0155, .015, .0145, .014, .013, .012], 8, dark, flat=.8)); out.append(lathe([(.001, -.012), (.022, -.011), (.026, 0), (.022, .011), (.001, .012)], 14, black).move(d * .275 + (0, 0, .027), turned(y=90) if k % 2 else turned(x=90)))
    return out


def glass(name, sheet):
    v, uv, n = sheet; m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.75, .82, .85, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .1; f = grid_faces(n, n); e = np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]]); return solid(name, v, f if e[1] < 0 else f[:, ::-1], uv, m)


if not ARGS or ARGS[0] != 'look':
    keep = bpy.context.scene; parts, low, high = desk(); d, c = together('desk', parts), together('chair', chair())
    for o, name in ((d, 'watch_desk'), (c, 'watch_chair')): unwrap(o, 62, .004); bake(o, name, 1024 if o is c else 2048)
    export(NAME, [d, c, glass('screen_low', low), glass('screen_high', high)], 88)


def apart(): next(o for o in bpy.data.objects if o.name == 'chair').location = (-.10, -.42, 0)


look(NAME, {'front': ((0, .1, .85), (-1.3, -2.4, 1.6), 42, (1200, 1000)), 'side': ((0, 0, .85), (-2.7, .1, 1.3), 46, (1200, 1000))}, [('AREA', (-2, -2, 3), (0, 0, .8), 130, (1, .95, .88), 1.), ('AREA', (2.5, 1.5, 2.6), (0, 0, .9), 60, (.8, .9, 1), 1.)], power=1.2, samples=32, adapt=apart)
