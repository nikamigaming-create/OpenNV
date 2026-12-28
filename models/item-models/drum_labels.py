import os, math
from labels import *
i, d = new(1000, 1240)
d.ellipse((30, 30, 970, 970), 255); d.ellipse((92, 92, 908, 908), 0)
def flame(cx, foot, h, w, lean):
    pts = []
    for t in np.linspace(0, 1, 30): pts.append((cx - w * math.sin(math.pi * t ** .62) * (1 - t * .45) + lean * t * t * 60, foot - h * t))
    back = []
    for t in np.linspace(1, 0, 30): back.append((cx + w * math.sin(math.pi * t ** .62) * (1 - t * .75) + lean * t * t * 60, foot - h * t))
    d.polygon(pts + back, 255)
flame(500, 690, 500, 120, 1.0); flame(330, 690, 330, 84, -1.2); flame(672, 690, 360, 84, 1.3)
d.ellipse((455, 520, 545, 690), 0)
for k in range(2):
    y = 740 + k * 66
    d.line([(230 + k * 60 + t * 10, y + 16 * math.sin(t * .42)) for t in range(0, 55 - k * 12)], 255, 34, joint='curve')
mid(d, 500, 1080, 'KEEP SHUT', font(168)); mid(d, 500, 1200, 'LOT 17  200 LITRES', font(58))
keep(i, 'drum_sign')
