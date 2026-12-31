"""Kestrel, a two-engine mail plane built from high-wing utility aircraft parts.

Metres, Y forward. The cabin eye is (0, 0, 2.30). Propeller, yoke and
instruments have their own pivots so the flight controls can drive them.
"""
import math


def courier(Build, turn):
    b = Build(77)
    nodes = {}

    # Cabin, glazed nose frame, windscreen posts and engine bearers.
    b.box('hull', (-.94, -1.65, .60), (.94, 1.43, 1.43), .13)
    b.box('rubber', (-.86, -1.42, 1.38), (.86, 1.26, 1.44), .035)
    b.box('hull', (-.94, -1.48, 2.93), (.94, .66, 3.1), .08)
    b.box('leather', (-.32, -.60, 1.43), (.32, .07, 1.56), .04)
    b.box('leather', (-.33, -.62, 1.47), (.33, -.46, 2.17), .05)
    b.box('hull', (-.92, -1.26, 1.4), (.92, -1.13, 3.), .04)
    b.box('tar', (-.86, .70, 1.41), (.86, 1.10, 1.995), .04)
    b.box('rubber', (-.91, .65, 1.93), (.91, 1.13, 2.015), .03)
    for side in (-1, 1):
        x = side * .91
        b.rod('hull', [(x, -1.25, 1.43), (x, -1.25, 2.98), (x, .56, 2.98), (x, 1.12, 1.83),
                       (x, -1.25, 1.83)], .062)
        b.rod('rubber', [(x, .56, 2.94), (x, 1.10, 1.91)], .071)
        b.rod('steel', [(x * .92, .54, 2.89), (side * .46, 1.07, 1.97)], .027)
        b.rod('steel', [(x, -.6, 1.25), (side * 4.15, -.46, 3.02)], .045)
        b.rod('steel', [(x, .8, 1.17), (side * 4.15, -.46, 3.02)], .047)
        b.box('hull', (x - .05, -1.14, 1.18), (x + .05, 1.08, 1.82), .04)
        b.rod('red', [(x * .93, -.26, 1.72), (x * .93, .14, 1.72)], .021)
        # Riveted engine pods and a high wing with a red reconnaissance band.
        engine = 2.23 * side
        mount = (engine, 0, 2.28)
        b.turned('hull', [(0, -1.48), (.26, -1.18), (.49, -.60), (.49, 1.26), (.40, 1.39),
                          (0, 1.39)], mount, turn('x', -90), 24)
        b.turned('red', [(.494, .87), (.494, 1.16)], mount, turn('x', -90))
        b.turned('steel', [(.39, 1.393), (.19, 1.51), (.04, 1.76), (0, 1.77)],
                 mount, turn('x', -90))
        for i in range(8):
            y = .65 - i * .12
            b.rod('rubber', [(engine - .49 * side, y, 2.17), (engine - .47 * side, y, 2.41)], .033)
        blade = Build()
        for i in range(3):
            twist = turn('y', 120 * i)
            blade.box('tar', (-.064, -.019, .13), (.064, .019, 1.12), .015, turned=twist)
            blade.box('yolk', (-.066, -.021, 1.03), (.066, .021, 1.13), .014, turned=twist)
        nodes['LeftProp' if side < 0 else 'RightProp'] = ((engine, 1.54, 2.28), blade)
        b.box('hull', (min(0, side * 7.05), -1.25, 2.9), (max(0, side * 7.05), .79, 3.18), .125)
        b.box('red', (side * 6.48 - .27, -1.26, 2.89), (side * 6.48 + .27, .80, 3.19), .118)
        b.rod('steel', [(x, -.30, 1.), (1.35 * side, -.44, .29)], .07)
        b.turned('rubber', [(0, -.11), (.23, -.11), (.29, -.07), (.29, .07), (.23, .11), (0, .11)],
                 (1.35 * side, -.44, .29), turn('y', 90), 22)
    b.turned('hull', [(0, -5.2), (.19, -5.0), (.38, -3.5), (.78, -1.4)],
             (0, 0, 1.53), turn('x', -90))
    b.box('red', (-.052, -5.4, 1.52), (.052, -4.32, 2.95), .04)
    b.box('hull', (-2.58, -5.22, 1.52), (2.58, -4.54, 1.65), .04)
    b.turned('hull', [(.81, 1.10), (.80, 1.68), (.55, 2.74), (0, 2.84)],
             (0, 0, 1.17), turn('x', -90), 28)
    b.rod('red', [(0, 1.15, 1.999), (0, 1.62, 1.984), (0, 2.68, 1.75)], .027)
    b.rod('steel', [(0, 1.74, 1.01), (0, 1.64, .24)], .055)
    b.turned('rubber', [(0, -.08), (.21, -.08), (.24, -.04), (.24, .04), (.21, .08), (0, .08)],
             (0, 1.64, .24), turn('y', 90))

    # Clock faces, witness marks, speed and height needles. Positive local
    # rotation about Y carries a needle clockwise in the pilot's view.
    for i, x in enumerate((-.59, -.29, 0, .29, .59)):
        place = (x, .686, 1.824)
        b.turned('steel', [(0, -.001), (.125, -.001), (.139, .01), (.139, .03), (0, .03)],
                 place, turn('x', 90), 32)
        b.turned('rubber', [(0, .032), (.119, .032), (.119, .038), (0, .038)],
                 place, turn('x', 90), 32)
        for k in range(-10, 11):
            a = math.radians(13.5 * k)
            b.rod('red' if k >= 8 else 'letters', [(x + r * math.sin(a), .642, 1.824 + r * math.cos(a))
                  for r in (.086 if k % 2 == 0 else .098, .114)], .004, 6)
        needle = Build()
        needle.rod('yolk', [(0, 0, -.015), (0, 0, .093)], .006, 7)
        nodes[('FuelL', 'Airspeed', 'Altimeter', 'Bank', 'FuelR')[i]] = ((x, .630, 1.824), needle)
    stick = Build()
    stick.rod('steel', [(0, .23, 0), (0, 0, 0)], .035)
    stick.rod('rubber', [(-.245, 0, .12), (-.235, 0, -.023), (-.17, 0, -.075), (.17, 0, -.075),
                         (.235, 0, -.023), (.245, 0, .12)], .026)
    stick.box('red', (-.033, -.031, -.029), (.033, .034, .038), .012)
    nodes['Yoke'] = ((0, .39, 1.91), stick)
    return b, nodes
