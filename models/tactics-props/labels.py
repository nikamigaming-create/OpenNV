"""Drawings of our own that are stencilled on things."""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'work'); os.makedirs(W, exist_ok=True)
def keep(i, n): np.save(f'{W}/{n}.npy', np.asarray(i.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255)
# the brotherhood's sign after our own idea: a cog open to the right, a sword through it, three feathers below
S = 900; i = Image.new('L', (S, S)); d = ImageDraw.Draw(i); c = S / 2
for k in range(9):
    a = math.radians(60 + k * 30); u, v = np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])
    d.polygon([tuple(np.array([c, c - 60]) + u * r + v * s) for r, s in ((225, -42), (300, -30), (300, 30), (225, 42))], fill=255)
d.arc((c - 240, c - 300, c + 240, c + 180), 30, 320, fill=255, width=70)
d.polygon([(c - 26, 60), (c, 14), (c + 26, 60), (c + 22, 560), (c - 22, 560)], fill=255); d.rectangle((c - 120, 560, c + 120, 600), fill=255); d.rectangle((c - 18, 600, c + 18, 720), fill=255); d.ellipse((c - 34, 712, c + 34, 780), fill=255)
for s in (-1, 1):
    for k in range(3): d.polygon([(c + s * 60, 640 + k * 62), (c + s * (400 - k * 70), 520 + k * 84), (c + s * (380 - k * 80), 590 + k * 78), (c + s * 70, 690 + k * 62)], fill=255)
keep(i, 'sign')
def words(n, size, lines):
    i = Image.new('L', size); d = ImageDraw.Draw(i)
    for t, y, h in lines: d.text((size[0] / 2, y), t, font=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', h), fill=255, anchor='mm')
    keep(i, n)
words('crate_words', (900, 500), [('FIELD', 120, 170), ('STORES', 290, 150), ('KEEP DRY', 420, 80)])

# a clock's ring of figures
S = 1024; i = Image.new('L', (S, S)); d = ImageDraw.Draw(i); c = S / 2; k = S / 8.6
F = ImageFont.truetype('C:/Windows/Fonts/timesbd.ttf', 104)
for n, t in enumerate(('XII', 'I', 'II', 'III', 'IIII', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI')):
    p = Image.new('L', (300, 160)); ImageDraw.Draw(p).text((150, 80), t, font=F, fill=255, anchor='mm'); p = p.resize((210, 160)).rotate(-30 * n, expand=True, resample=Image.BICUBIC)
    a = math.radians(30 * n); x, y = c + math.sin(a) * 3.0 * k, c - math.cos(a) * 3.0 * k; i.paste(255, (int(x - p.width / 2), int(y - p.height / 2)), p)
for r in (2.15, 3.62, 3.86): d.ellipse((c - r * k, c - r * k, c + r * k, c + r * k), outline=255, width=7)
for n in range(60):
    a = math.radians(6 * n); d.line([(c + math.sin(a) * r * k, c - math.cos(a) * r * k) for r in (3.62, 3.86)], fill=255, width=14 if n % 5 == 0 else 6)
keep(i, 'clock_face')
# an eagle of our own on a disc: spread wings, looking left, words of our own round it
S = 1400; i = Image.new('L', (S, S)); d = ImageDraw.Draw(i); c = S / 2
def feather(x, y, a, n, w):
    a = math.radians(a); u, v = np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)]); p = np.array([x, y])
    d.polygon([tuple(p + v * w), tuple(p + u * n * .8 + v * w * .9), tuple(p + u * n), tuple(p + u * n * .8 - v * w * .9), tuple(p - v * w)], fill=255); 
for s in (-1, 1):
    for q in range(9): feather(c + s * (90 + q * 34), 640 - q * 26, 90 - s * (-90 - (-62 + q * 13)) if False else (270 + s * (18 + q * 9)), 330 - q * 13, 22)
    for q in range(6): feather(c + s * (70 + q * 40), 600 - q * 24, 270 + s * (30 + q * 10), 170 - q * 8, 21)
    d.polygon([(c + s * 40, 560), (c + s * 200, 470), (c + s * 420, 400), (c + s * 440, 440), (c + s * 210, 600), (c + s * 60, 700)], fill=255)
