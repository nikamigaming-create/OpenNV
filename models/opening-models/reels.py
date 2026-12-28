"""The cartoon films for the two screens.   python reels.py [names]"""
import sys

from ink import *                                                             # noqa: F401,F403

CREAM, RED, TEAL, GOLD, SKY, NAVY, BROWN, SAND, GREEN, SKIN = 'efe3c4', 'c5432f', '2f7f7b', 'e0a63a', '9fc6c4', '24405a', '6d4a30', 'd3b98a', '7d9a52', 'edc49c'
STEEL, STEEL2 = 'a9b3ae', '78857f'
MADE = []


def done(s, name, frame, grey=False):
    s.place()
    MADE.append(s.finish(name, frame, grey))


def limb(s, points, wide, colour, rim=5.):
    q = spline(points)
    s.line(q, wide + 2 * rim, INK, swell=0, taper=False)
    s.line(q, wide, colour, swell=0, taper=False)


def cloud_(s, x, y, size, colour=CREAM, wide=5.):
    q = [(-1.5, .25), (-1.45, -.2), (-1., -.35), (-.75, -.85), (-.1, -1.), (.4, -.75), (.95, -.75), (1.25, -.25), (1.6, .0), (1.5, .35), (.8, .42), (-.6, .42)]
    s.shape(np.array(q) * size + (x, y), colour, wide, True)


def cog(s, x, y, r, teeth, angle, colour, hub=GOLD, wide=5.):
    q = []
    for i in range(teeth):
        a = 2 * math.pi * i / teeth + math.radians(angle)
        w = 2 * math.pi / teeth
        for k, rr in ((-.30, r * .84), (-.20, r), (.20, r), (.30, r * .84)):
            q.append((x + rr * math.cos(a + k * w), y + rr * math.sin(a + k * w)))
    s.shape(q, colour, wide)
    s.shape(round_(x, y, r * .56), hub, wide * .8)
    s.dots(round_(x, y, r * .56), fade=((x, y - r * .3), (x + r * .3, y + r * .55)), dark=.4)
    for i in range(3):
        a = math.radians(angle + 120 * i)
        s.fill(round_(x + r * .32 * math.cos(a), y + r * .32 * math.sin(a), r * .11), INK)
    s.fill(round_(x, y, r * .10), INK)


# --- the one who explains things: a freckled child with a cap, a neckerchief and one brace that will not stay up ------------

def hand(s, x, y, angle=0., open_=True, size=1.):
    m = s.move.copy(), s.angle, s.size
    p = s.at([(x, y)])[0]
    s.place(*p, m[1] + angle, m[2] * size)
    for a, l in (((-32, 30), (-8, 35), (17, 32)) if open_ else ()):
        limb(s, [(0, 0), (l * math.sin(math.radians(a)), -l * math.cos(math.radians(a)))], 11, SKIN, 4)
    limb(s, [(4, 4), (22, -8)], 11, SKIN, 4)
    s.shape(round_(0, 0, 17, 18), SKIN, 4.5)
    if open_:
        s.fill(round_(-1, -8, 12, 9), SKIN)
    s.move, s.angle, s.size = m


def dot(s, x, y, size=1., left=((-44, -112), (-88, -70), (-96, -10)), right=((44, -112), (88, -70), (96, -10)), hands=((180, True), (180, True)), face='smile', tilt=0., goggles='up', legs=0., look=(5, 0), soot=False, back_arm='left'):
    s.place(x, y, tilt, size)
    shirt, blue = 'f0dfb6', '3f6e8c'
    for i, side in enumerate((-1, 1)):                                        # legs, rolled up, and boots
        step = legs * side
        foot = (side * 30 + step, 128 - abs(step) * .25)
        limb(s, [(side * 20, -4), (side * 26 + step * .5, 60), (foot[0], 104 - abs(step) * .2)], 25, blue)
        s.place(*s.at([foot])[0], tilt, size)
        s.shape([(-15, -26), (15, -26), (17, -6), (42 if side > 0 else 14, 4), (44 if side > 0 else 14, 17), (-14 if side > 0 else -44, 17), (-14 if side > 0 else -42, 4), (-17, -6)], BROWN, 5)
        s.line([(-13, -16), (13, -16)], 4, 'c9a36a')
        s.place(x, y, tilt, size)
    arms = {'left': (left, hands[0], shirt), 'right': (right, hands[1], shirt)}

    def arm(which):
        q, (a, o), c = arms[which]
        limb(s, q[:3], 22, c)
        hand(s, *q[2], a, o)
    arm(back_arm)
    s.shape([(-46, -118), (-30, -134), (30, -134), (46, -118), (44, -20), (40, 8), (-40, 8), (-44, -20)], shirt, 5, True)
    s.shape([(-38, -74), (38, -74), (44, -10), (42, 14), (0, 20), (-42, 14), (-44, -10)], blue, 5)
    s.dots([(-38, -74), (38, -74), (44, -10), (42, 14), (0, 20), (-42, 14), (-44, -10)], fade=((-10, -40), (50, 10)), dark=.45)
    s.shape(block(-17, -56, 17, -26, 5), blue, 4)
    limb(s, [(-32, -72), (-26, -104), (-18, -130)], 9, blue, 4)
    limb(s, [(32, -72), (56, -52), (50, -22)], 9, blue, 4)                       # the brace that has slipped
    s.shape(round_(-31, -70, 6), GOLD, 3)
    s.shape(round_(31, -70, 6), GOLD, 3)
    s.shape([(-36, -140), (0, -128), (36, -140), (30, -120), (8, -112), (16, -88), (-2, -100), (-16, -84), (-10, -112), (-30, -120)], RED, 5)
    for q in ((-22, -126), (20, -127), (0, -118), (8, -100)):
        s.fill(round_(*q, 3.4), CREAM)
    s.shape(round_(-76, -206, 15, 19), SKIN, 5)                               # head
    s.shape(round_(76, -206, 15, 19), SKIN, 5)
    head = spline([(-74, -216), (-64, -262), (0, -286), (64, -262), (74, -216), (66, -172), (30, -142), (-30, -142), (-66, -172)], True)
    s.shape(head, SKIN if not soot else 'a08a74', 5.5)
    s.dots(head, 'b8683f', fade=((20, -210), (80, -160)), dark=.38)
    hair = 'a5482a'
    for q in ([(-76, -232), (-86, -204), (-70, -196), (-74, -178), (-58, -200), (-56, -240)], [(76, -232), (86, -204), (70, -196), (74, -178), (58, -200), (56, -240)], [(-60, -246), (-36, -234), (-28, -250), (-8, -232), (2, -252), (22, -233), (30, -252), (52, -236), (62, -248), (0, -270)]):
        s.shape(q, hair, 4.5)
    cap = spline([(-82, -238), (-78, -290), (-20, -318), (44, -306), (84, -262), (80, -236), (0, -252)], True)
    s.shape(cap, TEAL, 5.5)
    s.dots(cap, fade=((0, -290), (84, -236)), dark=.45)
    s.shape(spline([(-20, -252), (34, -262), (96, -240), (122, -218), (84, -224), (20, -236)], True), TEAL, 5.5)
    s.shape(round_(-14, -317, 9, 7), GOLD, 4)
    ex, ey = look
    if goggles == 'on' or goggles == 'burnt':
        s.line([(-74, -212), (74, -212)], 13, BROWN, swell=0, taper=False)
        for side in (-1, 1):
            s.shape(round_(side * 28 + 4, -208, 25), STEEL, 5)
            s.shape(round_(side * 28 + 4, -208, 17), '26343a', 4)
            s.fill(turn(block(-4, -14, 3, 10), 32, (0, 0), 1, (side * 28 + 0, -208)), 'cfe2dc')
    else:
        s.line([(-72, -258), (0, -276), (76, -254)], 11, BROWN, swell=0, taper=False)
        for side in (-1, 1):
            s.shape(round_(side * 23 + 6, -272 + side * 1.5, 20, 18), STEEL, 4.5)
            s.shape(round_(side * 23 + 6, -272 + side * 1.5, 13, 12), SKY, 3.5)
        for side in (-1, 1):
            c = side * 27 + 4
            if face == 'shut':
                s.line(round_(c, -204, 13, 9, a0=200, a1=340), 5)
            elif face == 'burnt':
                s.line([(c - 11, -216), (c + 11, -196)], 6)
                s.line([(c + 11, -216), (c - 11, -196)], 6)
            else:
                s.shape(round_(c, -207, 13, 17), 'fbf6e6', 4)
                s.fill(round_(c + ex, -205 + ey, 7.5, 10), INK)
                s.fill(round_(c + ex + 2.5, -209 + ey, 2.5), 'ffffff')
            s.line(round_(c, -228 if face != 'shock' else -234, 13, 7, a0=200, a1=340), 4)
    s.shape(round_(5, -188, 9, 7), 'e29a72', 4)
    for q in ((-46, -186), (-38, -178), (-50, -176), (46, -186), (54, -178), (42, -176)):
        s.fill(round_(*q, 2.4), 'b8683f')
    if face in ('smile', 'shut'):
        m = spline([(-26, -174), (4, -166), (34, -176), (26, -156), (4, -148), (-18, -156)], True)
        s.shape(m, '7a2320', 4.5)
        s.fill([(-6, -168), (4, -167), (4, -159), (-5, -160)], 'fbf6e6')
        s.fill([(8, -167), (18, -170), (17, -161), (8, -160)], 'fbf6e6')
    elif face == 'shock':
        s.shape(round_(4, -162, 11, 13), '7a2320', 4.5)
    else:
        s.line([(-16, -160), (-6, -166), (4, -160), (14, -166), (24, -160)], 5)
    arm('right' if back_arm == 'left' else 'left')
    s.place()


