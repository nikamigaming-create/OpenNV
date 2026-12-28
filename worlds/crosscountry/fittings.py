"""Loose goods, bedding, light fittings and dressing for the room plans.

All coordinates in SLOTS are on measured upper surfaces in the furniture's
local frame. Includes the floor correction for the shelf. Loose goods start
half a unit clear for Havok. Keep bulky pieces off the lower wooden shelves.
"""
from .stalls import THINGS

SMALL=dict(THINGS,book=(0xc5d24,1.5),novel=(0xfc9ba,1.5),pitcher=(0x5b636,.7),
           hose=(0x22111,2.2))

SLOTS={
    'wood':((-67,-10,10),(-31,-11,10),(81,-11,10),
            (-86,-10,36.8),(28,-10,36.8),(54,-11,36.8),
            (-57,-11,62.8),(-30,-11,62.8),(62,-11,62.8),
            (-68,-5,92),(9,-6,92),(42,-8,92),(74,-10,92)),
    'steel':((-21,2,8),(19,-1,8),(24,1,44),(-28,-1,80),(13,2,80),
             (-4,0,116),(28,-1,116),(-26,2,152),(13,0,152)),
    'rack':((0,25,26),(0,-21,26),(-1,22,68.1),(0,-4,68.1),
            (1,-27,108.8),(0,6,108.8),(-1,28,151.1),(0,-9,151.1)),
    'file':((-8,7,128),(6,-12,128)),
    'files':((-57,2,136),(-23,-10,136),(21,5,136),(61,1,136)),
    'crate':((-20,60,101.5),(24,-16,101.5)),
    'stretcher':((-40,-4,69.5),(12,9,69.5),(54,-7,69.5)),
}

LARDER='tin bread tin sugar steak mug bent tin bar pitcher kettle cup empty'
ELECTRIC='bent lever glue switch tin sensor switch empty light'
MEDICAL='bleach water hose book brace glue water saline mug'
POST='novel book bent glue cash book mug pencil novel tin'
GOODS={
    'bunk':'bent tin bar book cup sugar steak ash pack bear pitcher mug light',
    'blood':'bleach hose brace water saline tin water book bleach',
    'relay':ELECTRIC,'odds':'ash whiskey','tow':ELECTRIC,
    'kitchen':LARDER,'water':'bleach tin water switch hose sensor bottle water',
    'seed':'tin bent sugar sugar bread sensor tin book ash mug pitcher kettle tackle',
    'sump':'bent sensor empty lever tin hose bleach switch bottle',
    'farm':'tin tin bread mug novel sugar book tin bar pitcher tackle mug tea',
    'post':POST,'mail':POST,'doctor':MEDICAL,
    'dock':'tin mug book switch bar lever glue tin ash light book drink tackle',
    'lamps':'tin light lever bottle glue empty switch light',
    'hall':'mug book','coal':'tin book tin ball mug novel ash tin bottle bear light sugar pitcher',
    'garage':ELECTRIC,'aid':MEDICAL,'electrical':ELECTRIC,
    'depot':'ash mug','pantry':LARDER,'parish':POST,'infirmary':MEDICAL,'records':POST,
}

BEDS={
    'bed':((0x1f557,43.6,0,30.1,0),(0xe5743,-40,47,36.5,5),(0xe5743,40,43,36.5,-6)),
    'bunk':((0xe5743,2,46,38.4,4),(0xe5743,-1,49,111.5,-3)),
    'cot':((0xe5743,0,48,12.6,-7),),
}

