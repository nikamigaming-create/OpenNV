"""Counts what pops into a film of a flight.

  python -B pop_report.py <film.mp4> [sheet.jpg]

The motion between two pictures carries the first one over to the second. Land that only comes nearer is found again that way. What was not
there a moment ago is not, and stays as a patch of difference. A patch counts as a pop when it was still missing one picture earlier and is
still there one picture later. What vanishes at once counts too, by the land that shows in its place. It is a yardstick between two films of the same
flight, not a count of objects. It holds for a flight well above the ground. Low down, wires, masts and fences slide across each other and are
marked although nothing popped: look at the pictures there.
"""
import sys

import cv2
import numpy as np

SIZE = (960, 540)
DIFFERENT = 28                  # of 255, how far a pixel is from what the motion foretold
SMALLEST = 60                   # pixels of 960 by 540, about a bush some way off
START = 30                      # pictures while the camera is still being put in its place
cv2.setNumThreads(2)


def pictures(path):
    film = cv2.VideoCapture(str(path))
    while True:
        there, picture = film.read()
        if not there:
            return
        yield cv2.resize(picture, SIZE, interpolation=cv2.INTER_AREA)


def carried(flow_of, start, end):
    """What ``start`` would look like at the time of ``end``, and where that is a guess because something nearer moved away from it."""
    ahead = flow_of.calc(cv2.cvtColor(end, cv2.COLOR_BGR2GRAY), cv2.cvtColor(start, cv2.COLOR_BGR2GRAY), None)
    across, down = np.meshgrid(np.arange(SIZE[0], dtype=np.float32), np.arange(SIZE[1], dtype=np.float32))
    x, y = across + ahead[..., 0], down + ahead[..., 1]
    outside = (x < 0) | (y < 0) | (x > SIZE[0] - 1) | (y > SIZE[1] - 1)
    return cv2.remap(start, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), outside


def apart(one, other):
    return cv2.GaussianBlur(cv2.absdiff(one, other).max(axis=2), (3, 3), 0)


def patches(new):
    count, _, boxes, _ = cv2.connectedComponentsWithStats(new.astype(np.uint8), connectivity=8)
    return [tuple(int(v) for v in boxes[i]) for i in range(1, count) if boxes[i][cv2.CC_STAT_AREA] >= SMALLEST]


def pops(path):
    """For each picture after the first: the patches (x, y, width, height, area) that were not there before and stay."""
    flow_of = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    before = now = None
    for after in pictures(path):
        if before is not None:
            foretold, outside = carried(flow_of, before, now)
            looked_back, gone = carried(flow_of, after, now)
            new = (apart(foretold, now) > DIFFERENT) & (apart(looked_back, now) < DIFFERENT / 2) & ~outside & ~gone
            yield now, patches(new)
        before, now = now, after


def report(path, sheet=None, start=START):
    found, worst = [], []
    for number, (picture, new) in enumerate(pops(path), 1):
        if number < start:
            continue
        area = sum(patch[4] for patch in new)
        found.append((len(new), area))
        if sheet and new:
            worst = sorted([*worst, (area, number, picture, new)], key=lambda item: -item[0])[:6]
    if not found:
        raise ValueError('No pictures')
    whole = SIZE[0] * SIZE[1]
    counts, areas = [n for n, _ in found], [area / whole * 100 for _, area in found]
    if sheet:
        tiles = []
        for _, number, picture, new in worst:
            picture = picture.copy()
            for x, y, width, height, _ in new:
                cv2.rectangle(picture, (x - 3, y - 3), (x + width + 3, y + height + 3), (0, 90, 255), 2)
            cv2.putText(picture, str(number), (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            tiles.append(picture)
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 2) if tiles else []
        if tiles:
            cv2.imwrite(str(sheet), np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]))
    return dict(pictures=len(found), pops=sum(counts), with_pops=sum(n > 0 for n in counts), area_percent=round(sum(areas), 2), worst_percent=round(max(areas), 2))


if __name__ == '__main__':
    print(report(*sys.argv[1:3]))
