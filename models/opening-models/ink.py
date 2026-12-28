"""Drawing in the manner of a 1950s cartoon: flat paint, brush lines that swell, dots for shadow, a little off register."""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, S = 1024, 768, 3
FONTS = 'C:/Windows/Fonts/'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'runtime', 'assets', 'classic', 'films', 'reels')
INK = '1d1917'


def tone(text, alpha=255):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def spline(points, closed=False, each=14):
    """A smooth line through its points."""
    p = np.asarray(points, float)
    n = len(p)
    if n < 3:
        return p
    q = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = q[i:i + 4]
        t = np.linspace(0, 1, each, endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out + ([] if closed else [p[-1:]]))


def turn(points, angle, about=(0, 0), scale=1., move=(0, 0)):
    a = math.radians(angle)
    p = (np.asarray(points, float) - about) * scale
    return np.c_[p[:, 0] * math.cos(a) - p[:, 1] * math.sin(a), p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)] + about + move


def round_(cx, cy, rx, ry=None, angle=0., a0=0., a1=360., n=64):
    t = np.radians(np.linspace(a0, a1, n, endpoint=abs(a1 - a0) < 359.9))
    return turn(np.c_[cx + rx * np.cos(t), cy + (ry or rx) * np.sin(t)], angle, (cx, cy))


def block(x0, y0, x1, y1, r=0.):
    if r <= 0:
        return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    return np.concatenate([round_(x1 - r, y0 + r, r, a0=-90, a1=0, n=9), round_(x1 - r, y1 - r, r, a0=0, a1=90, n=9), round_(x0 + r, y1 - r, r, a0=90, a1=180, n=9), round_(x0 + r, y0 + r, r, a0=180, a1=270, n=9)])


