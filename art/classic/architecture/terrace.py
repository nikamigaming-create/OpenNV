"""Original terraced entrance, backfill and fire vessel, on a shared ground plane."""

import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import Assembly, finish, material

stone = [
    material("Hewn sandstone", "8c7057"),
    material("Ochre limestone", "936f52"),
    material("Travertine", "8f7968"),
    material("Weathered sandstone", "817064"),
    material("Iron rich stone", "916951"),
]
casing = material("Sandstone coping", "9e835f")
dark = material("Shadowed sandstone", "544338")
basalt = material("Basalt", "39353a")
terracotta = material("Faded red plaster", "8f503a")
verdigris = material("Old mineral pigment", "3a7271")
coal = material("Charcoal", "352820")
iron = material("Hammered iron", "664a39", .52, .48)
copper = material("Copper binding", "ae6b37", .52, .46)
flame = material("Amber glass", "f66413")
rng = random.Random(7388)
gate = Assembly()
height = 1.08
end = 2.16
rise = height/6
step = .48
center = -2.02
pi = math.pi


def masonry(x, y, z, width, tall, depth, count, color=None, bevel=.028):
    spacing = width/count
    x -= width/2
    for i in range(count):
        gate.box(color or rng.choice(stone), (x+spacing*(i+.5), y, z),
                 (spacing-.006, tall-.005, depth), bevel)


# A solid landing continues into the throat. Staggered joints keep adjacent
# treads interlocked. The substructure closes the narrow gaps under the slabs.
gate.box(dark, (-1.20,.34,-2.44), (16.6,1.1,8.98), .06)
for row in range(10):
    masonry(-1.20, .98, end-(row+.5)*.92, 16.58, .20, .918, 18+row%2)
for mid,width in [(-5.89,3.11), (center,3.99), (1.91,3.16)]:
    for i in range(6):
        h = (6-i)*rise
        front = end+step*(i+.5)
        gate.box(dark,(mid,(h-.114)/2,front),(width,h+.088,.472),.013)
        masonry(mid,h-.075,front,width,.15,.486,3+(i%2),bevel=.018)
        if i in (0,5):
            gate.box(casing,(mid,h-.062,front+.239),(width-.075,.027,.018),.005)

# Narrow raking copings between staircase flights, broad battered outer plinths.
for x,w in [(-8.48,2.08),(-4.145,.34),(.157,.35),(4.98,3.0)]:
    for i in range(6):
        h = height+.34-i*rise
        gate.box(rng.choice(stone),(x,h/2-.02,end+step*(i+.5)),(w,h+.04,step),.032)
    gate.box(casing,(x,.99,3.57),(w+.049,.136,3.14),.028,(math.atan(rise/step),0,0))
    gate.box(stone[2],(x,.371,5.128),(w+.064,.742,.69),.046)
    gate.box(casing,(x,.73,5.128),(w+.10,.095,.74),.024)

# Close the underside of the authored upper masonry and form real returns.
for sign in (-1,1):
    x = center+sign*4.89
    gate.box(dark,(x,3.07,-3.47),(5.48,6.14,3.95),.09)
    for j in range(10):
        masonry(center+sign*3.28,height+.21+j*.43,-1.27,2.29,.43,.77,2+j%2)
    # Pilasters, bases and recessed stone door stop. Carving integrated into
    # the mesh reads at both walk-up and tactical camera distances.
    px = center+sign*2.419
    gate.box(stone[2],(px,height+1.65,.153),(.56,3.3,.66),.059)
    for h,depth,width in [(.23,.95,.92),(.502,.808,.75),(2.9,.86,.82),(3.174,.97,1.0)]:
        gate.box(casing,(px,height+h,.216),(width,.28 if h>.29 else .46,depth),.039)
    for i in range(7):
        y = height+.691+.323*i
        gate.box(dark,(px,y,.485),(.365,.298,.076),.016)
        gate.box(terracotta if i%2 else verdigris,(px,y,.528),(.175,.175,.065),.016,(0,0,pi/4))
        gate.disk(casing,(px,y,.567),.046,.041,.006,n=8)
    for i in range(9):
        gate.box(rng.choice(stone),(center+sign*2.273,height+.18+i*.36,-3.80),
                 (.55,.352,7.05),.015)
    for k in range(4):
        x = center+sign*(2.09+k*.52)
        gate.box(stone[(k+1)%4],(x,height+.24,.36),(.5,.481,.54),.02)

# Corbelled, recessed entry with a dogleg at its far end.
gate.box(basalt,(center,height+3.35,-4.16),(4.71,.77,8.14),.02)
gate.box(coal,(center-1.4,height+1.7,-7.46),(6.94,3.4,.53),.03)
for i in range(3):
    depth = -1.2-i*2.05
    gate.box(dark,(center,height+2.88,depth),(4.31,.28,.451),.032)
    for sign in (-1,1):
        gate.box(dark,(center+sign*1.89,height+1.44,depth),(.258,2.88,.46),.025)
        gate.box(stone[3],(center+sign*1.775,height+2.59,depth),(.36,.27,.5),.024)