# --- films for the television --------------------------------------------------------------------------------------------------

def machine(frames=6):
    """A machine that eats its way through a hill and leaves rooms behind it."""
    for k in range(frames):
        t = k / frames
        s = Sheet('f0d9a2', 3)
        s.rays(170, 150, 'f5e6bd', 18, t * 0)
        s.shape(round_(170, 150, 62), GOLD, 5)
        for i, (x, y, z) in enumerate(((430, 110, 46), (760, 85, 58))):
            cloud_(s, x, y, z)
        s.shape(spline([(-40, 330), (120, 262), (300, 268), (470, 226), (690, 250), (860, 232), (1070, 290), (1070, 800), (-40, 800)], True, 20), GREEN, 6)
        s.fill(spline([(-40, 372), (150, 316), (420, 290), (700, 300), (1070, 336), (1070, 800), (-40, 800)], True), '9c6b41')
        s.fill(spline([(-40, 480), (300, 452), (700, 470), (1070, 440), (1070, 800), (-40, 800)], True), '7f5434')
        s.fill(spline([(-40, 690), (300, 700), (700, 684), (1070, 704), (1070, 800), (-40, 800)], True), '5f3d28')
        pick = np.random.default_rng(5)
        for _ in range(60):
            x, y = pick.uniform(0, W), pick.uniform(350, 760)
            s.shape(spline(round_(x, y, pick.uniform(5, 17), pick.uniform(4, 10), pick.uniform(0, 90), n=6) + pick.normal(0, 1.5, (6, 2)), True), ('b9875a', 'c79b6c', '4d3322')[pick.integers(3)], 3)
        # rooms left behind
        s.shape(block(-30, 474, 560, 666, 0), STEEL2, 7)
        for i in range(4):
            x = -6 + i * 140
            c = ('e9d9ae', 'a9cbc4', 'e6b98b', 'e9d9ae')[i]
            s.shape(block(x, 488, x + 128, 652, 6), c, 5)
            s.dots(block(x, 488, x + 128, 652), BROWN, fade=((x + 40, 500), (x + 128, 652)), dark=.28)
            s.line([(x + 64, 488), (x + 64, 504)], 4)
            s.shape([(x + 44, 516), (x + 52, 503), (x + 76, 503), (x + 84, 516)], RED, 4)
            s.fill([(x + 46, 519), (x + 82, 519), (x + 108, 600), (x + 20, 600)], 'fff2c0', 90)
        s.shape(block(12, 598, 112, 640, 8), RED, 5)                            # a bed, a table, a sofa
        s.shape(block(14, 584, 50, 606, 8), CREAM, 4)
        s.shape(block(150, 604, 238, 614, 3), BROWN, 4)
        s.line([(164, 614), (160, 650)], 6)
        s.line([(224, 614), (228, 650)], 6)
        s.shape(round_(194, 594, 13, 10), GOLD, 4)
        s.shape(block(292, 584, 386, 640, 14), TEAL, 5)
        s.shape(block(284, 604, 394, 640, 10), TEAL, 5)
        # the machine
        shake = 3 * math.sin(2 * math.pi * t * 2)
        s.place(0, shake)
        for i in range(3):
            q = (t + i / 3) % 1
            r = 14 + 40 * q
            s.shape(spline(round_(592 - 60 * q, 402 - 160 * q, r, r * .86, n=9) + np.random.default_rng(i).normal(0, 3, (9, 2)), True), 'd8cdb4', 4)
        s.shape(block(572, 420, 604, 500, 3), STEEL2, 5)
        s.shape(block(562, 408, 614, 426, 5), RED, 5)
        s.shape(block(540, 474, 790, 640, 22), RED, 7)
        s.dots(block(540, 474, 790, 640, 22), '6d1d14', fade=((600, 500), (760, 660)), dark=.6)
        s.shape(spline([(642, 480), (650, 420), (700, 404), (752, 424), (760, 480)], True), SKY, 6)
        s.fill([(668, 470), (684, 424), (700, 420), (690, 470)], CREAM)
        s.shape(round_(714, 446, 17), SKIN, 4)                                 # a driver, very pleased
        s.shape(spline([(695, 440), (702, 424), (722, 422), (734, 438)], True), GOLD, 4)
        s.line(round_(716, 448, 8, 6, a0=20, a1=160), 3)
        s.fill(round_(720, 442, 2.6), INK)
        cog(s, 600, 560, 52, 12, 360 / 12 * t * 2, STEEL)
        cog(s, 680, 584, 36, 8, 22 - 360 / 8 * t * 2, STEEL2, CREAM)
        s.shape(block(708, 510, 772, 548, 6), CREAM, 4)
        for i in range(3):
            s.shape(round_(722 + i * 18, 529, 6), (GOLD if (k + i) % 3 else 'fff6c8'), 3)
        s.shape(block(530, 634, 800, 690, 28), STEEL2, 7)                       # tracks
        for i in range(5):
            s.shape(round_(562 + i * 52, 662, 17), CREAM, 4.5)
            a = math.radians(-360 * t + i * 20)
            s.line([(562 + i * 52 - 11 * math.cos(a), 662 - 11 * math.sin(a)), (562 + i * 52 + 11 * math.cos(a), 662 + 11 * math.sin(a))], 4)
        for i in range(12):
            x = 540 + ((i + t * 2) % 12) * 22
            s.fill(block(x, 685, x + 12, 697), INK)
        s.shape(block(786, 488, 822, 650, 6), GOLD, 6)                           # the drill
        cone = np.array([(822, 462), (822, 676), (985, 570)], float)
        s.shape(cone, STEEL, 7)
        for i in range(6):
            q = (i + t) / 6
            x = 822 + 163 * q
            h = 107 * (1 - q)
            x2 = min(x + 40, 985)
            h2 = 107 * (1 - (x2 - 822) / 163)
            s.fill(spline([(x, 569 - h), (x + 18, 569), (x2 - 6, 569 + h2), (min(x2 + 15, 983), 569 + max(h2 - 10, 0)), (min(x + 34, 983), 569), (min(x + 14, 980), 569 - max(h - 9, 0))], True), STEEL2)
        s.line(np.r_[cone, cone[:1]], 7, taper=False)
        s.dots(cone, fade=((880, 560), (860, 680)), dark=.6)
        s.place()
        for i in range(9):
            q = (t + i * .37) % 1
            a = -70 + i * 17
            x, y = 965 + 70 * q * math.cos(math.radians(a)) - 20 * q, 570 + (60 + 60 * q) * math.sin(math.radians(a)) + 50 * q * q
            s.shape(spline(round_(x, y, 11 - 5 * q, 9 - 4 * q, i * 40, n=5), True), 'c79b6c', 3.5)
        done(s, 'machine', k + 1)


