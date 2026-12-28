from labels import *
import math
# the counter's dial: an arc with a scale, 0 to 5
i, d = new(1200, 840)
cx, cy = 600, 760
def ray(a, r0, r1, w): d.line((cx + r0 * math.sin(a), cy - r0 * math.cos(a), cx + r1 * math.sin(a), cy - r1 * math.cos(a)), 255, w)
d.arc((cx - 560, cy - 560, cx + 560, cy + 560), 212, 328, 255, 8); d.arc((cx - 470, cy - 470, cx + 470, cy + 470), 212, 328, 255, 5)
for k in range(51):
    a = math.radians(-56 + 112 * k / 50); ray(a, 560, 610 if k % 10 == 0 else 590 if k % 5 == 0 else 576, 10 if k % 10 == 0 else 5)
    if k % 10 == 0: mid(d, cx + 660 * math.sin(a), cy - 660 * math.cos(a), str(k // 10), font(92))
d.arc((cx - 520, cy - 520, cx + 520, cy + 520), 300, 328, 255, 50)
mid(d, 600, 470, 'COUNTS PER MINUTE', font(52)); mid(d, 600, 540, 'x 1000', font(60)); mid(d, 600, 650, 'BATTERY', font(34)); d.rectangle((520, 680, 680, 700), 255)
keep(i, 'geiger_dial')
# the pick's round gauge: marks all round, numbers below
i, d = new(1000, 1000)
for k in range(60):
    a = math.radians(k * 6); r1, w = (380, 12) if k % 5 == 0 else (415, 6)
    d.line((500 + 450 * math.sin(a), 500 - 450 * math.cos(a), 500 + r1 * math.sin(a), 500 - r1 * math.cos(a)), 255, w)
for k in range(12):
    a = math.radians(k * 30); mid(d, 500 + 325 * math.sin(a), 500 - 325 * math.cos(a), str(k * 5), font(64))
d.ellipse((240, 240, 760, 760), outline=255, width=6)
keep(i, 'pick_dial')
# plates
i, d = new(900, 300)
d.rounded_rectangle((10, 10, 889, 289), 26, outline=255, width=6); mid(d, 450, 70, 'TUMBLER ANALYSER', font(76)); d.line((40, 118, 860, 118), 255, 4)
mid(d, 450, 165, 'MODEL 77', font(54)); mid(d, 450, 235, 'KEEP PROBE CLEAN AND DRY', font(42)); keep(i, 'pick_plate')
i, d = new(1000, 330)
d.rectangle((14, 14, 985, 315), outline=255, width=6); d.rectangle((32, 32, 967, 297), outline=255, width=3)
f2 = ImageFont.truetype('C:/Windows/Fonts/georgiab.ttf', 92); f3 = ImageFont.truetype('C:/Windows/Fonts/georgiai.ttf', 62)
mid(d, 500, 110, 'IN RECOGNITION', f2); mid(d, 500, 215, 'of services to the town', f3); keep(i, 'cup_plate')
i, d = new(1100, 420)
d.rounded_rectangle((12, 12, 1087, 407), 40, outline=255, width=9)
mid(d, 550, 135, 'MASTER', font(160)); mid(d, 550, 290, 'TOOL KIT', font(140)); keep(i, 'kit_plate')
i, d = new(1000, 700)
mid(d, 500, 110, 'FUEL', font(190)); mid(d, 500, 270, 'UNDER PRESSURE', font(84)); mid(d, 500, 380, 'KEEP FROM HEAT', font(84)); d.line((120, 450, 880, 450), 255, 8); mid(d, 500, 530, 'No. 0032', font(110)); mid(d, 500, 640, 'TESTED  21 BAR', font(64)); keep(i, 'tank_stencil')
i, d = new(900, 420)
d.rounded_rectangle((10, 10, 889, 409), 30, outline=255, width=8)
d.polygon(((60, 330), (60, 250), (150, 250), (190, 180), (290, 180), (290, 330)), 255); d.line((230, 200, 330, 90, 420, 160, 400, 260), 255, 24, joint='curve'); d.polygon(((370, 250), (450, 250), (430, 330), (350, 310)), 255)
d.text((500, 60), 'EXCAVATOR', 255, font(74)); d.text((500, 160), 'BOOM CONTROL', 255, font(54)); d.text((500, 240), 'MODULE 422', 255, font(54)); d.text((500, 325), 'SEALED UNIT', 255, font(44)); keep(i, 'dig_badge')
