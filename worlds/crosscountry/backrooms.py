"""Local scenes off the main street. Each footprint is checked with the same
clearance and threshold flood as the eight story locations.
"""
from .places import Plan,section,PROPS,Target
from .waysides import SHOPS,key,address
from .effects import FINDS,lock
from .records import ref
from .stalls import clutter,LOCAL

# Wall kits run south to north. The front door is always (0,-110).
# Each tuple is left bay, right bay and depth in 256-unit modules.
BAYS={
    'bunk':((-1,2,3),),'blood':((-1,1,3),(-1,1,2)),
    'relay':((-2,1,3),),'birthday':((-1,1,3),),'odds':((-1,1,3),),
    'tow':((-2,1,4),),'kitchen':((-1,1,3),),'water':((-2,1,3),(-1,1,2)),
    'signal':((-1,1,3),),'seed':((-2,1,3),),'sump':((-1,2,4),),
    'farm':((-1,1,3),(-1,1,2)),'post':((-1,2,3),),'board':((-1,1,4),),
    'mail':((-1,1,3),(-1,2,2)),'doctor':((-1,2,3),(-1,1,2)),
    'dock':((-2,1,3),),'lamps':((-1,1,3),),'hall':((-1,1,5),),
    'coal':((-1,1,3),),'wake':((-1,1,4),),'garage':((-2,2,3),),
    'game':((-1,1,3),),'aid':((-1,1,3),(-1,1,2)),
}

SIZES={'stool':(21,21),'student':(20,21),'plastic':(26,26),'urban':(65,28),
       'rest':(65,25),'usable':(21,23),'dustbin':(21,21),'ashcan':(24,21),
       'vendo':(46,36),'ammo':(14,22),'heater':(33,31)}
WARM,COOL,EMBER,WHITE=0x3bf5,0x3995,0x3c73,0x20f73