def door(frames=6):
    """The gear door rolls out of the way and lets the light out."""
    for k in range(frames):
        t = k / (frames - 1)
        s = Sheet('35505c', 4)
        s.fill(block(0, 0, W, H), '35505c')
        for i in range(9):
            x = i * 128
            s.shape(block(x - 60, -10, x + 60, 640, 4), '46656f' if i % 2 else '3e5b66', 5)
            for y in (30, 210, 400, 600):
                s.fill(round_(x - 44, y, 5), INK)
                s.fill(round_(x + 44, y, 5), INK)
        s.dots(block(0, 0, W, 640), '16262d', dark=.55, fade=((512, 380), (0, 0)))
        s.shape(block(-10, 636, W + 10, 780), BROWN, 7)
        s.dots(block(0, 640, W, 768), fade=((0, 640), (0, 800)), dark=.6)
        s.shape(round_(500, 360, 292), STEEL2, 8)
        s.shape(round_(500, 360, 250), 'f6d982', 7)
        s.rays(500, 372, 'fcefc0', 14, .2)
        m = s.mask(round_(500, 360, 247))
        clean = Sheet('f6d982', 4)
        clean.rays(500, 372, 'fcefc0', 14, .2)
        clean.shape(block(200, 520, 800, 640), GREEN, 6)
        clean.shape(block(300, 330, 420, 530), CREAM, 6)                       # a tidy street under the ground
        clean.shape([(286, 334), (360, 268), (434, 334)], RED, 6)
        clean.shape(block(560, 330, 690, 530), 'a9cbc4', 6)
        clean.shape([(546, 334), (625, 268), (704, 334)], TEAL, 6)
        for x in (320, 372, 580, 640):
            clean.shape(block(x, 370, x + 30, 410, 2), GOLD, 4)
        clean.shape(block(342, 450, 380, 530, 2), BROWN, 4)
        clean.shape(block(606, 450, 644, 530, 2), RED, 4)
        clean.shape([(462, 640), (490, 520), (512, 520), (548, 640)], CREAM, 5)
        for f in range(18):
            a = 2 * math.pi * f / 18
        s.image.paste(clean.image, (0, 0), m)
        s.draw = ImageDraw.Draw(s.image, 'RGBA')
        s.line(round_(500, 360, 250), 8, closed=True)
        for i in range(24):
            a = 2 * math.pi * i / 24
            s.shape(round_(500 + 271 * math.cos(a), 360 + 271 * math.sin(a), 8), GOLD, 3.5)
        roll = 560 * (t ** 1.3)                                                # the door itself
        r = 262
        s.place(500 + roll, 360, math.degrees(roll / r))
        q = []
        teeth = 12
        for i in range(teeth):
            a, w = 2 * math.pi * i / teeth, 2 * math.pi / teeth
            for c, rr in ((-.30, r), (-.21, r + 38), (.21, r + 38), (.30, r)):
                q.append((rr * math.cos(a + c * w), rr * math.sin(a + c * w)))
        s.shape(q, GOLD, 9)
        s.dots(q, '7a4a14', fade=((-60, -60), (190, 260)), dark=.6)
        s.shape(round_(0, 0, 214), STEEL, 7)
        s.dots(round_(0, 0, 214), fade=((-40, -60), (150, 190)), dark=.5)
        s.shape(round_(0, 0, 150), NAVY, 7)
        for i in range(12):
            a = 2 * math.pi * (i + .5) / 12
            s.shape(round_(182 * math.cos(a), 182 * math.sin(a), 12), GOLD, 4)
        s.words('13', 0, -4, 176, 'ROCKEB.TTF', GOLD, edge=INK, edge_wide=6)
        s.place()
        if k:
            for i in range(3):
                x = 500 + roll - 300 - i * 34
                s.line(round_(x + 200, 380, 200 + i * 22, a0=160, a1=205), 6, CREAM)
        s.shape(block(-10, 650, W + 10, 672), GOLD, 6)
        for i in range(17):
            s.fill([(i * 64, 653), (i * 64 + 30, 653), (i * 64 + 14, 669), (i * 64 - 16, 669)], INK)
        s.line([(0, 706), (W, 706)], 5)
        done(s, 'door', k + 1)


def house(s, x, y, size, roof=RED, wall=CREAM):
    s.place(x, y, 0, size)
    s.shape(block(-90, -110, 90, 0), wall, 5)
    s.dots(block(-90, -110, 90, 0), BROWN, fade=((0, -60), (120, 10)), dark=.35)
    s.shape(block(38, -196, 62, -130), 'b06a48', 5)
    s.shape([(-108, -106), (-60, -178), (66, -178), (108, -106)], roof, 5.5)
    s.shape(block(-20, -70, 14, 0, 2), TEAL, 4.5)
    s.fill(round_(8, -34, 3), INK)
    for a in (-72, 32):
        s.shape(block(a, -78, a + 38, -40, 2), 'fbe9a6', 4.5)
        s.line([(a + 19, -78), (a + 19, -40)], 3)
        s.line([(a, -59), (a + 38, -59)], 3)
    s.place()


def vault_ad(frames=4):
    """An advertisement: a house above, a whole town below it."""
    for k in range(frames):
        s = Sheet('b9d8cf', 5)
        s.rays(512, 262, 'cde5da', 26, .1)
        for x, y, z in ((150, 96, 34), (880, 120, 42)):
            cloud_(s, x, y, z)
        s.shape(spline([(-30, 270), (240, 250), (520, 262), (800, 248), (1060, 272), (1060, 330), (-30, 330)], True), GREEN, 6)
        s.fill(block(0, 292, W, H), '8a5c3a')
        s.fill(spline([(-30, 420), (300, 440), (700, 410), (1060, 436), (1060, 780), (-30, 780)], True), '6f4830')
        pick = np.random.default_rng(3)
        for _ in range(38):
            s.shape(spline(round_(pick.uniform(0, W), pick.uniform(310, 560), pick.uniform(5, 14), pick.uniform(4, 9), n=6), True), 'b9875a', 3)
        house(s, 250, 268, .9)
        limb(s, [(446, 268), (446, 200)], 14, BROWN)
        s.shape(spline(round_(446, 168, 48, 52, n=9) + pick.normal(0, 5, (9, 2)), True), '5f8a4a', 5)
        s.shape(block(604, 236, 700, 420, 4), STEEL, 6)                         # the lift down
        s.shape(block(618, 252, 686, 300, 4), 'fbe9a6', 5)
        for i in range(7):
            s.line([(612, 318 + i * 15), (692, 318 + i * 15)], 4)
        s.shape([(590, 238), (652, 196), (714, 238)], TEAL, 5.5)
        town = block(76, 396, 948, 574, 70)
        s.shape(town, STEEL2, 9)
        s.shape(block(92, 412, 932, 558, 56), 'f5e3b0', 6)
        rooms = ((106, 252, 'e6b98b'), (262, 420, 'a9cbc4'), (430, 590, 'f0d489'), (600, 760, 'cfe0c0'), (770, 918, 'e6a58b'))
        for i, (a, b, c) in enumerate(rooms):
            s.shape(block(a, 424, b, 546, 26 if i in (0, 4) else 4), c, 5)
            s.shape([(a + 60, 436), (a + 96, 436), (a + 104, 450), (a + 52, 450)], GOLD, 3.5)
        s.shape(block(128, 502, 232, 532, 8), RED, 4.5)
        s.shape(block(130, 490, 166, 508, 6), CREAM, 4)
        for i in range(4):                                                    # school
            s.shape(round_(290 + i * 34, 494, 11), SKIN, 3.5)
            s.shape(block(280 + i * 34, 506, 300 + i * 34, 540, 4), (RED, TEAL, GOLD, NAVY)[i], 3.5)
        s.shape(block(446, 500, 572, 512, 3), BROWN, 4)
        for i in range(3):
            s.shape(round_(468 + i * 40, 484, 12), SKIN, 3.5)
            s.shape(block(456 + i * 40, 512, 480 + i * 40, 540, 3), (TEAL, RED, NAVY)[i], 3.5)
            s.shape(round_(488 + i * 38, 496, 7, 4), CREAM, 3)
        for i in range(3):                                                    # a garden under lamps
            x = 624 + i * 46
            s.shape(block(x, 520, x + 36, 540, 3), BROWN, 4)
            s.line([(x + 18, 520), (x + 18, 488)], 4, '3f6a33')
            s.shape(round_(x + 9, 496, 11, 6, 25), GREEN, 3.5)
            s.shape(round_(x + 27, 490, 11, 6, -25), GREEN, 3.5)
        cog(s, 822, 498, 32, 9, k * 10, STEEL)
        cog(s, 876, 512, 23, 7, 14 - k * 13, GOLD, RED)
        s.fill(block(0, 588, W, H), NAVY)
        s.line([(0, 588), (W, 588)], 8)
        s.words('A Fine Home', 356, 640, 82, 'BRUSHSCI.TTF', GOLD, shadow=INK, bounce=.01)
        s.words('UNDER YOUR FEET', 356, 716, 46, 'ROCKB.TTF', CREAM, spread=2)
        s.star(848, 662, 101 + 4 * (k % 2), 82, 14, RED, k * 6, 6)
        s.words('ROOM FOR', 848, 630, 21, 'ROCKB.TTF', CREAM)
        s.words('1000', 848, 662, 48, 'ROCKEB.TTF', GOLD, shadow=INK)
        s.words('NEIGHBOURS', 848, 698, 17, 'ROCKB.TTF', CREAM)
        done(s, 'vault_ad', k + 1)


