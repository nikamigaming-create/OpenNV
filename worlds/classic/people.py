"""Everyone who stands in the old towns, what they wear and carry, and what lies in the cupboards.

Who they are and where they stand is read from the player's own game while building.
Faces, bodies and clothes are ones that New Vegas already has.
"""
import hashlib,math
from collections import defaultdict,Counter
import numpy as np
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,ref,ui,u,text,P
from . import owned
from .source import TURN,M
WASTELANDER,RAIDER,BRAHMIN,SANDBOX,GUARD=0x41e7d,0x21476,0x21472,0x18e6a,0x200d5
CASUAL=(0x18de5,0x1ba00,0x1cbdb,0x340cf,0x5bb6f,0x2b385);PLAIN=(0x18de5,0x1ba00,0x1cbdb,0x340d1,0x5bb70);RAGS=(0x1ba00,0x18de5,0x1370d6,0x1370d7);FORMAL=(0x1258c2,0x5c682,0x10e1dd,0x10e1de,0x10e1df,0x10e1e0)
RAIDERS=(0x2042f,0x3307c,0x3307d,0x3307e);MERCS=(0x34122,0x34123,0x34124,0x8c83c,0xa3045,0xc5d34);TRADER=(0x2b385,0x3411a,0xef1cb,0xef1cc,0xef1cd,0xef1ce)
# Letters 2 to 6 of an old picture's name say what somebody wears.
WEAR={'lthr':(0x20423,0xc7c54),'maxx':(0x20423,0xc7c54,0x1264fe),'metl':(0x3307f,),'bmet':(0x1264ff,),'cmbt':(0x20420,),'powr':(0xee68d,),'jmps':(0x425ba,0xfd771),'robe':(0x14823e,0x854cf),'bpea':PLAIN,'peas':PLAIN,
      'brlp':TRADER,'trmp':CASUAL,'asia':CASUAL,'gang':FORMAL,'warr':(0x1735e2,0xa00d74f),'prim':(0x1735e2,0xa00d74f),'rgng':RAIDERS,'losr':RAGS,'bsnp':FORMAL,'docc':(0x340fe,0x340ff),'labb':(0x340d9,),'mexi':TRADER,'grch':RAGS,
      'valt':(0x425ba,0xfd771),'brsr':MERCS,'nice':(0x1ea6d,0x5bb63)}
FEMALE={0x14823e}
BEASTS={'mabrom':'CrBrahmin','maddog':'CrDog','mamtnt':'CrSuperMutant1GunA','mamtn2':'CrSuperMutant2GunA','mamurt':'CrMoleRat','magcko':'CrGecko'}
HOSTILE_TOWNS={'raiders','mbent','mbclose'}
# Old item numbers and what this game calls the same thing.
THINGS={41:'Caps001',40:'Stimpak',144:'SuperStimpak',4:'WeapKnife',259:'Jet',95:'Ammo12Ga',9:'Weap10mmSubmachineGun',1:'ArmorLeather',29:'Ammo10mmHollowPoint',30:'Ammo10mm',18:'WeapNV44Revolver',313:'WeapNV44Revolver',8:'Weap10mmPistol',7:'WeapNVThrowingSpear',280:'WeapNVThrowingSpear',
 125:'Whiskey',124:'Beer',310:'Beer',311:'Whiskey',469:'Vodka',94:'WeapNVHuntingShotgun',71:'Mutfruit1',31:'Ammo44MagnumHollowPoint',111:'Ammo44magnum',236:'WeapKnifeCombat',106:'NukaCola',6:'WeapSledgehammer',234:'WeapBrassKnuckles',21:'WeapBrassKnuckles',45:'WeapNVThrowingKnife',242:'WeapNVHuntingShotgun',
 35:'Ammo5mmHollowPoint',36:'Ammo5mmArmorPiercing',23:'WeapNVAssaultCarbine',2:'ArmorMetal',319:'WeapKnife',383:'WeapKnife',25:'WeapGrenadeFrag',26:'WeapGrenadePlasma',27:'WeapGrenadePulse',22:'WeapNV127mmPistol',33:'Ammo127mm',10:'WeapHuntingRifle',5:'WeapTireIron',20:'WeapTireIron',34:'Ammo308',74:'ArmorLeather',265:'ArmorLeatherReinforced',379:'ArmorLeatherReinforced',
 12:'WeapMinigun',518:'WeapMinigun',37:'AmmoMissile',14:'AmmoMissileHighExplosive',13:'WeapMissileLauncher',39:'AmmoMicroFusionCell',38:'AmmoSmallEnergyCell',48:'RadAway',109:'RadX',87:'Buffout',53:'Mentats',110:'Psycho',81:'IguanaOnAStick',103:'IguanaBits',116:'WeapRipper',51:'WeapNVDynamite',118:'WeapLaserRifle',28:'WeapGatlingLaser',143:'WeapSniperRifle',160:'WeapCattleProd',235:'WeapPowerFist',
 84:'Lockpick',102:'BookSkillGuns',73:'BookSkillScience',80:'BookSkillMedicine',76:'BookSkillRepair',86:'BookSkillSurvival',325:'1ELoadedDice',326:'1ELoadedDice',98:'ScrapElectronics',385:'WeapNVHuntingShotgun',163:'AmmoBB',161:'WeapBBGun',363:'Ammo308',357:'Ammo127mm',351:'WeapNVAssaultCarbine',352:'WeapNVAssaultCarbine',283:'WeapNV127mmSubmachineGun',350:'WeapMinigun',354:'WeapNVHuntingShotgun',268:'WeapNVHuntingShotgun',299:'WeapHuntingRifle',47:'Stimpak',91:'DoctorsBag',273:'NVHealingPowder',271:'NVBrocFlower',272:'NVXanderRoot',49:'NVAntivenom',284:'BrahminSteak',359:'Ammo5mm'}
