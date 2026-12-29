"""The letters of our signs and of the machines: laid out by hand on a grid 14 high, as the middle lines of their strokes."""
import numpy as np

TALL, STEM = 14., 3.5                                                    # height of a letter and width of a stroke
GAP, SPACE = 1., 5.                                                      # between two letters, and between two words

def curve(x, y, wide, high, begins, ends):
    a = np.radians(np.linspace(begins, ends, 25))
    return np.c_[x + wide * np.cos(a), y + high * np.sin(a)]
def bowl(left, low, high, right):
    r = (high - low) / 2
    return np.r_[[(left, low)], curve(right - r, (low + high) / 2, r, r, -90, 90), [(left, high)]]

L, M, R, LOW, HIGH = 1.75, 5., 8.25, 1.75, 12.25                         # middle lines of the strokes at the edges
STROKES = {                                                              # width of the letter, and its strokes; whatever runs over the edge is cut off straight
    'A': (10.4, [[(1.2, -1), (5.2, 14.6)], [(9.2, -1), (5.2, 14.6)], [(3, 4), (7.4, 4)]]),
    'B': (10, [[(L, -1), (L, 15)], bowl(L, LOW, 7.3, 8.25), bowl(L, 7.3, HIGH, 7.8)]),
    'C': (9.8, [curve(5.2, 7, 3.45, 5.25, 48, 312)]),
    'D': (10, [[(L, -1), (L, 15)], np.r_[[(L, LOW)], curve(4.4, 7, 3.85, 5.25, -90, 90), [(L, HIGH)]]]),
    'E': (8.4, [[(L, -1), (L, 15)], [(L, LOW), (9, LOW)], [(L, 7), (7.6, 7)], [(L, HIGH), (9, HIGH)]]),
    'F': (8.2, [[(L, -1), (L, 15)], [(L, 6.6), (7.4, 6.6)], [(L, HIGH), (9, HIGH)]]),
    'H': (10, [[(L, -1), (L, 15)], [(R, -1), (R, 15)], [(L, 7), (R, 7)]]),
    'I': (3.5, [[(L, -1), (L, 15)]]),
    'K': (10.4, [[(L, -1), (L, 15)], [(2.6, 5.4), (9.4, 15.2)], [(4.6, 7.4), (9.6, -1.4)]]),
    'L': (8, [[(L, -1), (L, 15)], [(L, LOW), (9, LOW)]]),
    'M': (12.8, [[(L, -1), (L, 15)], [(11.05, -1), (11.05, 15)], [(1.9, 14.6), (6.4, 4.2), (10.9, 14.6)]]),
    'N': (10.4, [[(L, -1), (L, 15)], [(8.65, -1), (8.65, 15)], [(1.9, 13.6), (8.5, .4)]]),
    'O': (10.4, [curve(5.2, 7, 3.45, 5.25, 0, 360)]),
    'P': (9.8, [[(L, -1), (L, 15)], bowl(L, 5.6, HIGH, 8.05)]),
    'R': (10.2, [[(L, -1), (L, 15)], bowl(L, 6.2, HIGH, 8.05), [(5, 6.4), (8.9, -1)]]),
    'S': (9.6, [np.r_[curve(4.8, 9.75, 3.05, 2.5, 25, 270), curve(4.8, 4.35, 3.05, 2.6, 90, -155)]]),
    'T': (9.6, [[(-1, HIGH), (10.6, HIGH)], [(4.8, -1), (4.8, 13)]]),
    'U': (10, [np.r_[[(L, 15)], curve(5, 5, 3.25, 3.25, 180, 360), [(R, 15)]]]),
    'V': (10.4, [[(.9, 15), (5.2, -.4)], [(9.5, 15), (5.2, -.4)]]),
    'W': (14.4, [[(1.2, 15), (3.9, -.6)], [(3.9, -.6), (7.2, 12.6)], [(7.2, 12.6), (10.5, -.6)], [(10.5, -.6), (13.2, 15)]])}