class Sheet:
    def __init__(self, paper='e9dcbc', seed=1):
        self.image = Image.new('RGB', (W * S, H * S), tone(paper)[:3])
        self.draw = ImageDraw.Draw(self.image, 'RGBA')
        self.pick = np.random.default_rng(seed)
        self.move, self.angle, self.size, self.about = np.zeros(2), 0., 1., np.zeros(2)

    def at(self, points):
        return turn(points, self.angle, (0, 0), self.size, self.move)

    def place(self, x=0, y=0, angle=0., size=1.):
        """Where the following drawing goes: its origin, its turn, its size."""
        self.move, self.angle, self.size = np.array([x, y], float), angle, size
        return self

    def fill(self, points, colour, alpha=255):
        self.draw.polygon([tuple(q) for q in self.at(points) * S], fill=tone(colour, alpha))
        return self

    def line(self, points, wide=5., colour=INK, closed=False, swell=.45, taper=True):
        """A brush line: thickest in its middle; wobbles as a hand does."""
        p = self.at(points)
        if closed:
            p = np.concatenate([p, p[:2]])
        gone = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        if gone[-1] < .5:
            return self
        n = max(3, int(gone[-1] / 1.6))
        t = np.linspace(0, gone[-1], n)
        x, y = np.interp(t, gone, p[:, 0]), np.interp(t, gone, p[:, 1])
        k = t / gone[-1]
        phase = self.pick.uniform(0, 6)
        w = wide * self.size ** .6 * (1 + swell * .5 * np.sin(t / 47 + phase) + swell * .25 * np.sin(t / 19 + phase * 2))
        if taper and not closed:
            w = w * np.clip(np.minimum(k, 1 - k) * gone[-1] / (wide * 2.6) + .30, 0, 1)
        r = np.maximum(w / 2, .5)
        dx, dy = np.gradient(x), np.gradient(y)
        m = np.hypot(dx, dy) + 1e-9
        nx, ny = -dy / m * r, dx / m * r
        q = np.r_[np.c_[x + nx, y + ny], np.c_[x - nx, y - ny][::-1]] * S
        self.draw.polygon([tuple(a) for a in q], fill=tone(colour))
        for i in range(0, n, 2):
            self.draw.ellipse([(x[i] - r[i]) * S, (y[i] - r[i]) * S, (x[i] + r[i]) * S, (y[i] + r[i]) * S], fill=tone(colour))
        return self

    def shape(self, points, colour, wide=5., smooth=False, ink=INK):
        p = spline(points, True) if smooth else np.asarray(points, float)
        self.fill(p, colour)
        if wide:
            self.line(p, wide, ink, True)
        return self

    def mask(self, points):
        m = Image.new('L', self.image.size, 0)
        ImageDraw.Draw(m).polygon([tuple(q) for q in self.at(points) * S], fill=255)
        return m

    def dots(self, points, colour=INK, pitch=8.5, dark=.35, fade=None, angle=45):
        """Screen dots inside a shape. fade: from one place to another they grow from nothing to full."""
        q = self.at(points)
        x0, y0 = np.floor(q.min(0) - 2).clip(0)
        x1, y1 = np.minimum(np.ceil(q.max(0) + 2), (W, H))
        if x1 <= x0 or y1 <= y0:
            return self
        x, y = np.meshgrid(np.arange(int(x0) * S, int(x1) * S) / S, np.arange(int(y0) * S, int(y1) * S) / S)
        a = math.radians(angle)
        u, v = (x * math.cos(a) + y * math.sin(a)) / pitch, (y * math.cos(a) - x * math.sin(a)) / pitch
        r = np.hypot(u - np.round(u), v - np.round(v))
        amount = np.full(x.shape, dark)
        if fade is not None:
            f0, f1 = self.at([fade[0], fade[1]])
            way = f1 - f0
            amount = dark * np.clip(((x - f0[0]) * way[0] + (y - f0[1]) * way[1]) / (way @ way), 0, 1)
        on = (r < np.sqrt(amount / math.pi)).astype(np.uint8) * 255
        inside = np.zeros(x.shape, np.uint8)
        cv2.fillPoly(inside, [np.round((q - (int(x0), int(y0))) * S).astype(np.int32)], 255)
        self.image.paste(tone(colour)[:3], (int(x0) * S, int(y0) * S), Image.fromarray(np.minimum(on, inside)))
        self.draw = ImageDraw.Draw(self.image, 'RGBA')
        return self

    def words(self, text, x, y, high, font='BRUSHSCI.TTF', colour=INK, middle=True, angle=0., bounce=0., edge=None, edge_wide=0., shadow=None, spread=0., arch=0.):
        """A line of lettering, each letter set by itself: it may bounce, stand on an arch, have a rim and a drop shadow."""
        f = ImageFont.truetype(FONTS + font, int(high * S))
        steps = [f.getlength(text[:i + 1]) - f.getlength(text[i]) for i in range(len(text))]
        long = f.getlength(text) + spread * S * (len(text) - 1)
        start = -long / 2 if middle else 0.
        layers = ([(shadow, max(3., high * .07), 0)] if shadow else []) + ([(edge, 0., edge_wide)] if edge else []) + [(colour, 0., 0)]
        tilts, lifts = self.pick.normal(0, bounce * 60, len(text)), self.pick.normal(0, bounce * high, len(text))
        up, down = f.getmetrics()
        for c, off, rim in layers:
            sheet = Image.new('L', (int(long + high * S * 3), int(high * S * 4 + abs(arch) * S * 2)), 0)
            mid = np.array([sheet.width / 2, sheet.height / 2])
            for i, letter in enumerate(text):
                if letter == ' ':
                    continue
                cell = Image.new('L', (int(high * S * 3), int(high * S * 3)), 0)
                ImageDraw.Draw(cell).text((high * S, high * S * 1.9), letter, font=f, fill=255, anchor='ls', stroke_width=int(rim * S + (edge_wide * S if shadow and c == shadow else 0)))
                centre = start + steps[i] + spread * S * i + f.getlength(letter) / 2
                k = centre / (long / 2 + 1e-9)
                slope = math.degrees(math.atan(-arch * S * 2 * k / (long / 2))) if arch else 0.
                cell = cell.rotate(-(tilts[i] - slope), center=(high * S + f.getlength(letter) / 2, high * S * 1.9), resample=Image.BICUBIC) if bounce or arch else cell
                px = mid[0] + start + steps[i] + spread * S * i - high * S
                py = mid[1] + high * S * .36 - high * S * 1.9 + lifts[i] * S + arch * S * k * k
                sheet.paste(255, (int(px), int(py)), cell)
            sheet = sheet.rotate(-(angle + self.angle), resample=Image.BICUBIC, expand=True)
            if self.size != 1.:
                sheet = sheet.resize((max(1, int(sheet.width * self.size)), max(1, int(sheet.height * self.size))), Image.LANCZOS)
            cx, cy = (self.at([(x, y)])[0] + off * self.size) * S
            self.image.paste(tone(c)[:3], (int(cx - sheet.width / 2), int(cy - sheet.height / 2)), sheet)
        self.draw = ImageDraw.Draw(self.image, 'RGBA')
        return self

    def rays(self, cx, cy, colour, count=16, start=0., long=1500., share=.5):
        for i in range(count):
            a, b = 2 * math.pi * (i + start) / count, 2 * math.pi * (i + start + share) / count
            self.fill([(cx, cy), (cx + long * math.cos(a), cy + long * math.sin(a)), (cx + long * math.cos(b), cy + long * math.sin(b))], colour)
        return self

    def star(self, cx, cy, r, inner, points, colour, angle=0., wide=4.):
        t = np.radians(np.arange(points * 2) * 180. / points + angle - 90)
        q = np.where(np.arange(points * 2) % 2 == 0, r, inner)
        return self.shape(np.c_[cx + q * np.cos(t), cy + q * np.sin(t)], colour, wide)

    def finish(self, name, frame, grey=False, seed=None):
        """Print: smaller, a little off register, paper grain, dust, edges that fall off as on old film."""
        a = np.asarray(self.image.resize((W, H), Image.LANCZOS), np.float32) / 255
        rng = np.random.default_rng(seed if seed is not None else hash((name, frame)) % 100000)
        a = np.stack([np.roll(a[..., 0], 1, 1), a[..., 1], np.roll(a[..., 2], 1, 0)], -1)
        grain = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), .8) * .032
        blot = cv2.GaussianBlur(np.random.default_rng(7).normal(0, 1, (H, W)).astype(np.float32), (0, 0), 22)
        a = a * (1 + blot[..., None] / np.abs(blot).max() * .035) + grain[..., None]
        x, y = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
        a = a * (1 - .22 * np.clip(x ** 4 * .7 + y ** 4 * .7, 0, 1))[..., None]
        if grey:
            g = a @ np.array([.30, .59, .11], np.float32)
            a = np.repeat(g[..., None], 3, -1) * np.array([1., .985, .955])
        a = a * .955 + .022
        out = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        for _ in range(int(rng.integers(3, 8))):                                # specks and a hair
            q = rng.uniform((0, 0), (W, H))
            cv2.circle(out, (int(q[0]), int(q[1])), int(rng.integers(1, 3)), (235, 228, 210) if rng.random() < .6 else (40, 34, 30), -1, cv2.LINE_AA)
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, f'{name}-{frame}.jpg')
        Image.fromarray(out).save(path, quality=88, subsampling=0)
        return path


def contact(names, path, across=4, wide=480):
    """Many frames on one sheet, to look at."""
    files = [q if os.path.exists(q) else os.path.join(OUT, q + '.jpg') for q in names]
    high = wide * 3 // 4
    sheet = Image.new('RGB', (across * wide, -(-len(files) // across) * high))
    for i, q in enumerate(files):
        sheet.paste(Image.open(q).resize((wide, high), Image.LANCZOS), (i % across * wide, i // across * high))
    sheet.save(path, quality=88)