# Secondary course and aged decorative band beneath the original lintel.
masonry(center,height+3.597,-.12,6.16,.46,.41,9,stone[3])
for i in range(6,17):
    x = center+(i-11)*.52
    gate.box(terracotta,(x,height+3.513,.136),(.515,.22,.14),.007)
    gate.box(casing,(x,height+3.513,.212),(.147,.147,.119),.013,(0,0,pi/4))
    if abs(i-11) > 4:
        gate.box(verdigris,(x,height+3.513,.274),(.071,.071,.031),.006,(0,0,pi/4))
# Buttresses at the sides of the platform. Relief faces break their silhouette.
for x in (-8.33,4.88):
    for i in range(5):
        span = 1.69-i*.13
        gate.box(rng.choice(stone),(x,height+.29+i*.58,1.21-.093*i),(span,.59,1.76-i*.13),.041)
        gate.box(casing,(x,height+.55+i*.58,1.25-.093*i),(span+.065,.103,1.78-i*.13),.019)
    for i in range(2):
        gate.box(terracotta,(x,height+.85+i*.58,1.98-.16*i),(.39,.328,.18),.027,(0,0,pi/4))

# Broken sedimentary layers rising out of the natural backfill behind the
# facade. A broad mass behind each run prevents cracks opening to the sky.
for side in (-1,1):
    for j in range(11):
        x = center + side*(7.35+j*1.71)
        top = rng.uniform(6.4,9.9) + 1.34*math.cos(.79*j)
        z = -4.27 - rng.uniform(0,1.4) - max(j-6,0)*.5
        gate.box(dark,(x,top*.46,z-1.34),(2.39,top*1.03,2.97),.19)
        level = -.12
        while level < top:
            high = min(top-level, rng.uniform(.39,1.39))
            if high < .075: break
            width = rng.uniform(1.9, 3.12)
            reach = rng.uniform(2.4,3.59)
            contour = [(-width*.55,-high*.39),(-width*.23,-high*.60),(width*.33,-high*.57),
                       (width*.54,-high*.31), (width*.43,high*.48),(-width*.25,high*.56),(-width*.5,high*.27)]
            gate.prism(rng.choice(stone),(x+rng.uniform(-.32,.32),level+high*.44,z+rng.uniform(-.41,.4)),
                       contour,reach,min(.077,high*.12), (rng.uniform(-.13,.13),rng.uniform(-.19,.19),rng.uniform(-.12,.12)))
            level += high*.886
            if top-level < .13: break
# Anchor the raised platform against the cliff while retaining the tunnel.
for i in range(16):
    gate.box(rng.choice(stone),(center-8.77+i*1.11,6.1,-4.91),
             (1.22,rng.uniform(2.91,4.61),2.82),.105,(0, rng.uniform(-.15,.15),.05))
gate.export("terrace")

bowl = Assembly()
up = (-pi/2,0,0)
# The feet rest on top of the source plinth. The animation is registered to
# the upper lip by the common scenery adapter at run time.
bowl.disk(basalt,(0,.054,0),.498,.108,.013,n=12,rotation=up)
bowl.disk(iron,(0,.145,0),.385,.128,.018,n=12,rotation=up)
bowl.disk(copper,(0,.22,0),.307,.067,.014,n=24,rotation=up)
bowl.disk(iron,(0,.39,0),.231,.31,.012,n=16,rotation=up)
bowl.lathe(iron,(0,.46,0),[(.139,-.04),(.267,.003),(.472,.115),(.63,.353),(.69,.622),
                          (.652,.677),(.602,.661),(.554,.412),(.345,.247),(.13,.197)],rotation=up)
for y,r in ((.752,.61),(1.053,.696)):
    bowl.lathe(copper,(0,y,0),[(r-.055,-.05),(r,-.044),(r+.021,-.025),(r+.018,.03),(r,.053),(r-.053,.05)],rotation=up)
bowl.disk(coal,(0,1.07,0),.59,.04,.012,rotation=up)
for i in range(22):
    a = i*math.tau/22
    bowl.disk(copper,(math.cos(a)*.651,.89,math.sin(a)*.651),.044,.044,.006,n=8,rotation=(0,pi/2-a,0))
for i in range(56):
    a, r = rng.random()*math.tau, math.sqrt(rng.random())*.51
    bowl.box(coal if i%3 else flame,(math.cos(a)*r,1.092,math.sin(a)*r),(.113,.094,.122),.016,
             (rng.uniform(-.3,.3),a,rng.uniform(-.45,.45)))
bowl.export("standing_brazier",(0,0,9))
finish("terrace")
