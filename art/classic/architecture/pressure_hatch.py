"""Original rolling pressure hatch, jamb and runner, in their shared local frame."""

import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

plate = material("Oxidized steel", "767977", .42, .66)
titanium = material("Bright chamfer", "bec3b8", .72, .47)
enamel = material("Faded army paint", "778074", .18, .82)
brass = material("Phosphor bronze", "bd8554", .6, .47)
oxide = material("Red oxide", "924430", .4, .65)
rubber = material("Graphite gasket", "282526", .14, .9)
dark = material("Cast iron", "434a47", .43, .59)
safety = material("Safety ochre", "e0a946", .14, .8)
lamp = material("Amber glass", "ffa336", 0, .24)
tau = math.tau

rim = Assembly()
# Segments from the circular throat to the outer perimeter. Leave the actual
# aperture through the entire frame, including the shadow and pick geometry.
height = 1.53
r = 1.24
for sign in (-1,1):
    for i in range(16):
        theta0 = (i/16 - .5)*math.pi
        theta1 = ((i+1)/16 - .5)*math.pi
        x, y = math.cos(theta0)*r*sign, math.sin(theta0)*r
        x1, y1 = math.cos(theta1)*r*sign, math.sin(theta1)*r
        rim.prism(enamel,(0,height,1.69),[(x,y),(x1,y1),(1.66*sign,y1),(1.66*sign,y)],.79)
    for top in (-1,1):
        rim.box(dark,(sign*.83,height+top*1.385,1.68),(1.66,.29,.8),.017)
    # Main armor, the side recess and layered running rails.
    extent = 3.94 if sign > 0 else 5.05
    w = extent-1.63
    mid = (1.63+w/2)*sign
    rim.box(plate,(mid,1.59,1.71),(w,3.18,.77),.044)
    for h in (.81,2.38):
        rim.box(enamel,(mid,h,2.07),(w-.06,1.19,.23),.047)
        for i in range(4):
            for side in (-1,1):
                rim.disk(titanium,(mid+w*(i/4-.375),h+side*.49,2.198),.042,.028,.005,n=6)
    for h in (1.42,1.68):
        rim.box(dark,(mid,h,2.128),(w-.05,.128,.1),.016)
        rim.box(brass,(mid,h,2.18),(w-.09,.034,.045),.008)
    edge = sign*extent
    rim.box(dark,(edge,1.77,2.05),(1.07,3.61,3.55),.075)
    rim.box(enamel,(edge,1.77,3.77),(.8,3.27,.26),.043)
    for k in range(8):
        rim.box(plate,(edge, .49+k*.338, 3.90),(.7,.266,.093),.018)
        rim.box(dark,(edge, .49+k*.338, 3.96),(.5,.071,.06),.012)
    rim.box(rubber,(edge,3.14,3.88),(.59,.28,.13),.033)
    for k in range(3):
        rim.box(lamp,(edge+.161*(k-1),3.14,3.97),(.108,.134,.044),.009)
    rim.box(plate,(sign*3.55,1.5,.48),(.53,3.,1.92),.054)
rim.box(plate,(-.55,3.3,1.78),(9.95,.53,1.51),.082)
rim.box(dark,(-.55,3.31,2.55),(8.2,.34,.19),.036)
for i in range(25):
    rim.box(enamel,(-4.37+i*.32,3.31,2.63),(.27,.28,.076),.011)
# Stepped throat and roller bearings. The low sill is deliberately walkable.
rim.lathe(dark,(0,height,2.083),[(1.185,-.88),(1.34,-.88),(1.56,-.22),(1.57,.073),(1.46,.1),(1.26,.12),(1.185,.01)])
rim.lathe(oxide,(0,height,2.14),[(1.29,-.03),(1.47,-.03),(1.47,.071),(1.44,.106),(1.32,.106)])
for i in range(24):
    a = i*tau/24
    rim.disk(brass,(math.cos(a)*1.369,height+math.sin(a)*1.369,2.245),.046,.043,.007,n=8)
rim.box(dark,(-.48,.005,2.28),(9.79,.16,3.84),.044)
for i in range(37):
    rim.box(plate,(-5.11+i*.25,.088,2.21),(.242,.056,3.59),.012)
for z in (2.93,3.93):
    rim.box(rubber,(-.55,.117,z),(9.16,.057,.348),.008)
    for i in range(24):
        rim.box(safety,(-4.94+i*.381,.152,z),(.171,.012,.328),.003,(0,.43,0))
rim.export("pressure_jamb")

wheel = Assembly()
wheel.disk(dark,(0,0,0),1.284,.593,.055,n=80)
wheel.lathe(oxide,(0,0,0),[(1.04,-.302),(1.28,-.317),(1.321,-.25),(1.321,.24),(1.27,.314),(1.035,.314)],n=80)
for i in range(16):
    a = (i+.5)*tau/16
    wheel.box(oxide,(math.cos(a)*1.329, math.sin(a)*1.329,0),(.299,.281,.616),.038,(0,0,a))
    wheel.box(plate,(math.cos(a)*1.441, math.sin(a)*1.441,0),(.076,.22,.58),.016,(0,0,a))
for sign in (-1,1):
    wheel.disk(plate,(0,0,.319*sign),1.135,.122,.039,n=80)
    wheel.lathe(titanium,(0,0,.351*sign),[(.96,-.05),(1.144,-.05),(1.114,.053),(.994,.053)],n=80)
    wheel.disk(enamel,(0,0,.38*sign),.928,.056,.014,n=80)
    for i in range(32):
        a = i*tau/32
        wheel.disk(dark,(math.cos(a)*1.04,math.sin(a)*1.04,.405*sign),.031,.029,.004,n=6)
    for i in range(6):
        a=i*tau/6
        wheel.box(dark,(math.cos(a)*.587,math.sin(a)*.587,.413*sign),(.51,.086,.03),.012,(0,0,a))
    wheel.disk(rubber,(0,0,.423*sign),.35,.058,.016)
    wheel.disk(brass,(0,0,.465*sign),.316,.086,.021,n=12)
    wheel.disk(plate,(0,0,.518*sign),.241,.052,.013,n=8)
    wheel.disk(dark,(0,0,.556*sign),.12,.036,.008,n=6)
wheel.export("pressure_wheel",(0,height,2.48))
finish("pressure_hatch")
