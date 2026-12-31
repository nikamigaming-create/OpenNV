"""Posters for the small cinema: films that never were.   python posters.py"""
import ink
from reels import *                                                           # noqa: F401,F403

ink.W, ink.H = 660, 940
W, H = ink.W, ink.H


def end(s, name):
    """A print that has hung behind glass for years."""
    a = np.asarray(s.image.resize((W, H), Image.LANCZOS), np.float32) / 255
    pick = np.random.default_rng(len(name))
    noise = lambda size: (lambda q: (q - q.min()) / np.ptp(q))(cv2.GaussianBlur(pick.normal(0, 1, (H, W)).astype(np.float32), (0, 0), size))
    a = a * (1 - .20) + np.array([.80, .72, .55]) * .20                       # the sun has had some of it
    a = a * (.88 + .16 * noise(1.)[..., None] + .10 * (noise(60)[..., None] - .5))
    stain = np.clip((noise(38) - .66) * 6, 0, 1)[..., None]
    a = a * (1 - .28 * stain) * np.array([1, .97, .9])
    for x, y in ((W / 3, None), (2 * W / 3, None), (None, H / 4), (None, H / 2), (None, 3 * H / 4)):   # folds
        i = np.abs(np.arange(W)[None, :] - x) if x else np.abs(np.arange(H)[:, None] - y)
        a = a * (1 + (.10 * np.exp(-(i / 1.6) ** 2) - .07 * np.exp(-((i - 4) / 3.) ** 2)))[..., None]
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(HERE, 'work', name + '.jpg'), quality=88)


def credits_(s, y, words, colour=CREAM):
    s.words(words, W / 2, y, 21, 'GILLUBCD.TTF', colour, spread=1.5)


def rocket_home():
    s = Sheet(NAVY, 2)
    s.rays(330, 560, '2b4c69', 24, .2)
    pick = np.random.default_rng(1)
    for _ in range(50):
        s.star(pick.uniform(0, W), pick.uniform(130, 640), pick.uniform(3, 8), 2, 4, CREAM, 0, 0)
    s.shape(round_(500, 300, 92), GOLD, 6)
    s.dots(round_(500, 300, 92), BROWN, fade=((470, 280), (590, 380)), dark=.7)
    for x, y, r in ((470, 270, 17), (530, 310, 24), (482, 340, 12)):
        s.shape(round_(x, y, r, r * .8), 'c98a2c', 4)
    s.shape(spline([(-30, 700), (120, 640), (330, 660), (520, 625), (700, 680), (700, 960), (-30, 960)], True), RED, 7)
    s.place(300, 470, 24)
    s.shape(spline([(-36, 170), (-60, 260), (-20, 240), (0, 370), (24, 236), (58, 262), (38, 170)], True), 'f2863a', 6)
    s.shape(spline([(-20, 176), (0, 300), (20, 176)], True), 'fbe9a6', 4)
    body = spline([(0, -230), (56, -120), (70, 20), (48, 160), (-48, 160), (-70, 20), (-56, -120)], True)
    for side in (-1, 1):
        s.shape(spline([(side * 60, 40), (side * 130, 150), (side * 128, 220), (side * 44, 150)], True), GOLD, 6)
    s.shape(body, CREAM, 7)
    s.dots(body, fade=((0, 0), (80, 80)), dark=.6)
    s.fill(spline([(0, -226), (44, -140), (-44, -140)], True), RED)
    s.line([(-52, -130), (0, -120), (52, -130)], 5)
    for y, r in ((-70, 27), (10, 22)):
        s.shape(round_(0, y, r), SKY, 6)
    s.shape(round_(0, -66, 13, 15), SKIN, 3)
    s.shape(block(-9, 40, 9, 168, 6), GOLD, 5)
    s.place()
    s.words('THE LAST', 330, 60, 62, 'ROCKB.TTF', CREAM)
    s.words('Rocket Home', 330, 146, 116, 'BRUSHSCI.TTF', GOLD, shadow=INK, angle=-4)
    s.words('ONE SEAT.  TWO TICKETS.', 330, 800, 40, 'ROCKB.TTF', CREAM)
    credits_(s, 866, 'A PICTURE IN BLAZING COLOUR')
    end(s, 'poster_rocket')