def continents(lon, lat):
    """An own, made-up lie of land and sea, as a height."""
    p = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)
    out = np.zeros(lon.shape)
    pick = np.random.default_rng(11)
    for _ in range(34):
        a = pick.normal(0, 1, 3)
        a /= np.linalg.norm(a)
        k = pick.uniform(2.2, 9)
        out += np.sin(k * (p @ a) + pick.uniform(0, 6.28)) / k ** .7
    return out


def globe(frames=16):
    for k in range(frames):
        s = Sheet(NAVY, 6)
        for i, r in enumerate((640, 520, 400)):
            s.fill(round_(512, 340, r), ('2b4c69', '34597a', '3f688b')[i])
        pick = np.random.default_rng(8)
        for i in range(34):
            x, y, r = pick.uniform(0, W), pick.uniform(0, 640), pick.uniform(3, 9)
            s.star(x, y, r * (1.35 if (i + k) % 5 == 0 else 1.), r * .4, 4, CREAM, 0, 0)
        R = 236
        s.shape(round_(512, 330, R + 7), INK, 0)
        x, y = np.meshgrid(np.arange(2 * R * S) / S - R, np.arange(2 * R * S) / S - R)
        z2 = R * R - x * x - y * y
        inside = z2 > 0
        z = np.sqrt(np.maximum(z2, 0))
        tilt = math.radians(20)
        Y, Z = -y * math.cos(tilt) + z * math.sin(tilt) * 1., z * math.cos(tilt) + y * math.sin(tilt)
        lat, lon = np.arcsin(np.clip(Y / R, -1, 1)), np.arctan2(x, Z) + 2 * math.pi * k / frames
        land = continents(lon, lat)
        high = np.quantile(land[inside], .60) if k == 0 else globe.sea
        globe.sea = high
        a = np.zeros((*x.shape, 3), np.uint8)
        a[:] = tone('7fb3b4')[:3]
        a[land > high] = tone('d8a94a')[:3]
        a[land > high + .55] = tone('b9773a')[:3]
        edge = np.abs(land - high) / (np.hypot(*np.gradient(land)) * S + 1e-6)
        a[edge < 2.0] = tone(INK)[:3]
        for step, v, c in ((math.pi / 9, lon, np.cos(lat)), (math.pi / 9, lat, 1.)):
            off = np.abs((v / step) - np.round(v / step)) * step * R * c
            slope = np.where(z / R > .15, 1, 0)
            a[(off < 1.1 / np.maximum(z / R, .35)) & (slope > 0) & (edge >= 2.0)] = tone('44706f')[:3]
        light = (-x * .5 - y * .55 + z * .67) / R
        u, v = (x + y) / 8.5 * .7071, (y - x) / 8.5 * .7071
        d = np.hypot(u - np.round(u), v - np.round(v))
        a[(d < np.sqrt(np.clip(.42 - light, 0, .75) / math.pi)) & inside] = tone(INK)[:3]
        s.image.paste(Image.fromarray(a), (int((512 - R) * S), int((330 - R) * S)), Image.fromarray((inside * 255).astype(np.uint8)))
        s.draw = ImageDraw.Draw(s.image, 'RGBA')
        s.line(round_(512, 330, R + 2), 8, closed=True)
        # a band with the news on it, half behind the globe
        a_ = np.radians(np.linspace(-14, 194, 60))
        ring = lambda rx, ry, dy: np.c_[512 + rx * np.cos(a_), 356 + dy + ry * np.sin(a_)]
        s.shape(np.r_[ring(372, 104, -28), ring(372, 104, 40)[::-1]], RED, 7)
        s.dots(np.r_[ring(372, 104, -28), ring(372, 104, 40)[::-1]], '5e1510', fade=((600, 400), (900, 400)), dark=.7)
        s.words('THE  WORLD  THIS  WEEK', 512, 466, 48, 'ROCKB.TTF', CREAM, arch=-46)
        s.fill(block(0, 640, W, H), CREAM)
        s.line([(0, 640), (W, 640)], 8)
        s.words('Newsreel', 330, 706, 92, 'BRUSHSCI.TTF', RED, shadow=INK, bounce=.008)
        s.words('SIGHT  AND  SOUND', 738, 706, 36, 'ROCKB.TTF', NAVY, spread=1)
        done(s, 'globe', k + 1)


def news_card():
    s = Sheet('d9cba6', 9)
    s.shape(block(52, 48, W - 52, H - 48, 6), 'f1e6c8', 7)
    s.line(block(72, 68, W - 72, H - 68), 3, closed=True)
    s.words('THE  WORLD  THIS  WEEK', 512, 118, 40, 'ROCKB.TTF', RED, spread=2)
    s.line([(110, 152), (914, 152)], 5, taper=False)
    s.line([(110, 162), (914, 162)], 2, taper=False)
    s.words('OUR  TROOPS', 512, 256, 98, 'ROCKEB.TTF', INK)
    s.words('KEEP  THE  PEACE', 512, 376, 72, 'ROCKEB.TTF', INK)
    s.words('in the newly joined north', 512, 480, 66, 'BRUSHSCI.TTF', RED)
    for i in range(3):
        s.star(400 + i * 112, 578, 34 if i == 1 else 26, 13 if i == 1 else 10, 5, GOLD, 0, 4)
    s.words('Pictures by our own cameramen', 512, 660, 32, 'georgiai.ttf', INK)
    done(s, 'news_card', 1)


