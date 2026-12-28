"""The original and ours in one frame: same angle, same height, and both once more in grey at sixty dots. pair.py sprite sequence step 'directions' our-pictures out [eye picture]"""
import sys; from sprsheet import *; from PIL import ImageFilter
H = 640; BG = (120, 120, 130)
def fit(im): b = im.getbbox(); im = im.crop(b); f = (H - 20) / im.height; return im.resize((max(1, int(im.width * f)), H - 20), Image.BICUBIC)
def card(im, w): S = Image.new('RGBA', (w, H), BG + (255,)); S.alpha_composite(im, ((w - im.width) // 2, 10)); return S
def main(name, seq, step, dirs, ours, out, eye=None):
    cols = []
    for d, o in zip(dirs, ours):
        a = fit(pic('sprites/' + name + '.spr', seqname=seq, direction=d, step=step)[0]); b = fit(Image.open(o).convert('RGBA')); w = max(a.width, b.width) + 24; g = []
        for im in (a, b):
            c = card(im, w).convert('L'); c = c.resize((max(1, w * 60 // H), 60), Image.BOX).resize((w, H), Image.NEAREST).convert('RGBA'); g.append(c)
        S = Image.new('RGB', (2 * w, H + H // 2), BG); S.paste(card(a, w), (0, 0)); S.paste(card(b, w), (w, 0)); [S.paste(c.resize((w // 2, H // 2)), (i * w + w // 4, H)) for i, c in enumerate(g)]; cols.append(S)
    if eye: e = Image.open(eye).convert('RGB'); cols.append(e.resize((e.width * (H + H // 2) // e.height, H + H // 2), Image.LANCZOS))
    S = Image.new('RGB', (sum(c.width for c in cols), H + H // 2), BG); x = 0
    for c in cols: S.paste(c, (x, 0)); x += c.width
    S.save(out, quality=92); print(out, S.size)
if __name__ == '__main__': a = sys.argv; main(a[1], a[2], int(a[3]), [int(c) for c in a[4]], a[5].split(','), a[6], a[7] if len(a) > 7 else None)