class SidePlan(Plan):
    def __init__(self,r,ix):
        self.ix=ix
        self.story=FINDS[r.number-1][ix]
        item=SHOPS[r.number-1][ix]
        self.begin(r,address(r,ix),key(r,ix),item.interior in (
            'blood','relay','tow','water','signal','sump','post','mail','doctor','dock','garage','aid'))
        row=0
        bays=BAYS[item.interior]
        for j,(l,h,d) in enumerate(bays):
            section(self,self.industrial,l,h,row,d,j+1<len(bays))
            row+=d
        self.end=(row-1)*256
        self.scene=item.interior
        SCENES[item.interior](self)
        from .fittings import stock
        stock(self,self.scene)
        if 'Effects' not in self.points or self.counter>=0x300:raise ValueError(item.name)
    def goods(self,x,y,rot=0):
        if 'Effects' in self.points:raise ValueError(self.k)
        tag=self.story.prop
        z=PROPS[tag][1]
        a,b,w,h=self.footprint(tag,x,y,rot)
        look={'duffel':19,'parts':17,'box':21,'case':24,'locker':64,'file':74}[tag]
        self.points['Effects']=Target('Effects',(a,b),(w,h),(x,y,z,rot),look)
        self.fixed+=ref(self.i+6,self.i+5,(x,y,z),rot,persist=True,
                        name=self.k+'Effects',extra=lock(self.r,self.ix))
    def fixture(self,tag,x,y,yaw=0):
        obj,z=LOCAL[tag]
        w,h=SIZES[tag]
        if yaw%180:w,h=h,w
        self.solids.append((tag,(x-w,x+w,y-h,y+h)))
        self.one(obj,x,y,z,yaw)
    def layout(self,x,y,rot,items):
        # Rotate every object about its support. Desk and table have
        # different actual shelf heights even though their bounds coincide.
        items=items.split()
        table=len(items)==3
        self.prop('table' if table else 'desk',x,y,rot)
        def at(obj,dx,dy,z,yaw):
            for _ in range((rot%360)//90):dx,dy=dy,-dx
            self.one(obj,x+dx,y+dy,z,(rot+yaw)%360)
        clutter(at,items,table)
    def lamps(self,*items):
        from .fittings import fixture
        for j,(base,x,y) in enumerate(items):fixture(self,self.scene,j,base,x,y)
    def rugs(self,x,y,large=False,rot=0):
        from .fittings import mat
        mat(self,self.scene,x,y,large,rot)


def bunk(p):
    # A night crew sleeps by the lockers. The day shift has pushed two
    # tables together for breakfast and commandeered the spare mattress.
    for x in (-286,-111,110):
        p.prop('bunk',x,494)
    p.fill(('cot',531,477),('lamp',441,529),('locker',-301,159,90),
           ('locker',-301,40,90),('bench',-304,309),('case',-126,-42,90),
           ('water',318,-45),('wood',478,-36,180),('bucket',280,537))
    p.layout(304,181,90,'kettle mug bread')
    p.layout(304,277,90,'tin tea mug')
    p.fixture('student',397,171,270)
    p.fixture('usable',397,287,270)
    p.fixture('stool',202,209)
    p.fixture('vendo',176,-31,180)
    p.goods(203,533)
    p.rugs(13,235,True)
    p.one(0x211bd,-362,332,143,270)
    p.spill((-208,65),(220,93),(447,26))
    p.lamps((WARM,313,222),(COOL,-170,266),(WARM,390,459))

def blood(p):
    p.fixture('urban',-291,142,90)
    p.fixture('urban',-291,304,90)
    p.layout(218,64,0,'saline pencil forms mug bleach')
    p.fixture('plastic',245,-25)
    p.fill(('stretcher',-173,470),('oxygen',-301,518),('water',-238,-36),
           ('divider',118,316,90),('cot',256,411),('bucket',311,190),
           ('cold',-231,1015),('lungs',291,1002),('lungs',203,1002),
           ('steel',-309,788,90),('box',295,752))
    p.goods(-127,747,180)
    p.layout(182,740,180,'saline brace water')
    p.one(0x70160,356,345,148,90)
    p.spill((-155,120),(-80,825))
    p.lamps((WARM,127,99),(WHITE,-137,384),(COOL,210,435),(COOL,-176,892))
    p.light(EMBER,197,976,110,False)

def relay(p):
    p.fill(('board',-543,244),('compressor',-320,505),('drum',-528,536),
           ('feed',-62,535),('feed',37,535),('engine',277,525),
           ('panel',296,366),('tape',295,233),('steel',-447,-32,180),
           ('tool',269,-27,180),('tires',161,-24),('box',-561,3))
    p.desk(-268,217,90,'ham')
    p.fixture('stool',-165,238)
    p.layout(29,336,0,'switch glue wrench')
    p.goods(303,100,90)
    p.rugs(125,201)
    p.one(0x89f7e,357,359,148,90)
    p.spill((-370,52),(-135,352),(227,409))
    p.lamps((WARM,-276,270),(COOL,162,447),(WHITE,224,72))

def birthday(p):
    p.fill(('bed',-229,279),('lamp',-307,114),('couch',290,311,270),
           ('wall',-159,551),('toilet',-228,568),('bath',-305,504),
           ('chair',126,492,180),('box',-289,-33))
    p.layout(218,109,0,'drink sugar empty')
    p.layout(-43,303,90,'bear ball cash')
    p.fixture('student',39,256,270)
    p.fixture('stool',33,370)
    p.goods(-131,-25,90)
    p.rugs(15,174,True,90)
    p.one(0x211bd,-362,281,160,270)
    p.one(0x63984,207,619,139)
    p.spill((42,453),(250,516))
    p.lamps((WARM,-97,322),(WARM,195,150))
    # Room Three still has power. The standing lamp is the same height
    # as the one in Eight, with the hot spot just below its shade.
    p.light(0x41ee,-307,114,135,False)
    p.light(0x5f99f,-210,532,159,False)

def odds(p):
    p.fill(('cot',-306,292),('lamp',-287,159),('wall',-159,551),
           ('bath',-305,504),('toilet',-228,568),('chalk',200,526),
           ('file',308,497),('chair',46,194,90))
    p.layout(172,226,0,'cash ash whiskey cash pack')
    p.fixture('student',186,103)
    p.fixture('stool',294,215)
    p.fixture('plastic',152,357,180)
    p.layout(-156,45,90,'mug forms pencil')
    p.goods(283,-35,180)
    p.rugs(148,244,True)
    p.one(0x63984,-362,223,145,270)
    p.spill((-56,340),(101,455),(303,42))
    p.lamps((WARM,165,223),(COOL,-221,381))
    p.light(0x41ee,-287,159,135,False)
    p.light(0x5f9a7,-208,542,161,False)

def tow(p):
    p.fill(('hulk',74,588,180),('chassis',-85,160),('fork',-120,264))
    p.fill(('cutter',-474,652),('engine',-561,804),('tool',-206,793),
           ('crate',-527,380),('tires',-375,348),('tires',-342,247),
           ('rack',-564,127),('parts',-518,37),('tires',-449,72),
           ('steel',-250,-37,180),('panel',311,285),('drum',270,440),
           ('drum',283,539),('chalk',-167,443),('water',303,-30),
           ('box',135,774),('bench',-231,183))
    p.layout(225,92,0,'glue lever tin switch mug')
    p.fixture('plastic',149,-23)
    p.fixture('ammo',41,790,90)
    p.goods(263,783)
    p.one(0x89f82,-360,-101,144,180)
    p.rugs(-145,702)
    p.spill((-412,186),(-377,524),(176,442),(40,187))
    p.lamps((WHITE,-231,642),(WARM,-385,216),(COOL,145,180),(WARM,169,685))


def kitchen(p):
    p.fill(('cold',-225,515),('stove',-31,456),('rack',-319,103),
           ('lamp',290,24),('bucket',-286,286),('water',-298,-37),
           ('couch',288,436,270),('file',181,-35),('duffel',-153,-32))
    p.layout(144,531,0,'pan kettle bread')
    p.layout(-103,235,0,'mug drink forms')
    p.fixture('student',-117,140)
    p.fixture('usable',-134,342,180)
    p.fixture('stool',-205,234)
    p.goods(301,217,270)
    p.rugs(-110,222,True)
    p.desk(183,182,270,'ham',drink=False)
    p.one(0x63984,-361,331,144,270)
    p.spill((95,366),(76,21))
    p.lamps((WARM,-134,174),(COOL,-169,449),(WARM,169,383))

def water(p):
    p.fill(('pump',-410,399),('engine',-547,166),('panel',-215,434),
           ('dial',-259,-14,180),('drum',-465,32),
           ('drum',-369,92),('drum',-555,49),('water',306,-14),
           ('stretcher',246,506),('oxygen',302,387),('tool',256,102,270),
           ('rack',-301,844),('feed',-197,1024),('feed',-71,1024),
           ('cutter',235,987),('drum',-304,1021),('box',166,747),
           ('bucket',-185,743))
    p.fixture('heater',-457,130)
    p.fixture('heater',283,748)
    p.goods(39,1044,90)
    p.layout(149,323,0,'sensor tin switch')
    p.one(0x89f7e,357,413,149,90)
    p.spill((-236,168),(28,370),(189,917),(-387,209))
    p.lamps((COOL,-384,225),(WARM,125,179),(WHITE,-111,452),(WHITE,48,913))
    p.light(EMBER,-458,126,107,False)

def signal(p):
    p.fill(('board',-292,295),('panel',306,232),('dial',-183,513),
           ('dial',18,513),('chair',40,391),('tape',277,502),
           ('water',-294,-18),('case',138,-32,90),('bench',-140,98))
    p.layout(147,186,270,'camera forms sensor pencil ash')
    p.fixture('stool',212,192)
    p.goods(279,-34,180)
    p.rugs(-111,373)
    p.one(0x24478,356,176,139,90)
    p.spill((223,377),(-148,297))
    p.lamps((WHITE,166,161),(COOL,-130,312))
    p.light(EMBER,-189,443,133,False)

def seed(p):
    p.fill(('chalk',-390,514),('cold',-518,106,90),('column',-240,264),
           ('rack',-568,407),('rack',-568,277),('stove',251,289,90),
           ('wood',151,555),('crate',-249,37,90),('crate',-120,516,90),
           ('case',114,-42,90),('steel',286,126,270))
    p.layout(-406,309,90,'kettle tin pan')
    p.layout(81,286,0,'forms pencil bent cash sugar')
    p.fixture('student',34,176)
    p.fixture('stool',143,192)
    p.fixture('dustbin',297,-31)
    p.goods(-280,-42,180)
    p.rugs(27,272,True)
    p.one(0x63984,355,412,143,90)
    p.spill((-420,407),(-48,326),(219,131))
    p.lamps((WARM,-397,193),(COOL,-137,409),(WHITE,141,238))

def sump(p):
    p.fill(('compressor',245,763),('drum',519,765),('drum',455,685),
           ('pump',372,282),('board',-293,243),('dial',-213,741),
           ('cutter',-146,483),('engine',547,477),('parts',-263,-29),
           ('tool',219,-28,180),('steel',501,-32,180),('water',-123,-36),
           ('column',116,260),('bucket',-314,563),('rack',552,581))
    p.layout(159,524,90,'wrench lever tin')
    p.fixture('stool',261,511)
    p.fixture('ammo',543,77)
    p.goods(-45,794)
    p.rugs(-171,625)
    p.one(0x89f84,378,-101,149,180)
    p.spill((-162,275),(-12,533),(374,518),(418,139),(120,53))
    p.lamps((WARM,-54,142),(COOL,441,302),(WHITE,-173,531),(WARM,253,616))

def farm(p):
    p.fill(('stove',-246,458),('cold',220,510),('steel',-301,173,90),
           ('couch',293,241,270),('lamp',291,46),('file',162,27,90),
           ('bed',-232,982),('cot',258,985),('lamp',-309,770),
           ('wood',199,729,180),('case',-77,1041,90))
    p.layout(-137,294,90,'bread steak mug')
    p.layout(-169,25,0,'tea water kettle')
    p.fixture('student',-228,257,90)
    p.fixture('student',-43,300,270)
    p.fixture('stool',-125,379)
    p.goods(-191,758,180)
    p.rugs(-74,241,True)
    p.rugs(53,830)
    p.one(0x211bd,-361,936,133,270)
    p.one(0x63984,358,263,144,90)
    p.spill((95,123),(48,511),(-157,852))
    p.lamps((WARM,-112,244),(WARM,161,373),(WARM,-72,853))
    p.light(EMBER,-287,787,99,False)


def post(p):
    p.fill(('pigeon',-191,531),('files',452,534),('crate',-272,95),
           ('crate',-277,289),('viewer',148,493),('water',555,388),
           ('column',321,252),('panel',564,99),('duffel',377,-28))
    p.one(0x96287,-191,531,0)
    p.layout(165,79,0,'glue forms mug cash pencil')
    p.layout(132,316,90,'wrench lever tin')
    p.fixture('student',160,-17)
    p.fixture('dustbin',294,-35)
    p.fixture('stool',257,449)
    p.goods(548,271,270)
    p.one(0x194b4,391,610,151)
    p.spill((419,253),(13,168),(-170,421))
    p.lamps((WHITE,-120,205),(WARM,156,155),(COOL,424,298))

def board(p):
    p.fill(('cot',-277,724),('bunk',-263,473),('bunk',-268,183),
           ('lamp',-296,326),('lamp',-306,9),('case',-164,795,90),
           ('divider',-172,596),('divider',-189,63),('couch',287,510,270),
           ('bed',234,743),('water',293,-22),('bucket',314,307))
    p.layout(186,136,0,'pencil forms cash cup glue')
    p.fixture('usable',191,256,180)
    p.fixture('vendo',90,408,270)
    p.goods(75,750)
    p.rugs(3,225)
    p.rugs(23,611,True,90)
    p.one(0x63984,-361,449,127,270)
    p.spill((-170,287),(193,20),(88,551))
    p.lamps((COOL,-43,168),(WARM,-43,516),(WARM,143,684))

def mail(p):
    for x in (-201,187):
        p.prop('pigeon',x,542)
        p.one(0x96287,x,542,0)
    p.fill(('files',266,232,270),('file',276,115,270),('box',281,378),
           ('crate',-289,144),('crate',-293,358),('case',-183,-28,90),
           ('files',-223,1029),('files',-43,1031),('files',134,1029),
           ('crate',527,979),('duffel',493,742,180),('viewer',277,1016),
           ('steel',-314,758,90),('bench',216,743,90))
    p.layout(-133,290,90,'cash glue forms pencil ash')
    p.fixture('student',-215,252,90)
    p.fixture('ashcan',192,-35)
    p.goods(392,1020)
    p.one(0x194b4,126,1121,137)
    p.spill((27,443),(-61,122),(155,933),(430,774))
    p.lamps((COOL,-132,216),(WHITE,135,359),(WARM,-72,877),(WARM,332,881))

def doctor(p):
    p.fill(('operating',364,310,90),('oxygen',481,382),('lungs',539,541),
           ('divider',180,300,90),('water',-291,67),('stretcher',-215,496),
           ('wheelchair',-222,122,270),('locker',377,544),('rack',555,135),
           ('cot',-253,989),('cot',235,981),('lamp',-125,1047),
           ('divider',-201,820),('steel',284,736,180),('bucket',291,825))
    p.layout(277,36,180,'saline brace bleach tin water')
    p.layout(-150,259,90,'water forms pencil')
    p.fixture('plastic',-259,305,90)
    p.fixture('urban',482,-30,180)
    p.goods(119,1022)
    p.rugs(-71,124)
    p.one(0x70160,610,278,154,90)
    p.spill((-116,403),(116,59),(528,245),(130,831))
    p.lamps((WARM,-151,191),(WHITE,357,314),(COOL,61,468),(WARM,65,937))

def dock(p):
    p.fill(('crate',-501,12,90),('crate',-542,202),('crate',-541,402),
           ('wood',-391,544),('steel',-149,549),('water',-318,-23),
           ('drum',263,314),('drum',243,411),('rack',316,444),
           ('oxygen',-323,186),('oxygen',-386,203),('tool',245,523),
           ('tires',-287,313),('duffel',-545,531),('bench',295,107))
    p.layout(-127,126,90,'light glue ash wrench tin')
    p.layout(92,276,0,'lighter whiskey pack')
    p.fixture('stool',109,385)
    p.fixture('ammo',148,-26,90)
    p.goods(100,526,90)
    p.one(0x89f84,122,-98,150,180)
    p.spill((101,116),(-285,400),(-422,114))
    p.lamps((WARM,-298,153),(WHITE,143,288),(COOL,-411,368))

def lamps(p):
    p.fill(('lamp',-305,480),('lamp',-251,476),('lamp',-300,403),
           ('lamp',282,502),('lamp',289,86),('cot',202,485),
           ('stove',-251,231,270),('rack',-314,55),('water',-281,-35),
           ('couch',284,266,270),('bucket',-161,424))
    p.layout(38,289,90,'light switch glue')
    p.layout(-130,554,0,'mug lighter tea')
    p.fixture('student',-57,266,90)
    p.fixture('usable',130,314,270)
    p.goods(149,9,90)
    p.rugs(55,244,True)
    p.one(0x211bd,-361,155,159,270)
    p.one(0x1e5ed,352,213,139,90)
    p.spill((126,160),(-113,124))
    p.lamps((COOL,-83,104),(WARM,83,322))
    p.light(EMBER,-246,392,97,False)
    p.light(WARM,270,524,85,False)


def hall(p):
    # Four short pews and a patchwork of working benches for the vote.
    for x in (-181,181):
        p.fixture('urban',x,172)
        p.prop('bench',x,332,90)
        p.fixture('rest',x,495)
        p.prop('bench',x,662,90)
    p.fill(('lectern',-123,925,180),('water',-313,-34),('file',291,1007),
           ('lamp',-300,860),('case',284,-23,90),('chair',113,1015,180))
    p.layout(83,868,0,'forms pencil mug tin cash')
    p.layout(210,33,0,'glue ash cup')
    p.goods(-225,865)
    p.rugs(-123,926,True)
    p.one(0x1e5ed,-362,393,147,270)
    p.one(0x194b4,120,1122,167)
    p.spill((73,220),(-85,425),(-305,556),(137,935))
    p.lamps((WARM,-84,176),(WARM,153,395),(WARM,-122,615),(WHITE,52,898))

def coal(p):
    p.fill(('bunk',-267,491),('cot',-266,231),('wood',200,551),
           ('lamp',-293,46),('couch',265,341,270),('steel',312,59,270),
           ('bucket',-171,388),('drum',125,-31))
    p.layout(91,187,0,'ash tin mug')
    p.layout(-147,-22,180,'bear ball water')
    p.fixture('student',79,287,180)
    p.fixture('stool',158,125)
    p.goods(-101,540)
    p.rugs(-86,261,True)
    p.one(0x211bd,-362,378,151,270)
    p.spill((48,451),(176,344),(-232,152))
    p.lamps((WARM,-97,411),(WARM,122,120))
    p.light(EMBER,-275,97,114,False)

def wake(p):
    # Six seats for the rescue crew. The seventh lamp sits by itself.
    p.fill(('stone',18,740),('lectern',-13,527,180),('water',291,-41),
           ('bench',-310,256),('bench',310,256))
    for side in (-1,1):
        for j,y in enumerate((137,260,382)):
            p.fixture('usable',side*(144 if j==1 else 134),y)
        x=side*201
        p.prop('table',x,610)
        for col in (-1,0,1):
            p.one(0x10b187,x+30*col,626+col*4,54.7,side*14*col)
        p.one(0xe87c2,x,598,56.9,0 if side>0 else 180)
        for xx,yy in ((151,746),(178,733),(204,700),(228,691)):
            p.one(0x16d555,side*xx,yy,0)
        p.one(0x60a6748,side*142,879,159)
        p.light(EMBER,x,600,102,False)
    p.goods(-215,9,90)
    p.one(0x10b187,38,516,0,10)
    p.one(0x22107,61,514,.5,27)
    p.one(0x1e5ed,-362,110,163,270)
    p.spill((224,66),(-306,545))
    p.lamps((WARM,6,145))
    p.light(EMBER,32,489,51,False)
    p.light(COOL,0,670,181,False)

def garage(p):
    p.fill(('hulk',103,230),('bike',-403,331),('parts',-351,213,90))
    p.fill(('compressor',-390,477),('engine',-143,515),('column',-232,189),
           ('column',271,196),('locker',396,545),('locker',518,545),
           ('tool',532,355,270),('cutter',-491,146),('tires',-550,-5),
           ('tires',-429,7),('tires',-337,-8),('parts',-563,311),
           ('rack',552,97),('drum',370,34),('drum',433,96),
           ('water',-573,501),('wood',-186,-40,180))
    p.layout(124,397,0,'lever glue switch wrench tin')
    p.fixture('stool',276,329)
    p.fixture('ammo',547,-31)
    p.fixture('ashcan',234,-31)
    p.goods(-83,299,90)
    p.rugs(428,381)
    p.one(0x89f82,-344,-99,159,180)
    p.spill((152,156),(-231,376),(384,294),(296,511),(-109,46))
    p.lamps((COOL,-347,268),(WARM,-106,258),(WHITE,143,413),(WHITE,452,241))

def game(p):
    p.fill(('couch',-291,345,90),('lamp',-301,175),('cot',-258,515,90),
           ('chalk',178,550),('bench',288,316),('chair',157,127,0),
           ('water',293,22),('case',-295,-24,90))
    p.fixture('vendo',157,-29,180)
    p.layout(-86,318,90,'ball glove drink')
    p.layout(212,435,0,'cash forms pencil')
    p.fixture('student',-7,324,270)
    p.fixture('stool',-65,204)
    p.goods(-79,525)
    p.rugs(-83,293,True)
    p.one(0x63984,360,221,143,90)
    p.spill((118,112),(-140,151),(103,426))
    p.lamps((WARM,-97,286),(WARM,130,437),(COOL,208,122))

def aid(p):
    p.fill(('divider',123,261,90),('stretcher',250,254,90),('oxygen',310,176),
           ('wheelchair',-291,377),('rack',-296,525),('cot',-158,478,90),
           ('files',208,545),('bucket',-319,231),('water',293,-36),
           ('cot',-251,975),('stretcher',223,991),('oxygen',301,891),
           ('lamp',-316,768),('steel',202,736,180),('duffel',-209,745))
    p.layout(-190,77,0,'saline brace water pencil forms')
    p.fixture('plastic',-171,-13)
    p.fixture('urban',174,22,180)
    p.goods(-83,1017)
    p.rugs(-113,251)
    p.one(0x70160,355,261,159,90)
    p.spill((-103,343),(123,357),(-17,841))
    p.lamps((WARM,-126,108),(COOL,205,292),(WHITE,-182,466),(WARM,83,911))

SCENES={f.__name__:f for f in (bunk,blood,relay,birthday,odds,tow,kitchen,water,signal,seed,sump,farm,post,board,mail,doctor,dock,lamps,hall,coal,wake,garage,game,aid,)}