def war_bonds(frames=3):
    """A rocket built from coins, a soldier's salute, and a line that asks for money."""
    for k in range(frames):
        s = Sheet('eec979', 12)
        s.rays(330, 520, 'f5dda1', 22, .06 * k)
        wave = 6 * k
        for i in range(7):                                                    # stripes of a banner, of no country
            y = 30 + i * 34
            xs = np.linspace(-20, W + 20, 40)
            f = lambda o: y + o + 15 * np.sin(xs / 105 + i * .12 + wave * .35)
            s.shape(np.r_[np.c_[xs, f(0)], np.c_[xs, f(34)][::-1]], RED if i % 2 == 0 else CREAM, 3)
        s.shape(np.r_[[(-20, 22), (250, 40), (250, 206), (-20, 214)]], NAVY, 5)
        s.star(112, 122, 62, 25, 5, CREAM, 0, 5)
        # the soldier
        green = '6e7a45'
        s.place(300, 470)
        s.shape(spline([(-190, 330), (-176, 150), (-96, 92), (0, 78), (96, 92), (180, 150), (200, 330)], True), green, 7)
        s.dots(spline([(-190, 330), (-176, 150), (-96, 92), (0, 78), (96, 92), (180, 150), (200, 330)], True), fade=((-20, 150), (200, 330)), dark=.6)
        s.shape([(-52, 84), (0, 128), (52, 84), (34, 40), (-34, 40)], 'c98f63', 6)
        s.shape([(-66, 82), (0, 134), (-34, 176), (-92, 104)], '8a9558', 6)
        s.shape([(66, 82), (0, 134), (34, 176), (92, 104)], '8a9558', 6)
        face = spline([(-84, -60), (-80, 0), (-52, 58), (0, 78), (52, 58), (80, 0), (84, -60), (0, -110)], True)
        s.shape(face, SKIN, 7)
        s.dots(face, 'b8683f', fade=((10, 0), (90, 40)), dark=.5)
        for side in (-1, 1):
            s.line([(side * 52, -34), (side * 16, -28)], 9)
            s.shape(round_(side * 34, -10, 13, 9), 'fbf6e6', 4)
            s.fill(round_(side * 34 + 5, -10, 7), INK)
        s.line([(4, -14), (16, 18), (-2, 22)], 5)
        s.shape(spline([(-34, 38), (0, 42), (38, 34), (24, 56), (0, 60), (-22, 54)], True), 'fbf6e6', 5)
        helmet = spline([(-118, -48), (-104, -122), (-46, -172), (30, -176), (96, -130), (118, -48), (60, -62), (-60, -62)], True)
        s.shape(helmet, '7d8a52', 7)
        s.dots(helmet, fade=((-10, -120), (120, -50)), dark=.6)
        s.star(-6, -112, 26, 10, 5, CREAM, 0, 4)
        limb(s, [(-60, -20), (-66, 40), (0, 88), (62, 40), (60, -20)], 5, BROWN, 3)
        limb(s, [(176, 210), (238, 60), (128, -58)], 54, green, 7)
        s.place(300 + 116, 470 - 66, -62)
        for i in range(4):
            limb(s, [(0, -14 + i * 11), (-52 - (4, 8, 5, -4)[i], -14 + i * 11)], 11, SKIN, 4)
        s.shape(round_(8, 4, 27, 25), SKIN, 5)
        s.fill(round_(-4, 4, 16, 18), SKIN)
        # coins that become a rocket
        s.place(804, 400 - 10 * k, 12, .92)
        for i in range(7):
            s.shape(np.r_[round_(0, 120 - i * 30, 62, 17, a0=0, a1=180, n=20), round_(0, 100 - i * 30, 62, 17, a0=180, a1=360, n=20)], GOLD, 5)
            s.shape(round_(0, 100 - i * 30, 62, 17), 'f0c765', 4)
        s.shape(spline([(-62, -92), (-46, -158), (0, -214), (46, -158), (62, -92), (0, -76)], True), RED, 6)
        s.fill(spline([(-40, -104), (-30, -150), (-12, -174), (-18, -104)], True), 'e58a72')
        for side in (-1, 1):
            s.shape([(side * 60, 40), (side * 112, 116), (side * 108, 170), (side * 60, 126)], RED, 6)
        fl = 1 + .18 * math.sin(k * 2.2)
        s.shape(spline([(-46, 142), (-62, 190), (-26, 180), (0, 262 * fl), (28, 180), (60, 192), (46, 142)], True), 'f2863a', 5)
        s.shape(spline([(-24, 146), (-20, 172), (0, 216 * fl), (20, 172), (24, 146)], True), 'fbe9a6', 4)
        s.place()
        s.fill(block(0, 634, W, H), NAVY)
        s.line([(0, 634), (W, 634)], 9)
        s.words('BUY  WAR  BONDS', 512, 690, 88, 'ROCKEB.TTF', GOLD, shadow=INK)
        s.words('every coin helps it fly', 512, 746, 30, 'georgiai.ttf', CREAM)
        done(s, 'war_bonds', k + 1)


