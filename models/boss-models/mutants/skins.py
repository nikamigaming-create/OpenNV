"""What they are painted with. Green stays green in plain daylight: in every flesh tone there is at least a fifth more green than red."""
from kit import *; from looks import *
TONES = {'marcus': dict(deep=(.020, .034, .011), pale=(.140, .135, .046), worn=(.360, .262, .092), tan=(.250, .172, .058), spot=(.060, .040, .017), cool=(.022, .066, .024), lip=(.270, .092, .066), wart=(.170, .075, .038), sore=(.170, .040, .024)),
         'harry': dict(deep=(.021, .031, .006), pale=(.095, .096, .030), worn=(.300, .212, .070), tan=(.190, .128, .040), spot=(.066, .042, .011), cool=(.022, .050, .018), lip=(.125, .062, .032), wart=(.14, .085, .03), sore=(.170, .032, .02))}
def hide(who):
    t = TONES[who]; s = Mat(who + '_skin'); cup, lip, raw, wart, thick = (s.attr(n) for n in ('cup', 'lip', 'raw', 'wart', 'hide')); wet = s.attr('wet'); taut = s.attr('taut'); big, mid, fine = s.noise(7, 5, .6), s.noise(1.6, 6, .65), s.noise(.35, 4, .6)
    c = s.mix(s.ramp(big, .30, .66), s.mix(.45, t['deep'], t['pale']), t['pale']); c = s.mix(s.mul(s.ramp(s.noise(4.2, 5, .65, warp=.7), .48, .64), .72), c, t['cool']); c = s.mix(s.mul(s.ramp(s.noise(3.1, 6, .7), .54, .64), .66), c, t['spot'])
    c = s.mix(s.mul(s.ramp(mid, .56, .74), .38), c, t['deep']); c = s.mix(s.mul(s.ramp(fine, .60, .75), .35), c, t['worn']); c = s.mix(s.mul(s.ramp(s.noise(.9, 3, .5), .66, .72), .5), c, tuple(v * .6 for v in t['spot']))
    crack = s.ramp(s.cell(1.05, 'DISTANCE_TO_EDGE', at=None), 0., .055, 1., 0.); crack = s.mul(crack, s.ramp(s.noise(2.6, 3), .46, .62)); c = s.mix(s.mul(s.mul(crack, thick), .75), c, tuple(v * .5 for v in t['deep']))
    c = s.mix(s.mul(taut, s.ramp(big, .25, .60, .45, .88)), c, s.mix(mid, t['worn'], t['tan'])); c = s.mix(s.mul(s.ramp(s.noise(8, 4, .55), .50, .62), .55), c, t['tan'])
    dirt = s.ramp(s.add(s.noise(5.5, 6, .7, warp=1.1), s.mul(cup, .10)), .54, .66); c = s.mix(s.mul(dirt, .80), c, tuple(v * .75 for v in t['spot']))
    c = s.mix(s.ramp(cup, .0, .70, 0, .92), c, tuple(v * .28 for v in t['deep'])); c = s.mix(s.ramp(cup, -.9, -.20, .62, 0), c, t['worn']); c = s.mix(s.mul(s.mul(lip, s.ramp(mid, .3, .7, .55, 1.)), .52), c, s.mix(fine, t['lip'], tuple(v * .6 for v in t['lip'])))
    c = s.mix(s.mul(wart, .62), c, s.mix(mid, t['wart'], t['worn'])); c = s.mix(s.mul(raw, s.ramp(mid, .3, .6, .35, .85)), c, t['sore']); c = s.mix(s.ramp(s.ao(2.5), .15, .85, .85, 0), c, tuple(v * .22 for v in t['deep']))
    ro = s.add(.52, s.mul(s.math('SUBTRACT', fine, .5), .5)); ro = s.math('SUBTRACT', ro, s.mul(wet, s.ramp(mid, .35, .60, .12, .36))); ro = s.math('SUBTRACT', ro, s.mul(raw, .2)); ro = s.math('SUBTRACT', ro, s.mul(wart, .10)); ro = s.add(ro, s.ramp(cup, .1, .8, 0, .15))
    n = s.bump(s.cell(.16), .012); n = s.bump(s.noise(.42, 4, .6), .060, n); n = s.bump(s.cell(.55, 'DISTANCE_TO_EDGE'), .040, n); n = s.bump(s.mul(crack, thick), -.070, n); s.done(c, ro, 0., n); return s
def eye(who):
    iris, white = {'marcus': ((.30, .17, .035), (.50, .42, .27)), 'harry': ((.34, .22, .03), (.52, .40, .22))}[who]
    s = Mat(who + '_eye'); f = s.attr('front'); v = s.noise(.35, 6, .7, warp=1.5); c = s.mix(s.ramp(v, .52, .64), white, (.36, .07, .04)); c = s.mix(s.ramp(f, .60, .86, .55, 0), c, (.10, .05, .03)); ring = s.mix(s.ramp(s.noise(.12, 3), .3, .7), iris, tuple(min(1, x * 2.1) for x in iris))
    c = s.mix(s.ramp(f, .815, .845), c, s.mix(s.ramp(f, .83, .87), tuple(x * .25 for x in iris), ring)); c = s.mix(s.ramp(f, .955, .965), c, (.003, .002, .002)); s.done(c, .07); return s