def ants():
    s = Sheet('e6c65c', 3)
    s.rays(330, 480, 'f1dc8c', 20)
    for i, (x, h) in enumerate(((40, 210), (120, 300), (200, 240), (400, 330), (480, 250), (570, 290))):
        s.shape(block(x - 34, 760 - h, x + 44, 780), (TEAL, NAVY)[i % 2], 6)
        for a in range(3):
            for b in range(int(h / 46)):
                if (a + b * 3 + i) % 4:
                    s.fill(block(x - 22 + a * 21, 774 - h + b * 44, x - 10 + a * 21, 796 - h + b * 44), 'fbe9a6')
    s.place(340, 470, -8)
    for side in (-1, 1):                                                      # legs that stride over houses
        for k, (a, b, c) in enumerate(((-90, 150, 280), (0, 190, 330), (90, 170, 300))):
            limb(s, [(a * .6, 20), (side * b * .8 + a * .4, -90 + k * 20), (side * b * 1.15 + a * .5, c)], 13, STEEL, 5)
            s.shape(round_(side * b * .8 + a * .4, -90 + k * 20, 15), GOLD, 5)
    for q in ([(-215, 0), (-250, -70), (-160, -120), (-60, -80), (-52, 20), (-130, 60)],):
        s.shape(spline(q, True), RED, 7)
        s.dots(spline(q, True), fade=((-160, -60), (-100, 60)), dark=.7)
    s.shape(round_(0, -10, 74, 56), RED, 7)
    cog(s, 0, -10, 36, 9, 10, GOLD)
    head = spline([(62, -70), (120, -128), (196, -104), (212, -30), (160, 26), (84, 14)], True)
    s.shape(head, RED, 7)
    s.dots(head, fade=((130, -50), (190, 30)), dark=.7)
    s.shape(round_(158, -62, 27), 'fbe9a6', 6)
    s.fill(round_(164, -60, 11), INK)
    for a in ((206, -10, 262, 20, 216, 48), (182, 16, 214, 66, 166, 70)):
        s.line(spline(np.array(a).reshape(3, 2)), 13)
    for a in ((130, -124, 150, -200, 214, -222), (168, -120, 206, -176, 266, -176)):
        s.line(spline(np.array(a).reshape(3, 2)), 7)
        s.shape(round_(a[4], a[5], 9), GOLD, 4)
    s.shape(block(-150, -150, -132, -90, 4), GOLD, 5)                          # the key that winds it up
    s.shape(round_(-170, -168, 26, 20), GOLD, 6)
    s.shape(round_(-112, -168, 26, 20), GOLD, 6)
    s.place()
    s.fill(block(0, 0, W, 176), RED)
    s.line([(0, 176), (W, 176)], 8)
    s.words('CLOCKWORK', 330, 58, 74, 'ROCKEB.TTF', CREAM, shadow=INK)
    s.words('ANTS', 330, 132, 80, 'ROCKEB.TTF', GOLD, shadow=INK, spread=22)
    s.fill(block(0, 780, W, H), INK)
    s.words('who wound them up?', 330, 832, 66, 'BRUSHSCI.TTF', GOLD)
    credits_(s, 898, 'NOT FOR NERVOUS PERSONS')
    end(s, 'poster_ants')