def robot(frames=6):
    """A servant of our own: a boiler on one ball, an apron, three arms and one round window for a face."""
    for k in range(frames):
        t = 2 * math.pi * k / frames
        s = Sheet('a9cbc4', 14)
        for i in range(9):
            s.fill(block(i * 128, 0, i * 128 + 64, 560), 'b8d6cf')
        s.shape(block(-10, 556, W + 10, 780), 'e2c38c', 7)
        for i in range(9):
            for j in range(3):
                if (i + j) % 2:
                    y0, y1 = 560 + j * j * 14 + j * 40, 560 + (j + 1) ** 2 * 14 + (j + 1) * 40
                    x = lambda c, y: 512 + (c - 4.5) * (120 + (y - 560) * .34)
                    s.fill([(x(i, y0), y0), (x(i + 1, y0), y0), (x(i + 1, y1), y1), (x(i, y1), y1)], 'c8644c')
        s.shape(block(60, 110, 262, 330, 4), CREAM, 7)                          # a window and a stove
        s.shape(block(76, 126, 246, 314, 2), 'f5dda1', 5)
        s.shape(round_(190, 186, 26), GOLD, 4)
        s.line([(161, 126), (161, 314)], 7)
        s.line([(76, 220), (246, 220)], 7)
        s.shape(spline([(56, 106), (60, 210), (96, 160), (150, 106)], True), RED, 5)
        s.shape(spline([(268, 106), (262, 210), (226, 160), (172, 106)], True), RED, 5)
        s.shape(block(52, 392, 272, 590, 8), CREAM, 7)
        s.dots(block(52, 392, 272, 590, 8), BROWN, fade=((120, 420), (272, 590)), dark=.4)
        s.shape(block(82, 452, 242, 560, 8), NAVY, 5)
        for i in range(4):
            s.shape(round_(92 + i * 46, 422, 11), RED, 4)
        s.shape(block(104, 344, 196, 390, 8), STEEL, 5)
        s.shape(block(94, 336, 206, 350, 5), STEEL2, 5)
        for i in range(2):
            q = ((k / frames) + i * .5) % 1
            s.line(spline([(140 + i * 22, 326 - 40 * q), (150 + i * 22, 306 - 40 * q), (136 + i * 22, 286 - 40 * q), (148 + i * 22, 262 - 40 * q)]), 6, CREAM)
        bob, lean = 5 * math.sin(t), 2.5 * math.sin(t)
        s.fill(round_(548, 652, 120, 20), INK, 90)
        s.shape(round_(548, 606, 46), '3a3f42', 7)
        s.line(round_(548, 606, 30, a0=200 + 60 * math.sin(t), a1=250 + 60 * math.sin(t)), 6, CREAM)
        s.place(548, 400 + bob, lean)
        # the arm with the tray, behind
        limb(s, [(108, -40), (190, -20), (226, -96)], 22, STEEL, 5)
        s.shape(round_(228, -112, 92, 14), GOLD, 5.5)
        s.shape([(176, -128), (182, -180), (230, -180), (236, -128)], CREAM, 5)
        s.shape(round_(240, -154, 14, 13), 'a9cbc4', 5)
        s.shape(round_(206, -180, 24, 6), BROWN, 4)
        s.shape(spline([(262, -126), (266, -152), (290, -160), (306, -146), (306, -126)], True), 'f0a9a0', 5)
        s.shape(round_(284, -162, 7), RED, 3.5)
        body = spline([(-112, -96), (-122, 0), (-108, 100), (-64, 160), (64, 160), (108, 100), (122, 0), (112, -96), (60, -124), (-60, -124)], True)
        s.shape(body, RED, 8)
        s.dots(body, '5e1510', fade=((0, -20), (130, 140)), dark=.75)
        s.fill(spline([(-92, -80), (-100, 0), (-86, 80), (-72, 70), (-84, 0), (-76, -84)], True), 'ea8a74')
        s.shape(block(-120, 26, 120, 48, 6), GOLD, 5)
        apron = spline([(-66, 40), (66, 40), (86, 128), (40, 158), (0, 164), (-40, 158), (-86, 128)], True)
        s.shape(apron, 'fbf6e6', 5)
        for i in range(-3, 4):
            s.shape(round_(i * 25, 154 - abs(i) * 7, 14, 12), 'fbf6e6', 4)
        s.fill(spline([(-62, 44), (62, 44), (78, 124), (38, 148), (-38, 148), (-78, 124)], True), 'fbf6e6')
        s.shape(round_(0, 100, 17, 14), RED, 4)
        for i in range(3):
            s.shape(round_(-46 + i * 46, 0, 10), (GOLD if (i + k) % 3 else 'fff6c8'), 4)
        s.shape(block(-44, -148, 44, -120, 6), STEEL, 6)                          # neck and head
        head = spline([(-104, -162), (-98, -232), (-46, -276), (46, -276), (98, -232), (104, -162), (0, -148)], True)
        s.shape(head, CREAM, 8)
        s.dots(head, BROWN, fade=((10, -220), (110, -160)), dark=.55)
        s.shape(round_(0, -210, 74, 38), '26343a', 6)
        blink = k == 4
        for side in (-1, 1):
            if blink:
                s.line([(side * 30 - 13, -210), (side * 30 + 13, -210)], 7, GOLD)
            else:
                s.fill(round_(side * 30 + 4 * math.cos(t), -212, 13, 17), 'fff2b8')
                s.fill(round_(side * 30 + 4 + 4 * math.cos(t), -210, 6, 8), INK)
        s.line(round_(0, -206, 26, 20, a0=35, a1=145), 5, GOLD)
        s.line([(0, -276), (0, -304)], 6)
        s.shape(round_(0, -314, 13), RED, 5)
        for a in (-60, -20, 20, 60) if k % 2 else ():
            q = math.radians(a - 90)
            s.line([(22 * math.cos(q), -314 + 22 * math.sin(q)), (38 * math.cos(q), -314 + 38 * math.sin(q))], 5, GOLD)
        s.shape([(-40, -270), (-16, -286), (0, -272), (16, -286), (40, -270), (0, -262)], 'fbf6e6', 5)
        limb(s, [(-108, -40), (-176, 16), (-222, -30)], 22, STEEL, 5)               # duster
        a = 16 * math.sin(t * 2)
        p = s.at([(-226, -40)])[0]
        s.place(*p, -30 + a)
        limb(s, [(0, 30), (0, -58)], 9, BROWN, 4)
        s.shape(spline([(-12, -52), (-48, -84), (-40, -128), (-52, -150), (-18, -168), (0, -190), (20, -168), (52, -148), (40, -126), (48, -84), (12, -52)], True), 'e9d1c8', 5)
        for q in (-20, 0, 20):
            s.line([(q * .3, -62), (q, -140)], 3.5)
        s.shape(round_(0, 0, 20), STEEL2, 5)
        s.place(548, 400 + bob, lean)
        limb(s, [(-84, 70), (-150, 126), (-196, 120)], 20, STEEL, 5)                 # iron
        s.shape(spline([(-262, 146), (-252, 118), (-196, 108), (-184, 146)], True), GOLD, 5.5)
        s.shape(block(-268, 144, -180, 156, 3), STEEL2, 5)
        s.place()
        s.fill(block(706, 34, 994, 208), CREAM)
        s.line(block(706, 34, 994, 208), 7, closed=True)
        s.words('Meet', 850, 80, 54, 'BRUSHSCI.TTF', RED, bounce=.01)
        s.words('BARNABY', 850, 136, 46, 'ROCKEB.TTF', NAVY, shadow='c9b483')
        s.words('he never asks for a day off', 850, 182, 21, 'georgiai.ttf', INK)
        s.fill(block(0, 690, W, H), NAVY)
        s.line([(0, 690), (W, 690)], 8)
        s.words('COOKS  *  CLEANS  *  IRONS  *  GUARDS', 512, 732, 44, 'ROCKB.TTF', GOLD)
        done(s, 'robot', k + 1)


# --- the film about leaving a vault: black and white ------------------------------------------------------------------------------

def title_bar(s, text, number=None):
    s.fill(block(0, 664, W, H), '3a332c')
    s.line([(0, 664), (W, 664)], 8)
    s.fill(block(0, 0, W, 118), '3a332c')
    s.line([(0, 118), (W, 118)], 8)
    if number:
        s.shape(round_(74, 60, 44), CREAM, 5)
        s.words(str(number), 74, 60, 66, 'ROCKEB.TTF', INK)
    s.words(text, 556 if number else 512, 62, 56, 'ROCKB.TTF', CREAM)


def leaving_title():
    s = Sheet('cfc4a8', 20)
    s.rays(512, 420, 'e6dcc0', 24)
    s.shape(round_(512, 430, 268), '8d8672', 9)
    s.shape(round_(512, 430, 226), 'f3ead0', 7)
    for i in range(20):
        a = 2 * math.pi * i / 20
        s.shape(round_(512 + 247 * math.cos(a), 430 + 247 * math.sin(a), 9), CREAM, 4)
    s.fill(block(0, 640, W, H), '6b6250')
    s.line([(0, 640), (W, 640)], 8)
    dot(s, 512, 516, 1.08, right=((44, -112), (104, -140), (128, -212)), hands=((186, True), (14, True)))
    s.words('LEAVING  THE  VAULT', 512, 78, 76, 'ROCKEB.TTF', CREAM, edge=INK, edge_wide=8)
    s.words('and how to live to tell of it', 512, 726, 60, 'BRUSHSCI.TTF', CREAM, shadow=INK)
    done(s, 'leaving_title', 1, True)


def rules(frames=4):
    """Rule one: open the door a little and look out first."""
    for k in range(frames):
        s = Sheet('b9ae94', 21)
        s.fill(block(0, 118, W, 640), '8f8671')
        for i in range(6):
            s.shape(block(i * 120 - 30, 118, i * 120 + 78, 650, 3), 'a59b84', 5)
        s.shape(block(-10, 636, W + 10, 790), '6b6250', 7)
        gap = (70, 84, 100, 92)[k]
        s.fill([(690, 150), (690 + gap * 2.4, 118), (W, 118), (W, 660), (690, 640)], 'f7f0da')
        s.shape(spline([(700, 560), (800, 520), (930, 548), (1080, 520), (1080, 650), (700, 650)], True), 'c9bd9d', 6)
        s.shape(round_(900, 250, 46), 'fffbe9', 6)
        for i in range(9):
            a = 2 * math.pi * (i + .25 * k) / 9
            s.line([(900 + 62 * math.cos(a), 250 + 62 * math.sin(a)), (900 + 92 * math.cos(a), 250 + 92 * math.sin(a))], 7)
        s.line([(980, 560), (980, 470), (950, 440)], 8)
        s.line([(980, 500), (1010, 470)], 6)
        s.shape([(690 - gap, 130), (690, 150), (690, 648), (690 - gap, 676)], '7a725f', 8)   # the door, ajar
        s.shape([(690 - gap - 190, 130), (690 - gap, 130), (690 - gap, 676), (690 - gap - 190, 676)], 'cfc4a8', 9)
        for y in (180, 400, 620):
            s.shape(round_(690 - gap - 165, y, 9), '7a725f', 4)
            s.shape(round_(690 - gap - 26, y, 9), '7a725f', 4)
        s.words('13', 690 - gap - 95, 300, 120, 'ROCKEB.TTF', '3a332c')
        s.shape(round_(690 - gap - 30, 430, 12, 40), '8d8672', 5)
        dot(s, 330 + k * 6, 512, .98, tilt=(4, 7, 10, 8)[k], look=(7, 0), right=((44, -112), (100, -140), (138, -200)), hands=((190, True), (30, False)), legs=8, back_arm='right')
        title_bar(s, 'LOOK  BEFORE  YOU  LEAP', 1)
        s.words('a slow peep is a safe peep', 512, 716, 56, 'BRUSHSCI.TTF', CREAM)
        done(s, 'rules', k + 1, True)


