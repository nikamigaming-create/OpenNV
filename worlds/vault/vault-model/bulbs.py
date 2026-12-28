"""Where the bulbs of each channel letter sit: along the middle of its strokes. Places as parts of the letter's own box."""
import json, numpy as np

SIGN = [('O', 'ROCKEB.TTF'), ('p', 'COOPBL.TTF'), ('e', 'ariblk.ttf'), ('n', 'ROCKB.TTF'), ('N', 'impact.ttf'), ('V', 'ariblk.ttf')]
if __name__ == '__main__':
    import cv2; from PIL import Image, ImageDraw, ImageFont
    out = []
    for letter, font in SIGN:
        f = ImageFont.truetype('C:/Windows/Fonts/' + font, 700); l, t, r, b = f.getbbox(letter); im = Image.new('L', (r - l + 40, b - t + 40)); ImageDraw.Draw(im).text((20 - l, 20 - t), letter, 255, f)
        far = cv2.distanceTransform(np.array(im), cv2.DIST_L2, 5); h, w = far.shape; big = cv2.dilate(far, np.ones((25, 25))); mid = (far > big * .93) & (far > 22); ys, xs = np.nonzero(mid); order = np.argsort(-far[ys, xs]); taken = []
        for k in order:
            p = np.array((xs[k], ys[k]))
            if all(np.hypot(*(p - q)) > 84 for q in taken): taken.append(p)
        out.append([[float((x - 20) / (w - 40)), float(1 - (y - 20) / (h - 40))] for x, y in taken]); print(letter, len(taken))
    json.dump(out, open('out/bulbs.json', 'w'))
