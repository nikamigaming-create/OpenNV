"""The freighter's lines: how wide she is at each place along her and each height, where her stem and her stern end.

Metres. s runs along her with the bow at plus, h is the height over the water. She is drawn by eye as a ship of our own.
"""
import numpy as np

KEEL, CHINE, HEAD, FASCIA, DECK, KNUCKLE = -10.0, -6.0, 3.8, 13.7, 15.5, 10.6                  # heights: her keel, the edge of her bottom, the rudder head, the counter's upper edge, her deck, the waist below the flare
TIP, HEEL, CORNER, BREAK, STEM = -98., -76., -61., 60., 91.5                  # her stern's tip, where the counter meets the rudder head, where it meets her side, the forecastle's break, her stem


def line(x, *points):
    p = np.array(points, float)
    return np.interp(x, p[:, 0], p[:, 1])


def smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def breadth(h):
    """Half her breadth amidships: slab sides that lean in a little, and one wide V under water."""
    return line(h, (KEEL, .45), (-9.3, 2.9), (-6.6, 11.5), (CHINE, 12.3), (0, 12.55), (7, 13.05), (DECK, 13.3), (30, 13.3))


def after(h):
    """Where a waterline ends aft, down the stern frame round the screw."""
    return line(h, (KEEL, -61.), (-9.2, -65.), (-8., -67.), (-6.6, -67.2), (-4., -68.), (-1., -70.), (1.4, -73.), (HEAD, HEEL), (30, HEEL))


def stem(h):
    return line(h, (KEEL, 73.), (-9., 75.5), (CHINE, 78.6), (0, 81.2), (KNUCKLE, 85.4), (DECK, 87.8), (22.0, STEM), (40, STEM))


def half(s, h):
    """Half her breadth at a place along her and a height."""
    s, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(h, float))
    run = np.clip((s - after(h)) / line(h, (KEEL, 46), (CHINE, 36), (0, 26), (HEAD, 21), (FASCIA, 15.5), (30, 15.5)), 0, 1)
    entry = np.clip((stem(h) - s) / line(h, (KEEL, 52), (CHINE, 42), (0, 36), (KNUCKLE, 32), (DECK, 30), (18.4, 34.), (22.0, 35.)), 0, 1)
    flare = smooth(s, 36, BREAK) * line(s, (BREAK, 1), (STEM, .12)) * np.clip((h - KNUCKLE) / (18.8 - KNUCKLE), 0, 1.3) * 2.8 * np.clip(entry * 2.6, 0, 1)
    return breadth(h) * (1 - (1 - run) ** 2.3) * (1 - (1 - entry) ** 2.1) + flare


def chine_from(h):
    """Where her side begins aft at a height: at the stern frame below the counter, at the counter's hard edge above."""
    return np.where(np.asarray(h) <= HEAD, after(h), line(h, (HEAD, HEEL), (FASCIA, CORNER), (30, CORNER)))


def deck_half(s):
    """Half the deck's breadth where it hangs over the stern."""
    return line(s, (TIP, 1.5), (-88, 7.7), (-79, 11.9), (-70, 13.15), (CORNER, 13.3)) if np.max(s) <= CORNER else np.where(s <= CORNER, line(s, (TIP, 1.5), (-88, 7.7), (-79, 11.9), (-70, 13.15), (CORNER, 13.3)), half(s, DECK))


def counter(s):
    """The straight diagonal of the counter over the centre line."""
    return line(s, (TIP, FASCIA), (HEEL, HEAD))


def top(s):
    """The upper edge of her side: straight to the forecastle, which stands a deck higher and rises in an arc to the stem."""
    return np.where(np.asarray(s) < BREAK, DECK, line(s, (BREAK, 18.4), (66, 19.15), (72, 20.1), (78, 21.0), (84, 21.6), (STEM, 22.0)))
