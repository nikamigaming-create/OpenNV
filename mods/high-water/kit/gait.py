"""How legs walk: a foot on the ground stays where it is while the body goes on over it."""
import numpy as np

from .animal import about, between, times, turned


def opposite(q): return (q[0], -q[1], -q[2], -q[3])


def reach(hip, foot, thigh, shin, bend):
    """Turns of the two parts of a leg so that it ends at ``foot``.

    ``thigh`` and ``shin``: the parts as they lie at rest. ``bend``: the direction in which the joint gives way.
    Gives the turn of the first part, and that of the second as seen from the first.
    """
    way = np.subtract(foot, hip)
    a, b = np.linalg.norm(thigh), np.linalg.norm(shin)
    far = np.clip(np.linalg.norm(way), abs(a - b) + 1e-3, (a + b) * .9995)
    way = way / np.linalg.norm(way)
    aside = np.asarray(bend, float) - way * (way @ np.asarray(bend, float))
    aside /= np.linalg.norm(aside)
    along = (a * a - b * b + far * far) / (2 * far)
    joint = way * along + aside * np.sqrt(max(0., a * a - along * along))
    first = between(thigh, joint)
    second = between(turned(first, shin), way * far - joint)
    return first, times(opposite(first), times(second, first))


def step(phase, stride, lift, planted=.62):
    """Where a foot is, ahead of its middle place and above the ground, and how far it is through its swing (0 on the ground).

    One round of ``phase`` is a whole stride of the body, ``stride`` units long. While planted the foot goes back exactly as fast
    as the body goes ahead.
    """
    phase %= 1.
    half = stride * planted / 2
    if phase < planted: return half - stride * phase, 0., 0.
    swing = (phase - planted) / (1 - planted)
    smooth = swing * swing * (3 - 2 * swing)
    return -half + 2 * half * smooth, lift * np.sin(np.pi * swing) ** 1.5, swing


def level(first, second, pitch=0.):
    """The turn that keeps a foot flat under both parts of its leg, or tips its toes down by ``pitch`` degrees."""
    return times(opposite(times(first, second)), about((1, 0, 0), -pitch))