ROUNDS={29,30,95,31,111,35,36,33,34,39,38,163,363,357,359}
FOOD={'Weap10mmPistol':'Ammo10mm','Weap10mmSubmachineGun':'Ammo10mm','WeapNV44Revolver':'Ammo44magnum','WeapNVHuntingShotgun':'Ammo12Ga','WeapHuntingRifle':'Ammo308','WeapNVAssaultCarbine':'Ammo5mm','WeapMinigun':'Ammo5mm','WeapLaserRifle':'AmmoMicroFusionCell','WeapSniperRifle':'Ammo308','WeapNV127mmPistol':'Ammo127mm'}
# People everybody remembers, by the old game's own script: the face to draw from, hair and its colour, clothes, height, and what they carry.
# Every form is New Vegas's or its add-ons'; which person of a pool is fixed by ``seed``, so a face stays the same in every build.
BROWN,DARK,FAIR,RED,GREY,WHITE=(74,46,26),(30,22,18),(168,128,72),(122,54,28),(120,114,106),(196,190,180)
CAST={('fallout-1','ian'):dict(face='whitem',seed=3,hair=0x14b90,tint=DARK,suit=0x1264fe),
      ('fallout-1','tandi'):dict(face='whitef',seed=5,hair=0x5dc73,tint=FAIR,suit=0x1cbdb,tall=.97),
      ('fallout-1','aradesh'):dict(face='oldm',seed=2,hair=0x2a185,tint=GREY,suit=0x854cf),
      ('fallout-1','garl'):dict(name='Garl',face='whitem',seed=11,hair=0x6fc19,tint=DARK,suit=0x3307f,tall=1.05),
      ('fallout-1','killian'):dict(name='Killian Darkwater',face='whitem',seed=7,hair=0x298cd,tint=BROWN,suit=0x20429,arms=('WeapNVHuntingShotgun',)),
      ('fallout-1','gizmo'):dict(face='whitem',seed=13,hair=0x2a185,tint=DARK,suit=0x5c682,tall=1.13),
      ('fallout-1','tycho'):dict(face='whitem',seed=4,hair=0x14b90,tint=BROWN,suit=0x2010c71,hat=0x201124d,arms=('WeapNVHuntingShotgun',)),
      ('fallout-1','harold'):dict(face='ghoul',seed=1,hair=0x4518f,tint=GREY,suit=0x1ba00),
      ('fallout-1','katja'):dict(face='whitef',seed=9,hair=0x5dc77,tint=RED,suit=0x20423),
      ('fallout-1','nicole'):dict(face='whitef',seed=2,hair=0x32d37,tint=BROWN,suit=0x10c876),
      ('fallout-1','razor'):dict(face='blackf',seed=1,hair=0x72e39,tint=DARK,suit=0xc7c54),
      ('fallout-1','justin'):dict(face='whitem',seed=17,hair=0x2242b,tint=GREY,suit=0x20429),
      ('fallout-1','junkdog'):dict(name='Dogmeat',beast='FFEU255Dogmeat'),
      ('fallout-2','hcmarcus'):dict(name='Marcus',beast='JacobstownMarcus'),
      ('fallout-2','kcsulik'):dict(face='blackm',seed=2,hair=0x306be,tint=DARK,suit=0x1735e2,tall=1.04,arms=('WeapSuperSledge',)),
      ('fallout-2','gcharold'):dict(face='ghoul',seed=1,hair=0x4518f,tint=GREY,suit=0x1ba00),
      ('fallout-2','vccasidy'):dict(name='John Cassidy',face='oldm',seed=6,hair=0x44527,tint=GREY,suit=0xc7c54,hat=0xe2dd0,arms=('WeapNVHuntingShotgun',))}