def eyes(frames=4):
    """Rule two: what the sun does to eyes that have never seen it, and what goggles do about it."""
    for k in range(frames):
        s = Sheet('ddd2b6', 22)
        burnt = k >= 2
        s.fill(block(0, 118, W, 640), 'f7f0da' if k != 2 else 'fffdf4')
        s.rays(820, 262, 'e3d8ba', 20, .1 * k)
        r = (86, 92, 128, 96)[k]
        s.shape(spline([(820 + (r if i % 2 else r * 1.28) * math.cos(math.pi * i / 13), 262 + (r if i % 2 else r * 1.28) * math.sin(math.pi * i / 13)) for i in range(26)], True, 6), 'fffbe9', 7)
        s.fill(round_(796, 252, 8, 12), INK)
        s.fill(round_(846, 252, 8, 12), INK)
        s.line(round_(821, 266, 36, 30, a0=20, a1=160), 7)
        s.shape(spline([(-30, 580), (200, 548), (520, 570), (800, 540), (1060, 570), (1060, 780), (-30, 780)], True), 'a59b84', 7)
        s.shape(spline([(640, 556), (700, 470), (742, 490), (790, 552)], True), '8d8672', 6)
        if k == 0:
            dot(s, 330, 510, 1.0, look=(8, -4), right=((44, -112), (96, -150), (104, -220)), hands=((190, True), (10, True)))
        elif k == 1:
            dot(s, 330, 510, 1.0, look=(8, -5), face='shock', right=((44, -112), (104, -140), (140, -196)), left=((-44, -112), (-104, -130), (-140, -180)), hands=((-24, True), (24, True)))
        elif k == 2:
            dot(s, 330, 510, 1.0, face='burnt', soot=True, tilt=-6, right=((44, -112), (112, -118), (150, -160)), left=((-44, -112), (-112, -118), (-150, -160)), hands=((-40, True), (40, True)))
            for i in range(2):
                x = 330 - 24 + i * 58 - 24
                limb(s, [(x, 272), (x + 12, 250), (x - 10, 222), (x + 10, 192), (x - 4, 160)], 9, 'cfc4a8', 4)
        else:
            dot(s, 330, 510, 1.0, goggles='on', right=((44, -112), (98, -150), (62, -204)), hands=((190, True), (-30, True)))
        title_bar(s, ('BRIGHT,  IS  IT  NOT?', 'TOO  BRIGHT!', 'BURNT  EYES!', 'GOGGLES  ON  -  ALWAYS')[k], 2)
        s.words(('you have not met the sun before', 'your eyes grew up under lamps', 'this cannot be undone', 'three weeks at the least')[k], 512, 716, 56, 'BRUSHSCI.TTF', CREAM)
        done(s, 'eyes', k + 1, True)


def sprout(s, x, y, size, kind=0):
    """A plant grown to a size between 0 and 1."""
    if size <= .02:
        return
    s.place(x, y, 0, size)
    s.line(spline([(0, 0), (6, -50), (-4, -104)]), 9, '4d4637')
    for i, (a, b, c) in enumerate(((-30, -40, -28), (34, -58, 24), (-28, -86, -34), (26, -100, 30))):
        s.shape(spline(turn([(0, 0), (22, -12), (46, 0), (22, 12)], c + (180 if a < 0 else 0), (0, 0), 1., (2, b)), True), '8d8672' if kind else 'a59b84', 5)
    if kind:
        s.shape(round_(-3, -122, 22), 'e9dfc2', 5)
        s.shape(round_(-3, -122, 9), '4d4637', 4)
    s.place()


def garden_kit(frames=5):
    """Rule three: the garden kit in its case. The lid opens, the tools show, the beds grow."""
    for k in range(frames):
        s = Sheet('cfc4a8', 23)
        s.rays(512, 470, 'e0d6ba', 20, .1)
        s.shape(block(-10, 612, W + 10, 790), '8d8672', 7)
        open_ = (0., .5, 1., 1., 1.)[k]
        grown = (0, 0, 0, .5, 1.)[k]
        lid = 250 * open_
        if open_:
            s.shape([(230, 420), (794, 420), (770 + 24 * open_, 420 - lid), (254 - 24 * open_, 420 - lid)], '6b6250', 8)
            s.shape([(256, 410), (768, 410), (752 + 18 * open_, 432 - lid), (272 - 18 * open_, 432 - lid)], 'efe3c4', 6)
            if open_ == 1:
                for i, x in enumerate((330, 420)):                                # spade and fork, held by straps
                    s.line([(x, 390), (x, 280)], 15, INK, swell=0, taper=False)
                    s.line([(x, 390), (x, 280)], 7, 'a59b84', swell=0, taper=False)
                    s.shape(block(x - 18, 376, x + 18, 392, 6), '6b6250', 4)
                    if i:
                        for a in (-20, 0, 20):
                            s.line([(x + a, 280), (x + a, 222)], 7, taper=False)
                        s.line([(x - 23, 280), (x + 23, 280)], 9, taper=False)
                    else:
                        s.shape(spline([(x - 26, 284), (x - 25, 236), (x, 204), (x + 25, 236), (x + 26, 284)], True), 'b9ae94', 5)
                for i in range(3):                                                # bags of seed
                    x = 500 + i * 84
                    s.shape(block(x, 222, x + 70, 330, 4), ('f7f0da', 'cfc4a8', 'f7f0da')[i], 5)
                    s.shape(round_(x + 35, 264, 20, 22), ('8d8672', '6b6250', 'a59b84')[i], 4)
                    s.words(('BEANS', 'CORN', 'ROOTS')[i], x + 35, 312, 17, 'ROCKB.TTF', INK)
                s.words('HOW TO', 626, 372, 30, 'ROCKB.TTF', INK)
        s.shape([(230, 420), (794, 420), (830, 602), (194, 602)], 'b9ae94', 9)
        s.dots([(230, 420), (794, 420), (830, 602), (194, 602)], fade=((512, 440), (512, 640)), dark=.5)
        for x in (300, 724):
            s.shape(block(x - 22, 410, x + 22, 462, 5), '6b6250', 5)
            s.shape(round_(x, 440, 7), CREAM, 3)
        s.shape(spline([(440, 470), (446, 450), (578, 450), (584, 470), (560, 474), (554, 464), (470, 464), (464, 474)], True), '4d4637', 5)
        s.words('GARDEN  KIT', 512, 520, 62, 'ROCKEB.TTF', INK)
        s.shape(block(330, 556, 694, 592, 4), CREAM, 4)
        s.words('a new world in every case', 512, 575, 28, 'georgiai.ttf', INK)
        for i, x in enumerate((70, 142, 880, 956)):
            s.shape(round_(x, 636, 34, 12), '6b6250', 4)
            sprout(s, x, 634, grown * (1.35, 1.8, 1.75, 1.3)[i], i % 2)
        title_bar(s, 'PLANT  YOUR  GARDEN', 3)
        s.words(('take the case outside', 'open it up', 'read the little book', 'water twice a day', 'and there you are!')[k], 512, 712, 58, 'BRUSHSCI.TTF', CREAM)
        done(s, 'garden_kit', k + 1, True)