d.ellipse((c - 105, 500, c + 105, 860), fill=255)
for q in range(7): feather(c + (q - 3) * 24, 830, 270 + (q - 3) * 9, 190 - abs(q - 3) * 14, 20)
d.ellipse((c - 95, 400, c + 55, 545), fill=255); d.polygon([(c - 70, 430), (c - 165, 480), (c - 150, 525), (c - 120, 500), (c - 60, 520)], fill=255); d.ellipse((c - 55, 445, c - 32, 468), fill=0)
for s in (-1, 1):
    for q in (-1, 0, 1): d.line([(c + s * 70, 850), (c + s * (120 + q * 34), 930)], fill=255, width=20)
F = ImageFont.truetype('C:/Windows/Fonts/timesbd.ttf', 104)
small = i.resize((1120, 1120)); i = Image.new('L', (S, S)); i.paste(small, (140, 160)); keep(i, 'eagle_only'); d = ImageDraw.Draw(i)
def ring(text, r, start, step, up):
    for n, t in enumerate(text):
        a = start + n * step; p = Image.new('L', (150, 150)); ImageDraw.Draw(p).text((75, 75), t, font=F, fill=255, anchor='mm'); p = p.rotate(-a if up else 180 - a, resample=Image.BICUBIC); q = math.radians(a)
        i.paste(255, (int(c + math.sin(q) * r - 75), int(c - math.cos(q) * r - 75)), p)
T = 'HALL OF THE FREE STATES'; ring(T, 575, -(len(T) - 1) * 6.2 / 2, 6.2, True)
T = 'LIBERTY AND ORDER'; ring(T, 575, 180 + (len(T) - 1) * 6.2 / 2, -6.2, False)
keep(i, 'eagle')
# lettering for the life belt and the two banners
def line_of(text, font, high, spread=0, rough=0, seed=1):
    F = ImageFont.truetype(font, high); r = np.random.default_rng(seed); w = int(sum(F.getlength(t) + spread for t in text)) + 40; p = Image.new('L', (w, int(high * 1.5))); x = 20
    for t in text:
        q = Image.new('L', (int(high * 1.6), int(high * 1.5))); ImageDraw.Draw(q).text((high * .3, high * .12), t, font=F, fill=255)
        if rough: q = q.rotate(r.uniform(-rough, rough), resample=Image.BICUBIC)
        p.paste(255, (int(x - high * .3), int(r.uniform(-rough, rough) * high * .01)), q); x += F.getlength(t) + spread
    return p
B = 'C:/Windows/Fonts/'
S = 1200; i = Image.new('L', (S, S))
for text, turn in (('R.M.S. TITANIC', 180), ('SOUTHAMPTON', 0)):
    F = ImageFont.truetype(B + 'timesbd.ttf', 96); w = [F.getlength(t) + 10 for t in text]; whole = sum(w); a = -whole / 2; r = 478
    for t, k in zip(text, w):
        q = Image.new('L', (150, 150)); ImageDraw.Draw(q).text((75, 75), t, font=F, fill=255, anchor='mm'); g = (a + k / 2) / r + math.radians(turn); q = q.rotate(-math.degrees(g), resample=Image.BICUBIC)
        i.paste(255, (int(S / 2 + math.sin(g) * r - 75), int(S / 2 - math.cos(g) * r - 75)), q); a += k
keep(i, 'belt_words')
def banner(lines, name, W, H, leaf):
    i = Image.new('L', (W, H)); d = ImageDraw.Draw(i)
    for n, (t, y, h) in enumerate(lines):
        p = line_of(t, B + 'comicbd.ttf', h, 6, 5, n + 3); k = min(1, (W * .9) / p.width); p = p.resize((int(p.width * k), p.height)); i.paste(255, (int((W - p.width) / 2), y), p)
    keep(i, name); i = Image.new('L', (W, H)); d = ImageDraw.Draw(i); cx, cy, s = leaf
    half = [(0, -1.0), (.16, -.66), (.36, -.74), (.30, -.34), (.56, -.60), (.64, -.44), (.98, -.48), (.86, -.18), (1.0, -.04), (.56, .30), (.62, .46), (.10, .40), (.07, .92)]
    d.polygon([(cx + x * s, cy + y * s) for x, y in half + [(-x, y) for x, y in half[::-1]]], fill=255); keep(i, name + '_leaf')
banner([('CANADIAN', 40, 210), ('PEOPLES', 960, 200), ('FRONT', 1220, 200)], 'banner_tall', 1000, 1540, (500, 640, 290))
banner([("PEOPLES FRONT", 60, 190), ('OF CANADA', 640, 200)], 'banner_wide', 1800, 920, (900, 470, 190))
