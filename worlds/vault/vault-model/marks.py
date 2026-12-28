"""Stencils, road signs and dial faces, all drawn here."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F = lambda n, s: ImageFont.truetype('C:/Windows/Fonts/' + n, s)
rnd = np.random.default_rng(8)
def text(d, xy, s, f, fill): d.text(xy, s, fill, f, anchor='mm')
def mask(name, w, h, draw):
    im = Image.new('L', (w, h)); draw(im, ImageDraw.Draw(im)); a = np.array(im.filter(ImageFilter.GaussianBlur(1.1)), 'f4'); Image.fromarray(a.astype('u1')).save(f'art/{name}.png')
def on_arc(im, s, f, r, mid, inside=False):
    """Letters along a circle round the middle; mid in degrees, clockwise from the top."""
    c = im.size[0] / 2; wide = [f.getlength(k) * 1.12 for k in s]; total = sum(wide); at = -total / 2
    for k, w in zip(s, wide):
        a = math.radians(mid) + (at + w / 2) / r * (-1 if inside else 1); at += w; t = Image.new('L', (300, 300)); ImageDraw.Draw(t).text((150, 150), k, 255, f, anchor='mm'); t = t.rotate(-math.degrees(a) + (180 if inside else 0), Image.BICUBIC); x, y = c + r * math.sin(a), c - r * math.cos(a); im.paste(255, (int(x - 150), int(y - 150)), t)
def door(im, d):
    k = 2048 / 3.6; c = 1024; on_arc(im, 'THE LONG HAUL', F('STENCIL.TTF', int(.175 * k)), .805 * k, 27)
    for q in range(10):                                                # witness marks by every bolt
        a = math.radians(18 + 36 * q + 9.5); d.line((c + 1.34 * k * math.cos(a), c - 1.34 * k * math.sin(a), c + 1.46 * k * math.cos(a), c - 1.46 * k * math.sin(a)), 255, 12)
def stripes(im, d):
    w, h = im.size
    for x in range(-h, w + h, h * 2): d.polygon([(x, h), (x + h, h), (x + 2 * h, 0), (x + h, 0)], 255)
def chevron(im, d):
    w, h = im.size
    for i in range(-1, 8): y = i * h // 5; d.polygon([(0, y + h // 5), (w // 2, y), (w, y + h // 5), (w, y + h // 5 + h // 10), (w // 2, y + h // 10), (0, y + h // 5 + h // 10)], 255)
def words(*rows, font='STENCIL.TTF'):
    def draw(im, d):
        w, h = im.size; n = len(rows)
        for i, r in enumerate(rows):
            s = int(h / n * .92); f = F(font, s)
            while f.getlength(r) > w * .96: s -= 2; f = F(font, s)
            text(d, (w / 2, h * (i + .5) / n), r, f, 255)
    return draw
def swing(im, d):
    w, h = im.size
    for i in range(16): d.arc((40, 40, w - 40, 2 * h - 40), 180 + i * 11.25, 180 + i * 11.25 + 7, 255, 34)
def way(im, d):
    w, h = im.size; d.polygon([(w * .5, 10), (w * .86, h * .36), (w * .64, h * .36), (w * .64, h * .60), (w * .36, h * .60), (w * .36, h * .36), (w * .14, h * .36)], 255); f = F('STENCIL.TTF', int(h * .26)); text(d, (w / 2, h * .82), 'WAY OUT', f if f.getlength('WAY OUT') < w * .98 else F('STENCIL.TTF', int(h * .26 * w * .98 / f.getlength('WAY OUT'))), 255)
def tracks(im, d):
    w, h = im.size
    for x0 in (.22, .30, .70, .78):
        for y in range(0, h, 26):
            x = w * x0 + 40 * math.sin(y / h * 2.2); d.polygon([(x - 26, y), (x, y + 12), (x + 26, y), (x + 26, y + 11), (x, y + 23), (x - 26, y + 11)], int(150 + 100 * math.sin(y * .013 + x0 * 9)))
def bricks(name, w, h, back, draw):
    im = Image.new('RGB', (w, h), back); draw(im, ImageDraw.Draw(im)); im.save(f'art/{name}.png')
CREAM, GREEN, RED, BLACK, YEL = (226, 216, 190), (24, 74, 52), (142, 34, 24), (24, 22, 20), (206, 148, 34)
def edge(d, w, h, c, t=14, r=46): d.rounded_rectangle((t * 1.4, t * 1.4, w - t * 1.4, h - t * 1.4), r, outline=c, width=t)
def longhaul(im, d):
    w, h = im.size; edge(d, w, h, CREAM); text(d, (w * .42, h * .36), 'THE LONG HAUL', F('bahnschrift.ttf', 168), CREAM); text(d, (w * .42, h * .70), 'HOME, SOONER OR LATER', F('bahnschrift.ttf', 88), CREAM); x, y = w * .90, h * .5; d.polygon([(x, y - 190), (x + 95, y - 70), (x + 38, y - 70), (x + 38, y + 180), (x - 38, y + 180), (x - 38, y - 70), (x - 95, y - 70)], CREAM)
def lastgas(im, d):
    w, h = im.size; edge(d, w, h, RED, 18); text(d, (w / 2, h * .22), 'LAST GAS', F('ROCKEB.TTF', 168), RED); text(d, (w / 2, h * .55), 'FOR A LONG', F('ROCKB.TTF', 130), BLACK); text(d, (w / 2, h * .79), 'LONG WAY', F('ROCKEB.TTF', 138), BLACK)
def dog(im, d):
    w, h = im.size; edge(d, w, h, BLACK, 14); text(d, (w / 2, h * .16), 'DOG ON', F('bahnschrift.ttf', 150), BLACK); text(d, (w / 2, h * .88), 'DUTY', F('bahnschrift.ttf', 170), BLACK); k = w / 100; P = [(24, 78), (24, 62), (20, 52), (14, 44), (17, 41), (26, 48), (30, 50), (54, 50), (60, 40), (59, 31), (64, 36), (70, 36), (80, 42), (80, 46), (70, 48), (66, 56), (64, 64), (64, 78), (59, 78), (58, 66), (52, 63), (36, 63), (31, 67), (30, 78)]; d.polygon([(x * k, (y - 3) * k * 1.12 + 40) for x, y in P], BLACK)
def miles(im, d):
    w, h = im.size; edge(d, w, h, CREAM)
    for i, (a, b) in enumerate((('ST. LOUIS', '9'), ('TULSA', '386'), ('GALLUP', '1050'), ('NEEDLES', '1480'), ('THE SEA', '1790'))): f = F('bahnschrift.ttf', 104); y = h * (.16 + .17 * i); d.text((w * .08, y), a, CREAM, f, anchor='lm'); d.text((w * .93, y), b, CREAM, f, anchor='rm')
def dial(im, d):
    w, h = im.size; c = w / 2
    for i in range(41): a = math.radians(-225 + i * 6.75); r = .92; q = .78 if i % 5 == 0 else .85; d.line([(c + c * p * math.cos(a), c + c * p * math.sin(a)) for p in (q, r)], BLACK, 9 if i % 5 == 0 else 4)
    d.arc((c * .16, c * .16, c * 1.84, c * 1.84), 0, 45, RED, 26)
    for i in range(5): a = math.radians(-225 + i * 67.5); text(d, (c + c * .58 * math.cos(a), c + c * .58 * math.sin(a)), str(i * 25), F('bahnschrift.ttf', 62), BLACK)
def radio(im, d):
    w, h = im.size
    for i in range(41): x = w * (.06 + .88 * i / 40); d.line((x, h * .5, x, h * (.72 if i % 5 == 0 else .62)), (60, 30, 8), 5)
    for i, s in enumerate(('55', '60', '70', '80', '100', '120', '140', '160')): text(d, (w * (.09 + .117 * i), h * .30), s, F('bahnschrift.ttf', 62), (60, 30, 8))
    d.line((w * .63, 0, w * .63, h), (190, 30, 10), 9)
def chart(im, d):
    """The sea as a chart: a net of lines, depth lines round the land, a rose. Drawn over the land's own outline."""
    from numpy import load
    w, h = im.size; p = load('D:/code/OpenNV/local/map-world/pieces.npz')['Soil|v'][:, :2] * .4; x0, y0, x1, y1 = -2.80, -1.88, 2.96, 1.96; land = np.zeros((h, w), 'u1'); q = np.c_[(p[:, 0] - x0) / (x1 - x0) * w, (y1 - p[:, 1]) / (y1 - y0) * h].astype(int); q = q[(q[:, 0] >= 0) & (q[:, 0] < w) & (q[:, 1] >= 0) & (q[:, 1] < h)]; land[q[:, 1], q[:, 0]] = 1; land = cv2.morphologyEx(land, cv2.MORPH_CLOSE, np.ones((25, 25), 'u1')); far = cv2.distanceTransform(1 - land, cv2.DIST_L2, 5) / w * (x1 - x0)
    wob = cv2.resize(rnd.random((18, 26)).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC) - .5; far = far + wob * .10; out = np.zeros((h, w), 'f4')
    for i, k in enumerate((.05, .13, .24, .38, .56, .78)): out = np.maximum(out, np.clip(1 - np.abs(far - k) / (.0035 if i % 2 else .0055), 0, 1) * (.9 - .08 * i))
    deep = np.clip(far / .75, 0, 1); lines = Image.new('L', (w, h)); g = ImageDraw.Draw(lines); k = w / (x1 - x0)
    for i in range(-8, 9): g.line((w / 2 + i * .4 * k, 0, w / 2 + i * .4 * k, h), 120, 3); g.line((0, h / 2 + i * .4 * k, w, h / 2 + i * .4 * k), 120, 3)
    cx, cy, R = w * .125, h * .875, .20 * k
    for i in range(16): a = math.radians(22.5 * i); L = R * (1 if i % 4 == 0 else .72 if i % 2 == 0 else .5); n = np.array((math.sin(a), -math.cos(a))); s = np.array((-n[1], n[0])); g.polygon([tuple(np.array((cx, cy)) + n * L), tuple(np.array((cx, cy)) + n * R * .16 + s * R * .11), (cx, cy)], 255); g.line([tuple(np.array((cx, cy)) + n * L), tuple(np.array((cx, cy)) - s * R * .11 + n * R * .16), (cx, cy)], 255, 4)
    [g.ellipse((cx - q, cy - q, cx + q, cy + q), outline=230, width=5) for q in (R * .42, R * 1.08)]; text(g, (cx, cy - R * 1.32), 'N', F('ROCKB.TTF', int(R * .42)), 255)
    lines = np.array(lines, 'f4') / 255; out = np.maximum(out, lines * (far > .012)); im.paste(Image.fromarray(np.dstack([out * 255, deep * 255, 0 * out]).clip(0, 255).astype('u1')))
if __name__ == '__main__':
    bricks('chart', 4096, 2730, (0, 0, 0), chart)
    mask('door', 2048, 2048, door); mask('stripes', 2048, 128, stripes); mask('chevron', 1024, 512, chevron); mask('swing', 2048, 1024, swing); mask('way', 1024, 1024, way); mask('tracks', 1024, 2048, tracks)
    mask('boots', 1400, 500, words('WIPE YOUR', 'BOOTS')); mask('fluids', 1200, 300, words('OIL   WATER   AIR')); mask('honk', 1400, 420, words('SOUND HORN')); mask('grease', 1100, 330, words('GREASE FRIDAYS')); mask('load', 1200, 260, words('MAX LOAD: ONE TRUCK')); mask('clear', 700, 150, words('KEEP CLEAR')); mask('table', 1600, 160, words('EVERY ROAD WE KNOW'))
    bricks('longhaul', 1600, 640, GREEN, longhaul); bricks('lastgas', 1024, 760, CREAM, lastgas); bricks('dog', 800, 1000, YEL, dog); bricks('miles', 900, 1150, GREEN, miles); bricks('dial', 512, 512, (214, 204, 172), dial); bricks('radio', 1000, 320, (250, 190, 96), radio)