def ballroom():
    s = Sheet(TEAL, 4)
    s.shape(round_(330, 420, 262), 'f0d489', 7)
    s.dots(round_(330, 420, 262), RED, fade=((330, 420), (330, 700)), dark=.5)
    for i in range(9):
        s.line([(330 + (i - 4) * 58, 60), (330 + (i - 4) * 58, 110 + 34 * (i % 3))], 4, CREAM)
        s.star(330 + (i - 4) * 58, 122 + 34 * (i % 3), 19, 8, 5, CREAM, 0, 4)
    s.fill(round_(330, 706, 240, 34), '1d5450')
    s.shape(spline([(300, 330), (250, 460), (120, 660), (170, 700), (300, 712), (420, 690), (400, 560), (372, 420)], True), RED, 7)   # her dress
    for q in ([(286, 430), (230, 560), (180, 690)], [(320, 440), (300, 570), (290, 706)], [(350, 440), (372, 570), (380, 692)]):
        s.line(spline(q), 5)
    limb(s, [(452, 480), (470, 600), (456, 700)], 36, NAVY)
    limb(s, [(420, 480), (404, 600), (424, 700)], 36, NAVY)
    s.shape(spline([(404, 300), (500, 310), (500, 440), (470, 520), (400, 520), (386, 420)], True), NAVY, 7)
    limb(s, [(312, 350), (240, 330), (180, 268)], 17, SKIN)
    limb(s, [(480, 330), (330, 250), (190, 262)], 22, NAVY)
    s.shape(round_(182, 264, 15), SKIN, 4)
    limb(s, [(420, 350), (366, 400), (330, 420)], 22, NAVY)
    s.shape(round_(330, 300, 44, 50, -12), SKIN, 6)
    s.shape(spline([(292, 322), (270, 262), (310, 226), (362, 236), (380, 276), (334, 268), (310, 296)], True), GOLD, 6)
    s.line(round_(350, 300, 10, 6, a0=20, a1=160), 5)
    s.line(round_(356, 320, 10, 7, a0=20, a1=160), 5, RED)
    s.shape(round_(434, 246, 44, 52, 10), SKIN, 6)
    s.shape(spline([(396, 236), (400, 192), (446, 176), (486, 206), (484, 262), (468, 226), (430, 216)], True), INK, 5)
    s.line(round_(412, 246, 10, 6, a0=20, a1=160), 5)
    s.line([(404, 268), (422, 264)], 7)
    s.line(round_(412, 276, 10, 6, a0=20, a1=160), 4)
    s.shape([(410, 304), (440, 318), (462, 302), (440, 340)], CREAM, 4)
    s.fill(block(0, 748, W, H), CREAM)
    s.line([(0, 748), (W, 748)], 8)
    s.words('Love is a Leaky Boat', 330, 806, 74, 'BRUSHSCI.TTF', RED, shadow='c9b483')
    s.words('A MUSICAL IN NINE DECKS', 330, 870, 34, 'ROCKB.TTF', NAVY)
    credits_(s, 912, 'SEVENTY DANCERS  -  ONE ORCHESTRA  -  NO LIFEBELTS', NAVY)
    end(s, 'poster_boat')


def mountain():
    s = Sheet('2a2a3c', 5)
    s.shape(round_(330, 330, 170), CREAM, 6)
    s.dots(round_(330, 330, 170), SAND, fade=((280, 300), (460, 440)), dark=.7)
    s.shape([(-20, 700), (120, 470), (190, 540), (330, 250), (430, 430), (480, 380), (700, 690), (700, 960), (-20, 960)], '3f5f7a', 7)
    s.fill([(330, 252), (290, 340), (322, 326), (346, 366), (376, 330), (412, 398), (430, 430)], CREAM)
    s.dots([(330, 252), (430, 430), (480, 382), (700, 690), (420, 700)], fade=((330, 400), (560, 560)), dark=.7)
    s.shape(spline([(-20, 720), (160, 660), (330, 690), (520, 650), (700, 700), (700, 980), (-20, 980)], True), '6a8aa0', 7)
    for x, y, z in ((80, 700, .9), (150, 730, 1.1), (560, 700, 1.), (620, 736, 1.2)):
        for k in range(3):
            s.shape(np.array([(-40 + k * 8, -20 - k * 34), (0, -80 - k * 34), (40 - k * 8, -20 - k * 34)]) * z + (x, y), '27463f', 5)
    s.shape(block(290, 600, 400, 690, 3), BROWN, 6)
    s.shape([(270, 606), (345, 536), (420, 606)], '4d3322', 6)
    s.shape(block(326, 636, 364, 690, 2), 'fbe9a6', 5)
    s.fill([(326, 690), (364, 690), (410, 780), (290, 780)], 'fbe9a6', 110)
    s.shape(spline([(438, 700), (430, 640), (446, 610), (470, 612), (484, 646), (478, 702)], True), INK, 4)
    s.shape(round_(456, 594, 17), INK, 3)
    s.shape(block(434, 578, 480, 588, 3), INK, 2)
    s.words('NOBODY', 330, 70, 106, 'ROCKEB.TTF', RED, shadow=INK)
    s.words('lives up there', 330, 152, 78, 'BRUSHSCI.TTF', CREAM, shadow=INK)
    s.words('SO WHO LIT THE LAMP?', 330, 846, 42, 'ROCKB.TTF', GOLD)
    credits_(s, 902, 'PLEASE DO NOT TELL YOUR NEIGHBOUR THE END')
    end(s, 'poster_mountain')


for f in (rocket_home, ants, ballroom, mountain):
    f()
sheet = Image.new('RGB', (4 * 495, 705))
for i, n in enumerate(('rocket', 'ants', 'boat', 'mountain')):
    sheet.paste(Image.open(os.path.join(HERE, 'work', f'poster_{n}.jpg')).resize((495, 705), Image.LANCZOS), (i * 495, 0))
sheet.save(os.path.join(HERE, 'work', 'sheet2.jpg'), quality=88)