def metal(name, bright, dark, rough=.34, **k):
    """As in the common looks, but kept badly: paint gone dull, soot and old oil in patches, bright only where something rubs."""
    from looks import metal as clean; dim = lambda c, f: tuple(v * f for v in c)
    if k.get('paint'): k['paint'] = dim(k['paint'], .50)
    m = clean(name, dim(bright, .80), dim(dark, .60), rough + .04, worn=k.pop('worn', .5) * .72, rusty=min(1., k.pop('rusty', .25) * 1.25), **k)
    return m
def dull(f): return lambda name, base=None, dark=None, *a, **k: f(name, *[tuple(v * .58 for v in c) for c in (base, dark) if c is not None], *a, **k)
def gear():
    leather, cloth = dull(globals()['leather']), dull(globals()['cloth'])
    return {'iron': metal('iron', (.20, .165, .13), (.035, .026, .02), .42, worn=.35, rusty=.55), 'steel': metal('steel', (.42, .38, .32), (.07, .055, .042), .33, worn=.55, rusty=.3), 'greyplate': metal('greyplate', (.40, .38, .34), (.09, .080, .066), .44, worn=.55, rusty=.30, scratch=1.2, size=1.5, paint=(.235, .240, .225)),
            'orange': metal('orange', (.40, .36, .30), (.075, .052, .036), .40, worn=.5, rusty=.52, scratch=1.6, size=1.3, paint=(.80, .215, .022)), 'green': metal('green', (.36, .34, .30), (.07, .055, .04), .42, worn=.5, rusty=.32, scratch=1.2, size=1.4, paint=(.085, .175, .085)), 'slate': metal('slate', (.36, .35, .33), (.075, .066, .056), .42, worn=.5, rusty=.38, scratch=1.3, size=1.5, paint=(.075, .098, .125)), 'red': metal('red', (.4, .36, .3), (.06, .045, .03), .4, paint=(.33, .022, .012)), 'blue': metal('blue', (.4, .36, .3), (.06, .045, .03), .38, paint=(.03, .06, .20)),
            'rust': metal('rust', (.15, .105, .068), (.030, .017, .010), .58, rust=(.060, .021, .008), worn=.42, rusty=.95, scratch=1.3, size=1.9), 'rustrim': metal('rustrim', (.24, .18, .13), (.055, .032, .020), .45, rust=(.075, .027, .011), worn=.45, rusty=.8, size=1.2), 'brass': metal('brass', (.62, .40, .16), (.09, .065, .03), .30, worn=.62, rusty=.1), 'copper': metal('copper', (.56, .27, .13), (.10, .055, .032), .34, worn=.55, rusty=.12, size=1.2),
            'pipe': metal('pipe', (.38, .36, .32), (.085, .074, .06), .40, worn=.6, rusty=.4), 'rubber': rubber('rubber'), 'black': rubber('black', (.012, .011, .010)), 'hose': rubber('hose', (.022, .072, .070)), 'cup': rubber('cup', (.028, .060, .038)), 'foam': cloth('foam', (.050, .048, .044), (.018, .017, .016), weave=.3), 'wirered': rubber('wirered', (.20, .035, .018)), 'glass': glass(),
            'leather': leather('leather', (.125, .066, .033), (.040, .022, .013), size=1.6), 'leatherdark': leather('leatherdark', (.056, .036, .023), (.019, .013, .009), size=1.6), 'strap': leather('strap', (.095, .045, .023), (.032, .016, .010)), 'wrap': cloth('wrap', (.085, .066, .044), (.035, .027, .018), dirt=.9), 'dial': metal('dial', (.7, .66, .55), (.5, .45, .35), .3, metalness=0., rusty=.02, worn=.9),
            'trouser': cloth('trouser', (.075, .068, .050), (.034, .030, .022), weave=.22, stain=(.055, .038, .022), dirt=.7), 'ragged': cloth('ragged', (.090, .062, .040), (.038, .027, .019), weave=.3, stain=(.05, .032, .02), dirt=.95), 'boot': leather('boot', (.110, .082, .056), (.038, .028, .020), size=1.8), 'solerubber': rubber('solerubber'), 'hair': hair()}
def glass():
    s = Mat('glass'); s.done(s.mix(s.ramp(s.noise(2, 4), .4, .7), (.006, .011, .030), (.016, .028, .062)), s.ramp(s.noise(1.1, 5, .7), .5, .75, .05, .30), 0., s.bump(s.noise(.8, 2), .006)); return s.m
def hair():
    s = Mat('hair'); s.done(s.mix(s.noise(.4, 3), (.008, .007, .006), (.030, .024, .018)), .42); return s.m
