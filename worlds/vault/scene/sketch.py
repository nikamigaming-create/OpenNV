"""Draws the scene as stick people from its own camera: python sketch.py <file.jpg> <moment> ..."""
import sys
import numpy as np
from PIL import Image, ImageDraw
import house
from keys import matrix, unit

WIDE, TALL = 640, 360
COLOURS = {'Odile': (235, 170, 190), 'First': (150, 160, 120), 'Second': (120, 150, 185), 'Third': (190, 150, 100)}
BONES = [(b'Pelvis', b'Spine2', 13), (b'Spine2', b'Neck', 12), (b'Neck', b'Head', 5)] + [(f'{s} {a}'.encode(), f'{s} {b}'.encode(), w) for s in 'LR' for a, b, w in
         (('UpperArm', 'Forearm', 4.4), ('Forearm', 'Hand', 3.4), ('Hand', 'Finger21', 3), ('Thigh', 'Calf', 7), ('Calf', 'Foot', 5), ('Foot', 'Toe0', 4))]
BALLS = {'White': (250, 250, 240), '4': (120, 60, 170), '5': (240, 120, 30), '6': (30, 130, 60)}

def drawn(t):
    eyes, seen, wide = house.camera(t)
    ahead = unit(seen - eyes)
    right = unit(np.cross(ahead, (0, 0, 1)))
    up, zoom = np.cross(right, ahead), WIDE / 2 / np.tan(np.radians(wide) / 2)
    def flat(p):
        d = np.asarray(p) - eyes
        far = d @ ahead
        return (WIDE / 2 + d @ right / far * zoom, TALL / 2 - d @ up / far * zoom, far) if far > 4 else None
    marks = []
    def stick(a, b, thick, colour, steps=8):
        for s in np.linspace(0, 1, steps + 1)[:-1]:
            p, q = flat(a + (b - a) * s), flat(a + (b - a) * (s + 1 / steps))
            if p and q: marks.append((p[2], 'line', p, q, max(1, thick * zoom / p[2]), colour))
    def dot(p, size, colour):
        p = flat(p)
        if p: marks.append((p[2] - size, 'dot', p, None, size * zoom / p[2], colour))
    for name, person in house.PEOPLE.items():
        where, whole = person(t)
        world = {b: where.room(at) for b, (_, at) in house.body.world(whole).items() if b}
        for a, b, w in BONES: stick(world[b'Bip01 ' + a], world[b'Bip01 ' + b], w, COLOURS[name])
        turn = where.m @ house.body.world(whole)[b'Bip01 Head'][0]
        head = world[b'Bip01 Head'] + turn[:, 0] * 5 + turn[:, 1] * 2
        dot(head, 8, COLOURS[name]); dot(head + turn[:, 1] * 8, 2, (90, 30, 30))
    got = house.things(t)
    for name, colour in BALLS.items(): dot(got[name][0], 3.5, colour)
    place, turn = got['Cue']; m = matrix(turn)
    stick(place - m[:, 1] * 51, place + m[:, 1] * 52, 2, (225, 190, 110), 14)
    place, turn = got['Cup']; m = matrix(turn); stick(place, place + m[:, 2] * 8.2, 7.2, (250, 250, 250), 2)
    place, turn = got['Gun']; m = matrix(turn); stick(place, place + m[:, 1] * 14, 2.5, (230, 230, 90), 2)
    place, turn = got['Hat']; dot(place, 9, (90, 60, 40)); dot(got['Tooth'][0], 1.5, (255, 255, 255)); dot(got['Lamp'][0], 12, (255, 240, 160)); stick(house.HOOK, got['Lamp'][0], .6, (90, 90, 90))
    if 'Bullet' in got: dot(got['Bullet'][0], 1.6, (255, 90, 40)); stick(house.MUZZLE, got['Bullet'][0], .5, (170, 70, 40))
    for y in np.linspace(-58, 58, 24): stick(np.array([-113, y, 55.]), np.array([113, y, 55.]), 5.2, (20, 84, 60), 14)
    for a, b in (((-128, -71), (128, -71)), ((-128, 71), (128, 71)), ((-128, -71), (-128, 71)), ((128, -71), (128, 71))): stick(np.array([*a, 57.]), np.array([*b, 57.]), 7, (96, 58, 34), 14)
    picture = Image.new('RGB', (WIDE, TALL), (22, 22, 28)); pen = ImageDraw.Draw(picture)
    for _, kind, p, q, size, colour in sorted(marks, key=lambda m: -m[0]):
        if kind == 'line':
            pen.line((*p[:2], *q[:2]), colour, max(1, round(size)))
            if size > 3: pen.ellipse((p[0] - size / 2, p[1] - size / 2, p[0] + size / 2, p[1] + size / 2), colour)
        else: pen.ellipse((p[0] - size, p[1] - size, p[0] + size, p[1] + size), colour, (20, 20, 20))
    pen.text((6, 4), f'{t:.2f}', (255, 255, 255))
    return picture

if __name__ == '__main__':
    moments = [float(m) for m in sys.argv[2:]]
    across = 3
    sheet = Image.new('RGB', (WIDE * across, TALL * -(-len(moments) // across)))
    for k, t in enumerate(moments): sheet.paste(drawn(t), (k % across * WIDE, k // across * TALL))
    sheet.save(sys.argv[1], quality=85)
