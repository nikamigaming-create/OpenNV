"""The two war posters that the opening films show in black and white, drawn with the reels' ink.   python war_posters.py"""
import os
import sys

PLACE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(PLACE)), 'opening-models'))
import ink                                                                    # noqa: E402
import reels                                                                  # noqa: E402
from reels import *                                                           # noqa: E402,F403

ink.OUT = os.path.join(PLACE, 'out')


def paper(wide, high):
    ink.W, ink.H = reels.W, reels.H = wide, high
    return wide, high


def aircraft(s, x, y, size, colour):
    """A heavy bomber seen from below."""
    s.place(x, y, -18, size)
    s.fill(spline([(-120, -4), (-40, -18), (0, -20), (40, -18), (120, -4), (120, 6), (36, 14), (-36, 14), (-120, 6)], True), colour)
    s.fill(spline([(0, -62), (11, -40), (10, 40), (5, 78), (-5, 78), (-10, 40), (-11, -40)], True), colour)
    s.fill(block(-34, 64, 34, 78, 5), colour)
    for q in (-68, -34, 34, 68):
        s.fill(block(q - 5, -34, q + 5, 0, 3), colour)
    s.place()


def torch_and_banner():
    """A worker's fist lifts a torch before the banner, and the sky is full of bombers."""
    w, h = paper(1366, 768)
    s = Sheet('b9b39f', 4)
    s.rays(700, 330, 'cdc7b2', 26, .1)
    for row in range(4):
        for k in range(8):
            aircraft(s, 60 + k * 190 + row * 70, 60 + row * 120 - k * 14, .62 + row * .13, ('8f8b7c', '7d7a6d', '6d6a5f', '5d5a51')[row])
    xs = np.linspace(330, 1240, 60)
    lean = (xs - 330) / 910
    fold = lambda o: 150 + o * .58 - 90 * lean + 48 * np.sin(lean * 7.5 + o * .004) * (.3 + lean)
    for i in range(9):                                                        # a banner with a cog and one star
        s.shape(np.r_[np.c_[xs, fold(i * 78)], np.c_[xs, fold(i * 78 + 78)][::-1]], 'd9d2bb' if i % 2 else '6b3a31', 4)
    for k in range(6):                                                        # the shadows of its folds
        at = .16 + k * .145
        i = int(at * 59)
        s.dots([(xs[i], fold(0)[i]), (xs[min(i + 5, 59)], fold(0)[min(i + 5, 59)]), (xs[min(i + 5, 59)], fold(702)[min(i + 5, 59)]), (xs[i], fold(702)[i])], dark=.55)
    s.shape(np.r_[np.c_[xs[:25], fold(0)[:25]], np.c_[xs[:25], fold(390)[:25]][::-1]], '2b3544', 5)
    cog(s, 508, 268, 74, 12, 8, 'd9d2bb', '2b3544')
    s.star(508, 268, 44, 18, 5, 'd9d2bb', 0, 4)
    limb(s, [(322, 60), (330, 420), (346, 800)], 16, '8a7a55', 6)             # its pole
    s.shape(round_(320, 48, 20), GOLD, 5)
    s.place(690, 560, 0, .84)                                                         # an arm from below, and what it holds up
    sleeve = [(-150, 330), (-104, 118), (-70, 60), (74, 60), (112, 120), (170, 330)]
    s.shape(sleeve, '34424f', 9)
    s.dots(sleeve, fade=((-40, 150), (150, 220)), dark=.9)
    s.shape(block(-86, 26, 90, 82, 14), 'cfc7ae', 8)
    s.shape([(-26, -20), (30, -20), (52, -330), (-46, -330)], '4b4a45', 8)
    s.shape(block(-74, -372, 80, -320, 12), '6d6a60', 8)
    flame = [(0, -610), (58, -520), (44, -470), (92, -500), (104, -420), (62, -372), (-58, -372), (-104, -430), (-72, -520), (-44, -470), (-46, -540)]
    s.shape(flame, 'f3ead0', 8, smooth=True)
    s.shape(np.array(flame) * (.5, .5) + (2, -190), 'fffaf0', 4, smooth=True)
    s.shape([(-70, 40), (-84, -40), (-62, -96), (62, -100), (84, -40), (74, 40)], 'c9a582', 8, smooth=True)
    for i in range(4):
        limb(s, [(-70, -78 + i * 31), (58, -84 + i * 31)], 30, 'c9a582', 6)
    limb(s, [(72, 24), (60, -52), (6, -66)], 30, 'c9a582', 6)
    s.place()
    for x, y, size in ((60, 742, 1.6), (330, 768, 1.9), (1010, 764, 2.0), (1290, 738, 1.7), (700, 800, 2.2)):
        cloud_(s, x, y, size, 'e6e0cd', 6)
    s.finish('poster_torch', 1, grey=True)