STEP={0:(.866,-.5),1:(.866,.5),2:(0,1),3:(-.866,.5),4:(-.866,-.5),5:(0,-1)}
def pick(row,*key):return row[int(hashlib.sha1(repr(key).encode()).hexdigest()[:8],16)%len(row)]

class Folk:
    def __init__(self,campaign,key,own):
        self.campaign,self.key,self.own=campaign,key,own;self.npcs=bytearray();self.beasts=bytearray();self.boxes=bytearray();self.loose=[];self.count=Counter();self.lost=Counter();self.names={}
        self.things=THINGS;self.next={'npc':own|0x300000,'beast':own|0x310000,'box':own|0x320000};self.items={};self.faces=defaultdict(list);self.base={};race={};want=set(THINGS.values())|set(FOOD.values())|{a for c in CAST.values() for a in c.get('arms',())};self.worn=set()
        wear={i for row in WEAR.values() for i in row}|{0x340f8,0x340f9,0x340fa,0x340fb,0x5b6ea}|{c[k] for c in CAST.values() for k in ('suit','hat') if k in c}
        for n,src in enumerate(R.sources()):
            if n==0:
                for i,r in src.named(b'RACE'):race[i]=text(dict(r)[b'EDID'])
                for i,r in src.named(b'CREA'):
                    e=text(dict(r).get(b'EDID',b''))
                    if e in BEASTS.values() or e=='JacobstownMarcus':self.base[e]=(i,r)
                for i,r in src.named(b'NPC_'):
                    d=dict(r)
                    if b'TPLT' in d or b'FGGS' not in d or b'RNAM' not in d:continue
                    kind=race.get(ui(d[b'RNAM'][:4]),'');sex='f' if ui(d[b'ACBS'][:4])&1 else 'm'
                    if kind in ('Caucasian','AfricanAmerican','Hispanic','Asian'):self.faces['asia'+sex if kind=='Asian' else 'any'+sex].append((i,r))
                    if kind in ('Caucasian','AfricanAmerican'):self.faces[('white' if kind=='Caucasian' else 'black')+sex].append((i,r))
                    elif kind=='Ghoul':self.faces['ghoul'].append((i,r))
                    elif kind.endswith('Child'):self.faces['child'].append((i,r))
                    elif kind.endswith(('Old','OldAged')):self.faces['old'+sex].append((i,r))
            for i,r in src.named(b'CREA'):
                e=text(dict(r).get(b'EDID',b''))
                if e=='FFEU255Dogmeat' and e not in self.base and 'CrDog' in self.base:
                    # His own coat on New Vegas's dog: the names of the shapes are all that is taken from the other record.
                    d=dict(r);self.base[e]=(self.base['CrDog'][0],[(k,d[k]) if k in (b'NIFZ',b'NIFT') else (k,v) for k,v in self.base['CrDog'][1]])
            for tag in (b'ALCH',b'WEAP',b'AMMO',b'MISC',b'BOOK',b'ARMO'):
                for i,r in src.named(tag):
                    e=text(dict(r).get(b'EDID',b''))
                    if e in want:self.items.setdefault(e,i)
                    if tag==b'ARMO' and i in wear:self.worn.add(i)
        self.missing=sorted(want-set(self.items))
    def id(self,kind):i=self.next[kind];self.next[kind]+=1;return i
    def goods(self,rows,scale=1):
        """Old things, in this game's words."""
        out=Counter()
        for o in rows:
            form=self.items.get(THINGS.get(o['pid']))
            if not form:self.lost[o['pid']]+=1;continue
            n=max(1,min(o.get('quantity') or 1,400));out[form]+=n*12 if o['pid'] in ROUNDS else n
        return [(f,min(n,400)) for f,n in out.items()]
    def person(self,o,name,ed,hostile,star=None,ranks=(),sells=0):
        art=o['art'].replace('\\','/').split('/')[-1][:6];sex=art[1] if art[1] in 'mf' else 'm';look=art[2:6];seed=(self.campaign,ed);old=look in ('grch','docc')
        kind='ghoul' if art in ('naghul','naglow','navgul') else 'child' if art=='nachld' else 'asia'+sex if look=='asia' else ('old' if old else 'any')+sex
        star=star or {};kind=star.get('face',kind);pool=self.faces[kind];face,row=pool[star['seed']*7%len(pool)] if star else pick(pool,*seed);d=dict(row);female=ui(d[b'ACBS'][:4])&1
        suits=[s for s in (WEAR.get(look) or (RAGS if kind=='ghoul' else PLAIN)) if s in self.worn and (female or s not in FEMALE)] or [0x18de5]
        if kind=='child':suits=[s for s in (0x340f8,0x340f9,0x340fa,0x340fb,0x5b6ea) if s in self.worn]
        if star.get('suit') in self.worn:suits=[star['suit']]
        items=[(pick(suits,*seed,'suit'),1)]+([(star['hat'],1)] if star.get('hat') in self.worn else [])+[(self.items[a],1) for a in star.get('arms',()) if a in self.items]+([] if kind=='child' else self.goods(o['inventory']))
        for w,a in FOOD.items():
            if kind!='child' and any(i==self.items.get(w) for i,_ in items) and not any(i==self.items.get(a) for i,_ in items):items.append((self.items[a],24))
        keep={b'OBND',b'MODL',b'ACBS',b'VTCK',b'RNAM',b'EAMT',b'AIDT',b'CNAM',b'DATA',b'DNAM',b'PNAM',b'HNAM',b'LNAM',b'ENAM',b'HCLR',b'FGGS',b'FGGA',b'FGTS',b'NAM5',b'NAM6',b'NAM7'}
        out=sub('EDID',ed);faction=RAIDER if hostile else WASTELANDER;done=False
        for k,v in row:
            if k not in keep:continue
            if k==b'HNAM' and star:v=u(star['hair'])
            if k==b'HCLR' and star:v=bytes((*star['tint'],0))
            if k==b'NAM6' and star:v=P('<f',star.get('tall',1.))
            if k==b'ACBS':v=u(female|0x10)+v[4:8]+P('<H',6)+v[10:16]+bytes(4)+v[20:22]+bytes(2)
            if k==b'VTCK':v=u(0x2d+female) if kind not in ('ghoul','child') else v;self.voice=(ui(v),female,kind)
            if k==b'AIDT':
                for i,n in items:out+=sub('CNTO',P('<Ii',i,n))
                v=bytes([2 if hostile else 0,3 if hostile or ranks or look in ('cmbt','powr','metl','bmet') else 2,50,50,0,0,0,0])+u(sells)+v[12:14]+bytes([1 if ranks else 0])+bytes(5)
            if k==b'CNAM':out+=sub('PKID',GUARD if look=='powr' else SANDBOX)
            out+=sub(k.decode(),v)
            if k==b'OBND':out+=sub('FULL',name)
            if k==b'ACBS' and not done:out+=b''.join(sub('SNAM',P('<IB3x',f,0)) for f in (faction,*ranks));done=True
        i=self.id('npc');self.npcs+=rec('NPC_',i,out);return i,'ACHR'
    def beast(self,art,name,ed,hostile,star=None,ranks=()):
        base=self.base.get((star or {}).get('beast') or BEASTS[art])
        if not base:return None
        if hostile:return base[0],'ACRE'
        key=(art,name)
        if key not in self.names:
            out=sub('EDID',ed);skip={b'EDID',b'SNAM',b'SCRI',b'PKID',b'FULL',b'DATA'} if False else {b'EDID',b'SNAM',b'SCRI',b'PKID',b'FULL'};done=False
            for k,v in base[1]:
                if k in skip:continue
                if k==b'ACBS':v=v[:22]+P('<H',int.from_bytes(v[22:24],'little')&~(4|0x10|0x20|0x80|0x200))
                if k==b'AIDT':v=bytes([0])+v[1:]
                if k==b'DATA':out+=sub('PKID',SANDBOX)
                out+=sub(k.decode(),v)
                if k==b'ACBS':out+=b''.join(sub('SNAM',P('<IB3x',f,0)) for f in (BRAHMIN if art=='mabrom' else WASTELANDER,*ranks))
                if k==b'OBND':out+=sub('FULL',name);done=True
            i=self.id('beast');self.beasts+=rec('CREA',i,out);self.names[key]=i
        return self.names[key],'ACRE'
    def settle(self,x,origin,middle,town=None):
        """Put everyone of one map in place."""
        stem=x.name.rsplit('-',1)[0];run=owned.scripts(self.campaign,stem);uses=Counter(run.get(o['script']) for o in x.objects if o['type']==1);kinds=owned.kinds(self.campaign,'pro_crit');hostile=stem in HOSTILE_TOWNS;known=[]
        for o in x.objects:
            if o['type']!=1:continue
            art=o['art'].replace('\\','/').split('/')[-1][:6];ed=f"{self.key}_{stem}_{o['serial']}".replace('-','_');script=run.get(o['script']);own=owned.called(self.campaign,script) if script and uses[script]==1 else None
            own=None if own in ('Chad','Mrs') else own;star=CAST.get((self.campaign,script)) if uses[script]==1 else None;own=(star or {}).get('name') or own;name=(own or owned.plain(kinds.get(o['pid']&0xffffff) or '') or 'Townsperson').encode('cp1252','ignore').decode('cp1252')
            ranks=town.ranks(script) if town and script and script not in town.STILL else ()
            if art in BEASTS:made=self.beast(art,name,ed,not star and (hostile and art.startswith('mamt') or art=='magcko'),star,ranks)
            elif art=='magunn':made=None
            else:made=self.person(o,name,ed,hostile and stem=='raiders',star,ranks,town.SHOP if ranks and script=='killian' else 0)
            if not made:self.lost[art]+=1;continue
            if own:known.append(own)
            spot=TURN@(np.array(o['at'],'f8')-middle)*M+origin;dx,dz=STEP[o['rotation']%6];way=TURN@np.array([dx,0,dz])
            if ranks:town.stand(made[0],script,(float(spot[0]),float(spot[1]),float(spot[2])+6),math.degrees(math.atan2(way[0],way[1]))%360,made[1]);town.heard(script,self.voice if made[1]=='ACHR' else (0x2d,0,'beast'));self.count['people' if made[1]=='ACHR' else 'creatures']+=1;continue
            self.loose.append((made[0],(float(spot[0]),float(spot[1]),float(spot[2])+6),math.degrees(math.atan2(way[0],way[1]))%360,made[1],ed+'Ref' if own else ''));self.count['people' if made[1]=='ACHR' else 'creatures']+=1
        return known
    def cupboards(self,x):
        """Serial numbers of what can be opened or picked up."""
        out={};names=owned.kinds(self.campaign,'pro_item')
        for o in x.objects:
            if o['type']!=0:continue
            if o['subtype']==1:out[o['serial']]=('box',names.get(o['pid'],'Container').split(' (')[0],self.goods(o['inventory']))
            else:
                form=self.items.get(THINGS.get(o['pid']))
                if form:out[o['serial']]=('thing',form)
        return out
    def box(self,ed,name,mesh,bounds,goods):
        i=self.id('box');said=sub('EDID',ed)+sub('OBND',P('<6h',*bounds))+sub('FULL',name.encode('cp1252','ignore').decode('cp1252'))+sub('MODL',mesh)
        for f,n in goods:said+=sub('CNTO',P('<Ii',f,n))
        self.boxes+=rec('CONT',i,said+sub('DATA',P('<Bf',0,0)));self.count['cupboards']+=1;return i