def white_house_(frames=3):
    """How it will all end: a white house, a fence, a tree, somebody waving."""
    for k in range(frames):
        s = Sheet('d6ccb0', 24)
        s.rays(806, 190, 'ebe2c8', 22, .05 * k)
        s.shape(round_(806, 190, 60), 'fffbe9', 6)
        cloud_(s, 190 + 14 * k, 180, 44, 'f7f0da')
        cloud_(s, 560 + 9 * k, 146, 32, 'f7f0da')
        s.shape(spline([(-30, 520), (260, 470), (560, 500), (820, 462), (1060, 500), (1060, 790), (-30, 790)], True), 'a59b84', 7)
        s.dots(spline([(-30, 520), (260, 470), (560, 500), (820, 462), (1060, 500), (1060, 790), (-30, 790)], True), fade=((500, 500), (500, 790)), dark=.4)
        house(s, 520, 560, 1.95, '6b6250', 'fbf6e6')
        limb(s, [(842, 580), (836, 500), (850, 430)], 26, '6b6250')
        pick = np.random.default_rng(3)
        crown = spline(round_(850, 370, 104, 96, n=11) + pick.normal(0, 9, (11, 2)), True)
        s.shape(crown, '8d8672', 6)
        s.dots(crown, fade=((820, 340), (940, 460)), dark=.7)
        for i in range(7):
            q = 2 * math.pi * i / 7
            s.shape(round_(850 + 58 * math.cos(q), 372 + 52 * math.sin(q), 11), 'f7f0da', 4)
        s.line([(-10, 606), (W + 10, 606)], 17, INK, swell=0)
        s.line([(-10, 606), (W + 10, 606)], 8, 'fbf6e6', swell=0)
        for i in range(19):
            x = 20 + i * 56
            s.shape([(x - 13, 660), (x - 13, 584), (x, 566), (x + 13, 584), (x + 13, 660)], 'fbf6e6', 5)
        a = (-12, 6, 24)[k]
        dot(s, 214, 572, .92, goggles='on' if k == 0 else 'up', face='smile' if k < 2 else 'shut', left=((-44, -112), (-104, -140), (-124 + a * .5, -210)), hands=((a - 8, True), (180, True)), back_arm='right')
        s.fill(block(0, 664, W, H), '3a332c')
        s.line([(0, 664), (W, 664)], 8)
        s.words('Good luck out there!', 512, 718, 74, 'BRUSHSCI.TTF', CREAM, bounce=.008)
        done(s, 'white_house', k + 1, True)


def car(frames=24):
    """The new model on its turning plate: 24 pictures make one turn. The shape comes from car_passes.py."""
    folder = os.path.join(HERE, 'work', 'car')
    for k in range(frames):
        s = Sheet('b04a38', 30)
        for i in range(15):                                                   # a heavy curtain
            x = i * 72 - 20
            s.shape(spline([(x, -20), (x + 72, -20), (x + 66, 300), (x + 76, 560), (x - 4, 560), (x + 6, 300)], True), 'b5472f' if i % 2 else '9b3826', 5)
            s.dots([(x, -20), (x + 72, -20), (x + 72, 560), (x, 560)], '5e1510', fade=((x + 20, 0), (x + 80, 0)), dark=.5)
        for i, (x, a) in enumerate(((190, 20), (834, -20))):                       # two spotlights
            s.fill([(x - 26, -10), (x + 26, -10), (x + math.tan(math.radians(a)) * 470 + 250, 520), (x + math.tan(math.radians(a)) * 470 - 250, 520)], 'fbe3a0', 70)
        s.shape(block(-10, 520, W + 10, 800), 'd9b878', 7)
        for i in range(12):
            s.line([(512 + (i - 5.5) * 86, 520), (512 + (i - 5.5) * 260, 800)], 3, 'a37f47')
        s.fill(round_(512, 512, 470, 98), '7a5a30')
        flat = cv2.imread(os.path.join(folder, f'flat-{k + 1}.png'), cv2.IMREAD_UNCHANGED)
        way = cv2.imread(os.path.join(folder, f'way-{k + 1}.png'), cv2.IMREAD_UNCHANGED)
        solid = flat[..., 3] > 127
        rgb_ = flat[..., 2::-1].copy()
        n = way[..., 2::-1].astype(np.float32) / 127.5 - 1
        n[~solid] = 0
        light = n @ np.array([-.45, -.42, .79], np.float32)
        ids = rgb_.astype(np.int32) @ np.array([1, 256, 65536])
        ids[~solid] = -1
        edge = np.zeros(solid.shape, np.uint8)
        thin = np.zeros(solid.shape, np.uint8)
        for a in (0, 1):
            edge |= (np.roll(solid, 1, a) != solid).astype(np.uint8)
            thin |= (np.roll(ids, 1, a) != ids).astype(np.uint8)
            thin |= ((np.roll(n, 2, a) * n).sum(-1) < .55).astype(np.uint8)
        edge[:3], thin[:3], edge[:, :3], thin[:, :3] = 0, 0, 0, 0
        chrome = (rgb_[..., 0] == 196) & solid
        glass = (rgb_[..., 0] == 150) & solid
        rgb_[chrome & (n[..., 2] < -.05)] = (92, 110, 116)
        rgb_[chrome & (light > .80)] = (248, 246, 236)
        rgb_[(rgb_[..., 0] == 200) & solid & (light > .93)] = (236, 134, 108)
        gy, gx = np.mgrid[:solid.shape[0], :solid.shape[1]] / 3.
        rgb_[glass & (((gx + gy * .8) % 90) < 22)] = (226, 240, 234)
        u, v = (gx + gy) / 7.5 * .7071, (gy - gx) / 7.5 * .7071
        d = np.hypot(u - np.round(u), v - np.round(v))
        plate = (rgb_[..., 0] == 224) & solid
        shadow = np.clip((.36 - light) * .95, 0, .72)
        below = np.hypot((gx - 512) / 250, (gy - 369) / 40)
        shadow = np.where(plate, np.clip(1.15 - below, 0, .62), shadow)
        rgb_[(d < np.sqrt(shadow / math.pi)) & solid & ~glass & (rgb_[..., 0] > 60)] = tone(INK)[:3]
        rgb_[cv2.dilate(thin, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0] = tone(INK)[:3]
        heavy = cv2.dilate(edge, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0
        rgb_[heavy] = tone(INK)[:3]
        y0 = 149 * S
        s.image.paste(Image.fromarray(rgb_), (0, y0), Image.fromarray(((solid | heavy) * 255).astype(np.uint8)))
        s.draw = ImageDraw.Draw(s.image, 'RGBA')
        for i, (x, y, r_) in enumerate(((330, 380, 20), (640, 372, 16), (470, 330, 13))):
            if (k + i * 3) % 8 < 2:
                s.star(x, y, r_ * 1.5, r_ * .32, 4, 'fffdf0', 0, 3)
        s.words('The Starling Nine', 420, 92, 96, 'BRUSHSCI.TTF', GOLD, shadow=INK, bounce=.006)
        s.words('SHE  RUNS  ON  ATOMS  AND  ADMIRATION', 420, 166, 27, 'ROCKB.TTF', CREAM)
        s.star(884, 130, 122 + 4 * (k // 2 % 2), 98, 16, CREAM, k // 2 * 4, 6)
        s.words('ONLY', 884, 86, 34, 'ROCKB.TTF', INK)
        s.words('$9,999', 884, 132, 46, 'ROCKEB.TTF', RED)
        s.words('and 99 cents', 884, 176, 25, 'georgiai.ttf', INK)
        s.fill(block(0, 672, W, H), NAVY)
        s.line([(0, 672), (W, 672)], 8)
        s.words('SEE  HER  TODAY  -  DRIVE  HER  TOMORROW', 512, 722, 36, 'ROCKB.TTF', CREAM)
        done(s, 'car', k + 1)


REELS = dict(car=car, machine=machine, door=door, vault_ad=vault_ad, globe=globe, news_card=news_card, war_bonds=war_bonds, robot=robot, leaving_title=leaving_title, rules=rules, eyes=eyes, garden_kit=garden_kit, white_house=white_house_)
if __name__ == '__main__':
    for n in sys.argv[1:] or REELS:
        REELS[n]()
        print(n, flush=True)