def not_our_street():
    """A street that was hit, and what one is to do about it."""
    paper(660, 940)
    s = Sheet('bdb7a4', 5)
    s.rays(330, 470, 'd1cbb7', 20, .3)
    for x, tall, wide in ((40, 330, 120), (178, 250, 96), (470, 280, 104), (590, 390, 130)):   # what stands
        jag = [(x - wide / 2, 640), (x - wide / 2, 640 - tall), (x - wide / 5, 640 - tall + 46), (x, 640 - tall + 12), (x + wide / 4, 640 - tall + 84), (x + wide / 2, 640 - tall + 66), (x + wide / 2, 640)]
        s.shape(jag, '3d3b36', 7)
        for j in range(4):
            for i in (-1, 1):
                s.fill(block(x + i * wide / 5 - 11, 600 - j * 58, x + i * wide / 5 + 11, 632 - j * 58), 'd1cbb7')
    for r, colour in ((130, '4d4a43'), (92, '8d8877'), (50, 'f6f1e0')):        # the burst
        s.star(322, 470, r * 1.25, r * .72, 11, colour, 9, 5)
    heap = spline([(-20, 690), (60, 620), (170, 646), (280, 596), (390, 640), (500, 604), (600, 650), (690, 640), (690, 760), (-20, 760)], True)
    s.shape(heap, '6d6a60', 7)
    s.dots(heap, fade=((300, 610), (300, 760)), dark=.9)
    s.place(440, 676, -13, .9)                                                # somebody's car on its side
    s.shape(spline([(-150, 20), (-146, -26), (-84, -36), (-50, -84), (46, -86), (86, -36), (146, -22), (152, 22)], True), '23221f', 7)
    s.shape([(-40, -44), (-28, -72), (6, -74), (6, -44)], 'bdb7a4', 4)
    s.shape([(18, -44), (18, -74), (40, -72), (64, -44)], 'bdb7a4', 4)
    for x in (-88, 92):
        s.shape(round_(x, 24, 32), INK, 5)
        s.shape(round_(x, 24, 14), 'bdb7a4', 4)
    s.place()
    s.words('THIS STREET', 330, 70, 78, 'ROCKEB.TTF', '23221f', spread=2)
    s.words('could be yours', 330, 166, 96, 'BRUSHSCI.TTF', '3a2d28', angle=-4)
    s.fill(block(0, 752, 660, 940), '1d1c1a')
    s.words('KEEP THE LATHES', 330, 806, 60, 'ROCKEB.TTF', 'f0ead6')
    s.words('TURNING', 330, 880, 74, 'ROCKEB.TTF', 'f0ead6', spread=12)
    s.finish('poster_street', 1, grey=True)


def news_card():
    """The dark card that announces a report from the north."""
    paper(1024, 768)
    s = Sheet('0d0d0d', 6)
    s.line(block(96, 92, 928, 640, 4), 4, 'd8d6cf', closed=True)
    s.words('OUR TROOPS', 512, 236, 92, 'ROCKEB.TTF', 'ece9e0')
    s.words('keep order', 512, 352, 84, 'ROCKB.TTF', 'ece9e0')
    s.words('in the newly joined north', 512, 474, 62, 'ROCKB.TTF', 'ece9e0')
    s.fill(block(300, 616, 724, 668), '0d0d0d')
    s.words('THE WORLD THIS WEEK', 512, 641, 32, 'ROCKB.TTF', 'd8d6cf')
    s.finish('news_night', 1, grey=True)


def end_globe():
    """The world before a bright sky: it opens the cartoon about leaving, and with two words it ends it. All that matters lies in the middle three quarters."""
    paper(1024, 768)
    for frame in (1, 2):
        s = Sheet('7d7d7d', 8)
        s.rays(512, 384, '8b8b8b', 20, .1)
        for x, y, size in ((120, 250, 1.7), (900, 210, 1.9), (250, 560, 2.3), (840, 590, 2.1), (520, 160, 1.4), (60, 420, 1.3), (980, 420, 1.4)):
            cloud_(s, x, y, size, 'cfcfcf', 5)
        s.place(512, 384)
        s.shape(round_(0, 0, 176), 'a9a9a9', 9)
        s.dots(round_(0, 0, 176), fade=((-60, -90), (150, 150)), dark=.9)
        for land in ([(-120, -90), (-50, -140), (30, -128), (24, -70), (-30, -40), (-20, 10), (-70, 40), (-110, 0)], [(20, 10), (90, -30), (150, 10), (120, 80), (60, 130), (30, 80)], [(-90, 90), (-40, 80), (-20, 130), (-60, 150)]):
            s.shape(spline(land, True), 'e0e0e0', 5)
        s.line([(-60, -166), (-34, -96), (-66, -40), (-20, 20), (-44, 70)], 6)   # it has a crack
        s.line([(-34, -96), (10, -70), (40, -84)], 4)
        s.place()
        if frame == 2:
            s.words('THE', 300, 384, 168, 'ROCKEB.TTF', 'f6f6f6', edge='151515', edge_wide=9)
            s.words('END', 724, 384, 168, 'ROCKEB.TTF', 'f6f6f6', edge='151515', edge_wide=9)
        s.finish('leaving_globe', frame, grey=True)


torch_and_banner()
news_card()
end_globe()
not_our_street()