def stock(p,scene):
    goods=GOODS.get(scene,'').split()
    cursor=0
    for name,x,y,yaw in p.furniture:
        def add(obj,u,v,z,ang):
            for _ in range((yaw%360)//90):u,v=v,-u
            p.one(obj,x+u,y+v,z,(yaw+ang)%360)
        if name in BEDS:
            for item in BEDS[name]:add(*item)
        if name not in SLOTS or not goods:continue
        for j,(u,v,z) in enumerate(SLOTS[name]):
            k=goods[cursor%len(goods)]
            cursor+=1
            if name=='stretcher':k=('saline','hose','brace')[j]
            if name=='file' and k not in ('mug','cup','bent','tin','ash','pack','book','whiskey','pencil'):
                k=('tin','pencil')[j]
            if name=='wood' and z<90 and k in ('bear','empty','pitcher','kettle','saline','drink','tea'):
                k='tin'
            if name=='steel' and k in ('kettle','saline'):k='hose' if k=='saline' else 'mug'
            if name=='rack' and z>140 and k in ('pitcher','kettle','drink','empty','tea','bear'):k='tin'
            base,h=SMALL[k]
            turn=(11,-8,3,-14,1,6)[cursor%6]
            if k=='saline':turn=0
            add(base,u,v,z+h+.5,turn)
    for row in DETAILS.get(scene,()):p.one(*row)

# Wires dip between anchor points. Fans replace a fitting, so a shade or
# strand can never be suspended through the rotor.
FAN=0x105175
SHADE=0x1574a
BARE=0x15744
DROP=0x1574b
STRIP=0xb7b80
LAMPS={
    'bunk':(FAN,DROP,BARE),'blood':(SHADE,STRIP,STRIP,STRIP),
    'relay':(BARE,STRIP,DROP),'birthday':(SHADE,FAN),'odds':(FAN,BARE),
    'tow':(STRIP,SHADE,STRIP,BARE),'kitchen':(FAN,BARE,SHADE),
    'water':(STRIP,BARE,STRIP,DROP),'signal':(STRIP,DROP),
    'seed':(SHADE,DROP,FAN),'sump':(DROP,STRIP,STRIP,BARE),
    'farm':(SHADE,BARE,FAN),'post':(STRIP,SHADE,STRIP),
    'board':(DROP,SHADE,BARE),'mail':(SHADE,STRIP,DROP,STRIP),
    'doctor':(SHADE,STRIP,STRIP,DROP),'dock':(BARE,STRIP,DROP),
    'lamps':(BARE,SHADE),'hall':(DROP,SHADE,DROP,SHADE),'coal':(BARE,SHADE),
    'wake':(DROP,),'garage':(STRIP,BARE,SHADE,STRIP),'game':(FAN,BARE,SHADE),
    'aid':(BARE,STRIP,STRIP,SHADE),
}

def fixture(p,scene,j,base,x,y):
    model=LAMPS[scene][j]
    p.one(model,x,y,224 if model==STRIP else 256)
    # These suites are single rooms. The industrial 384-unit lights would
    # wash across the bed and the partition around the bath. For the fan,
    # use a dimmer reflected pool over the table at seated eye height.
    if scene in ('birthday','odds'):
        if model==FAN:
            p.one(0x3cb5,x,y,143)
            return
        base=0x3bf7 if model==SHADE else 0x41f1
    p.one(base,x,y,178 if model==STRIP else 185)

MATS={'bunk':0x140fb5,'birthday':0x3ecc2,'odds':0x3ecc5,'kitchen':0x140fb2,
      'seed':0x140fb3,'farm':0x3ecc3,'board':0xf1f08,
      'lamps':0x140fb4,'hall':0x3ecc3,'coal':0x140fb2,'game':0x140fb5}
def mat(p,scene,x,y,large,rot):
    obj=MATS[scene] if large else 0x231ef if p.industrial else 0x44619
    p.one(obj,x,y,.18,rot)

# Marginalia, bulletin boards, wiring and framed photographs. Attach only
# where the chosen wall kit is solid, clear of the door and equipment.
DETAILS={
    'bunk':((0x56be6,312,622,154),(0x2a503,468,622,128),(0x155cf,-310,57,256)),
    'blood':((0x2555d,214,-102,167,180),(0x155d1,33,396,256),(0x943c3,60,730,256)),
    'relay':((0x943c3,-117,30,256),(0x943c5,-465,120,256),(0x155d1,0,500,256),
             (0x56be6,-293,614,172)),
    'birthday':((0x2a505,367,297,131,90),(0x2a506,367,378,138,90),
                (0x2a515,367,222,131,90),(0x2a503,11,623,164)),
    'odds':((0x9635e,367,112,141,90),(0x155cf,120,490,256)),
    'tow':((0x943c3,-349,284,256),(0x943c5,46,420,256),(0x56be6,-197,870,174)),
    'kitchen':((0x2a506,367,440,144,90),(0x9635e,367,342,151,90)),
    'water':((0x943c3,-59,147,256),(0x943c3,103,723,256),(0x155d1,301,325,256)),
    'signal':((0x943c5,7,68,256),(0x2555d,186,614,166),(0x155cf,-305,91,256)),
    'seed':((0x56be6,-498,-102,154,180),(0x155d1,-346,488,256)),
    'sump':((0x943c3,31,46,256),(0x943c5,141,422,256),(0x155d1,335,599,256)),
    'farm':((0x2a503,-203,1135,143),(0x2a515,222,1135,141),(0x9635e,367,911,143,90)),
    'post':((0x943c3,-286,138,256),(0x2555d,71,614,177),(0x155cf,103,268,256)),
    'board':((0x2a505,245,879,136),(0x2a515,367,519,145,90),(0x56be6,216,-111,159,180)),
    'mail':((0x943c5,22,126,256),(0x155d1,-237,979,256),(0x56be6,428,1126,165)),
    'doctor':((0x56be6,-189,614,166),(0x943c3,-20,136,256),(0x155d1,185,961,256)),
    'dock':((0x943c3,-443,38,256),(0x943c5,0,116,256),(0x2555d,149,614,157)),
    'lamps':((0x2a505,110,623,140),(0x2a503,30,623,134),(0x155d1,-182,340,256)),
    'hall':((0x60a6748,-131,1135,167),(0x56be6,367,379,142,90),(0x2555d,367,619,142,90)),
    'coal':((0x9635e,221,623,165),(0x155d1,-90,83,256)),
    'garage':((0x943c3,328,68,256),(0x943c5,-206,192,256),(0x56be6,54,614,155)),
    'game':((0x2a505,-179,623,172),(0x9635e,-280,623,151),(0x155cf,-23,542,256)),
    'aid':((0x2555d,-205,614,160),(0x943c5,-22,206,256),(0x155cf,120,857,256)),
}
