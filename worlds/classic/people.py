"""Everyone who stands in the old towns, what they wear and carry, and what lies in the cupboards.

Who they are and where they stand is read from the player's own game while building.
Faces, bodies and clothes are ones that New Vegas already has.
"""
import hashlib,math
from collections import defaultdict,Counter
import numpy as np
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,ref,ui,u,text,P
from . import bulk,core,desk,owned
from .source import TURN,M,output
from .standins import clothes
from .target import sources
WASTELANDER,RAIDER,BRAHMIN,SANDBOX,GUARD=0x41e7d,0x21476,0x21472,0x18e6a,0x200d5
BEASTS={'mabrom':'CrBrahmin','maddog':'CrDog','mamtnt':'CrSuperMutant1GunA','mamtn2':'CrSuperMutant2GunA','mamurt':'CrMoleRat','mamrat':'CrMoleRat','masrat':'VCrGiantRatTier1TypeSmallC','mabran':'NVRatCaveROUS',
 'magcko':'NVCrGoldenGecko','magko2':'NVCrGecko','mascp2':'VCrRadscorpionTier1TypeSmallA','maantt':'CrAnt1Worker','maplnt':'CrSporePlant','mahand':'SSHQMrHandyJanitor','marobt':'CrSentryBotGL'}
# Those that go for anybody they see, and dogs that the old game calls wild. New Vegas's own packs come with the right enemies.
FIERCE={'mamurt','mamrat','masrat','mabran','magcko','magko2','mascp2','maantt','maplnt','marobt'}
SIZE={'masrat':.65,'mamrat':1.25}                    # where the old animal is smaller or larger than New Vegas's
FALLEN=0x80                                          # the old mark on a body that lies there dead
HOSTILE_TOWNS={'raiders','mbent','mbclose'}
# Old item numbers and what this game calls the same thing.
THINGS={41:'Caps001',40:'Stimpak',144:'SuperStimpak',4:'WeapKnife',259:'Jet',95:'Ammo12Ga',9:'Weap10mmSubmachineGun',1:'ArmorLeather',29:'Ammo10mmHollowPoint',30:'Ammo10mm',18:'WeapNV44Revolver',313:'WeapNV44Revolver',8:'Weap10mmPistol',7:'WeapNVThrowingSpear',280:'WeapNVThrowingSpear',
 125:'Whiskey',124:'Beer',310:'Beer',311:'Whiskey',469:'Vodka',94:'WeapNVHuntingShotgun',71:'Mutfruit1',31:'Ammo44MagnumHollowPoint',111:'Ammo44magnum',236:'WeapKnifeCombat',106:'NukaCola',6:'WeapSledgehammer',234:'WeapBrassKnuckles',21:'WeapBrassKnuckles',45:'WeapNVThrowingKnife',242:'WeapNVHuntingShotgun',
 35:'Ammo5mmHollowPoint',36:'Ammo5mmArmorPiercing',23:'WeapNVAssaultCarbine',2:'ArmorMetal',319:'WeapKnife',383:'WeapKnife',25:'WeapGrenadeFrag',26:'WeapGrenadePlasma',27:'WeapGrenadePulse',22:'WeapNV127mmPistol',33:'Ammo127mm',10:'WeapHuntingRifle',5:'WeapTireIron',20:'WeapTireIron',34:'Ammo308',74:'ArmorLeather',265:'ArmorLeatherReinforced',379:'ArmorLeatherReinforced',
 12:'WeapMinigun',518:'WeapMinigun',37:'AmmoMissile',14:'AmmoMissileHighExplosive',13:'WeapMissileLauncher',39:'AmmoMicroFusionCell',38:'AmmoSmallEnergyCell',48:'RadAway',109:'RadX',87:'Buffout',53:'Mentats',110:'Psycho',81:'IguanaOnAStick',103:'IguanaBits',116:'WeapRipper',51:'WeapNVDynamite',118:'WeapLaserRifle',28:'WeapGatlingLaser',143:'WeapSniperRifle',160:'WeapCattleProd',235:'WeapPowerFist',
 84:'Lockpick',102:'BookSkillGuns',73:'BookSkillScience',80:'BookSkillMedicine',76:'BookSkillRepair',86:'BookSkillSurvival',325:'1ELoadedDice',326:'1ELoadedDice',98:'ScrapElectronics',385:'WeapNVHuntingShotgun',163:'AmmoBB',161:'WeapBBGun',363:'Ammo308',357:'Ammo127mm',351:'WeapNVAssaultCarbine',352:'WeapNVAssaultCarbine',283:'WeapNV127mmSubmachineGun',350:'WeapMinigun',354:'WeapNVHuntingShotgun',268:'WeapNVHuntingShotgun',299:'WeapHuntingRifle',47:'Stimpak',91:'DoctorsBag',273:'NVHealingPowder',271:'NVBrocFlower',272:'NVXanderRoot',49:'NVAntivenom',284:'BrahminSteak',359:'Ammo5mm'}
ROUNDS={29,30,95,31,111,35,36,33,34,39,38,163,363,357,359}
FOOD={'Weap10mmPistol':'Ammo10mm','Weap10mmSubmachineGun':'Ammo10mm','WeapNV44Revolver':'Ammo44magnum','WeapNVHuntingShotgun':'Ammo12Ga','WeapHuntingRifle':'Ammo308','WeapNVAssaultCarbine':'Ammo5mm','WeapMinigun':'Ammo5mm','WeapLaserRifle':'AmmoMicroFusionCell','WeapSniperRifle':'Ammo308','WeapNV127mmPistol':'Ammo127mm'}
# The animals and the mutant everybody remembers. People, their faces, clothes and voices are in the shared core.
STARS={('fallout-1','junkdog'):dict(name='Dogmeat',beast='FFEU255Dogmeat'),('fallout-2','hcmarcus'):dict(name='Marcus',beast='JacobstownMarcus')}
STEP={0:(.866,-.5),1:(.866,.5),2:(0,1),3:(-.866,.5),4:(-.866,-.5),5:(0,-1)}
def pick(row,*key):return row[int(hashlib.sha1(repr(key).encode()).hexdigest()[:8],16)%len(row)]

class Folk:
    def __init__(self,campaign,key,own):
        self.campaign,self.key,self.own=campaign,key,own;self.npcs=bytearray();self.beasts=bytearray();self.boxes=bytearray();self.loose=[];self.heavy={};self.own_records={k:b'' for k in ('RACE','ARMO','FURN','LIGH','PACK')};self.count=Counter();self.lost=Counter();self.names={}
        self.things=THINGS;self.next={'npc':own|0x300000,'beast':own|0x310000,'box':own|0x320000};self.items={};self.faces=defaultdict(list);self.base={};race={};want=set(THINGS.values())|set(FOOD.values())|{a for c in core.cast().values() for a in c.get('Arms',())};self.cast={k:v for k,v in core.cast().items() if k[0]==campaign};self.dress=core.clothes();self.worn={};self.hair={};self.beards={};self.donors={};self.whiskers=set()
        wear={clothes(n).lower() for b in self.dress.values() for n in (b['Outfit'],b.get('Helmet'),*b.get('Outfits',())) if n}|{clothes(p[k]).lower() for p in self.cast.values() for k in ('Outfit','Helmet') if p.get(k)};donors={p['FaceDonor'] for p in self.cast.values()}
        for n,src in enumerate(sources()):
            if n==0:
                for i,r in src.named(b'RACE'):race[i]=text(dict(r)[b'EDID'])
                for i,r in src.named(b'CREA'):
                    e=text(dict(r).get(b'EDID',b''))
                    if e in BEASTS.values() or e=='JacobstownMarcus':self.base[e]=(i,r)
                for i,r in src.named(b'HAIR'):self.hair[text(dict(r)[b'EDID'])]=i
                for i,r in src.named(b'HDPT'):
                    e=text(dict(r)[b'EDID']);self.beards[e]=i
                    if 'Beard' in e:self.whiskers.add(i)
                for i,r in src.named(b'NPC_'):
                    d=dict(r)
                    if i in donors:self.donors[i]=r
                    if b'TPLT' in d or b'FGGS' not in d or b'RNAM' not in d:continue
                    kind=race.get(ui(d[b'RNAM'][:4]),'');sex='f' if ui(d[b'ACBS'][:4])&1 else 'm'
                    if kind in ('Caucasian','AfricanAmerican','Hispanic','Asian'):self.faces['any'+sex].append((i,r));self.faces[kind+sex].append((i,r))
                    if kind=='Ghoul':self.faces['ghoul'].append((i,r))
                    elif kind.endswith('Child'):self.faces['child'].append((i,r))
                    elif kind.endswith(('Old','OldAged')):self.faces['old'+sex].append((i,r))
            for tag in (b'ALCH',b'WEAP',b'AMMO',b'MISC',b'BOOK',b'ARMO'):
                for i,r in src.named(tag):
                    e=text(dict(r).get(b'EDID',b''))
                    if e in want:self.items.setdefault(e,i)
                    if tag==b'ARMO' and e.lower() in wear:self.worn.setdefault(e.lower(),i)
        # New Vegas has never met him, so he is one of its own dogs.
        self.base.setdefault('FFEU255Dogmeat',self.base['CrDog'])
        self.missing=sorted(want-set(self.items))+sorted(wear-set(self.worn))+[hex(d) for d in donors-set(self.donors)]
    def id(self,kind):i=self.next[kind];self.next[kind]+=1;return i
    def goods(self,rows,scale=1):
        """Old things, in this game's words."""
        out=Counter()
        for o in rows:
            form=self.items.get(THINGS.get(o['pid']))
            if not form:self.lost[o['pid']]+=1;continue
            n=max(1,min(o.get('quantity') or 1,400));out[form]+=n*12 if o['pid'] in ROUNDS else n
        return [(f,min(n,400)) for f,n in out.items()]
    def person(self,o,name,ed,hostile,star=None,ranks=(),sells=0,dead=False):
        art=o['art'].replace('\\','/').split('/')[-1][:6];sex=art[1] if art[1] in 'mf' else 'm';look=art[2:6];seed=(self.campaign,ed);who=self.dress.get(art) or self.dress['nfpeas' if sex=='f' else 'nmpeas'];star=star or {};kind=who.get('Cast') or 'any'
        if star:row=self.donors[star['FaceDonor']];kind='ghoul' if star['Race']=='Ghoul' else 'any'+sex
        else:
            pool=self.faces['old'+sex] if kind=='old' else self.faces[kind] if kind in ('child','ghoul') else [q for r in who.get('Races',('any',)) for q in self.faces[r+sex]];row=pick(pool,*seed)[1]
        d=dict(row);female=ui(d[b'ACBS'][:4])&1;suit=clothes(star.get('Outfit')) or pick(who.get('Outfits') or [who['Outfit']],*seed,'suit');hat=star.get('Helmet') if star else who.get('Helmet')
        items=[(self.worn[n.lower()],1) for n in (suit,hat) if n]+[(self.items[a],1) for a in star.get('Arms',()) if a in self.items]+([] if kind=='child' else self.goods(o['inventory']))
        big=bulk.dress(self,star['Script'],star,output(self.campaign)/'meshes/FCWorlds/people') if star and star['Script'] in bulk.HEAVY else None
        if big:items[0]=(big[1],1)
        for w,a in FOOD.items():
            if kind!='child' and any(i==self.items.get(w) for i,_ in items) and not any(i==self.items.get(a) for i,_ in items):items.append((self.items[a],24))
        keep={b'OBND',b'MODL',b'ACBS',b'VTCK',b'RNAM',b'EAMT',b'AIDT',b'CNAM',b'DATA',b'DNAM',b'PNAM',b'HNAM',b'LNAM',b'ENAM',b'HCLR',b'FGGS',b'FGGA',b'FGTS',b'NAM5',b'NAM6',b'NAM7'}
        out=sub('EDID',ed);faction=RAIDER if hostile else WASTELANDER;done=cut=False
        for k,v in row:
            if k not in keep:continue
            if star and k==b'HNAM':continue
            # The face somebody borrows may be a bald one, so hair is put in and not only changed.
            if star and star['Hair'] and k in (b'LNAM',b'ENAM',b'HCLR') and not cut:out+=sub('HNAM',u(self.hair[star['Hair']]));cut=True
            if k==b'RNAM' and big:v=u(big[0])
            if k==b'HCLR' and star:v=bytes.fromhex(star['HairColor'])+b'\0'
            if k==b'NAM6' and star:v=P('<f',star.get('Height',1.))
            if k==b'PNAM' and 'Beard' in star and ui(v[:4]) in self.whiskers:continue
            if k in (b'FGGS',b'FGGA') and 'Shape' in star:v=np.array(star['Shape']['Even' if k==b'FGGS' else 'Uneven'],'<f4').tobytes()
            if k==b'ACBS':v=u(female|0x10)+v[4:8]+P('<H',6)+v[10:16]+bytes(4)+v[20:22]+bytes(2)
            if k==b'VTCK':v=u(0x2d+female) if kind not in ('ghoul','child') else v;self.voice=(ui(v),female,kind)
            # Some whose faces are borrowed have no health of their own, which would leave ours next to dead.
            # Somebody without any lies there as a body.
            if k==b'DATA':v=P('<i',0 if dead else max(40,int.from_bytes(v[:4],'little',signed=True)))+v[4:]
            if k==b'AIDT':
                for i,n in items:out+=sub('CNTO',P('<Ii',i,n))
                v=bytes([2 if hostile else 0,3 if hostile or ranks or look in ('cmbt','powr','metl','bmet') else 2,50,50,0,0,0,0])+u(sells)+v[12:14]+bytes([1 if ranks else 0])+bytes(5)
            if k==b'CNAM' and star and star.get('Script') in desk.DESKS:out+=sub('PKID',desk.ids(self.own)[1])
            if k==b'CNAM':out+=sub('PKID',GUARD if look=='powr' else SANDBOX)
            out+=sub(k.decode(),v)
            if k==b'OBND':out+=sub('FULL',name)
            if k==b'DNAM':out+=b''.join(sub('PNAM',u(self.beards[b])) for b in star.get('Beard',()))
            if k==b'ACBS' and not done:out+=b''.join(sub('SNAM',P('<IB3x',f,0)) for f in (faction,*ranks));done=True
        i=self.id('npc');self.npcs+=rec('NPC_',i,out);return i,'ACHR'
    def beast(self,art,name,ed,hostile,star=None,ranks=(),dead=False):
        base=self.base.get((star or {}).get('beast') or BEASTS[art])
        if not base:return None
        if hostile and art.startswith('mamt'):return base[0],'ACRE'
        key=(art,name,hostile,dead,tuple(ranks))
        if key not in self.names:
            out=sub('EDID',ed);skip={b'EDID',b'SCRI',b'FULL'} if hostile else {b'EDID',b'SNAM',b'SCRI',b'PKID',b'FULL'};sides=ranks if hostile else (BRAHMIN if art=='mabrom' else WASTELANDER,*ranks)
            for k,v in base[1]:
                if k in skip:continue
                if k==b'ACBS':v=v[:22]+P('<H',int.from_bytes(v[22:24],'little')&~(4|0x10|0x20|0x80|0x200))
                if k==b'AIDT':v=bytes([max(1,v[0]) if hostile else 0])+v[1:]
                if k==b'DATA' and not hostile:out+=sub('PKID',SANDBOX)
                if k==b'DATA' and dead:v=v[:4]+P('<h',0)+v[6:]
                if k==b'BNAM' and art in SIZE:v=P('<f',SIZE[art])
                out+=sub(k.decode(),v)
                if k==b'ACBS':out+=b''.join(sub('SNAM',P('<IB3x',f,0)) for f in sides)
                if k==b'OBND':out+=sub('FULL',name)
            i=self.id('beast');self.beasts+=rec('CREA',i,out);self.names[key]=i
        return self.names[key],'ACRE'
    def settle(self,x,origin,middle,town=None,room=None):
        """Put everyone of one map in place, out of doors or, with a list as ``room``, inside. Each row of that list is the
        form, the place, the way it faces, ACHR or ACRE, its editor name or nothing, whether scripts call it by name, and its number on the old map."""
        if town and room is not None and not town.ROOMS:raise ValueError('The people of a town with a story of its own have no rooms yet')
        stem=x.name.rsplit('-',1)[0];run=owned.scripts(self.campaign,stem);uses=Counter(run.get(o['script']) for o in x.objects if o['type']==1);kinds=owned.kinds(self.campaign,'pro_crit');hostile=stem in HOSTILE_TOWNS;known=[]
        for o in x.objects:
            if o['type']!=1:continue
            art=o['art'].replace('\\','/').split('/')[-1][:6];ed=f"{self.key}_{stem}_{o['serial']}".replace('-','_');script=run.get(o['script']);own=owned.called(self.campaign,script) if script and uses[script]==1 else None
            own=None if own in ('Chad','Mrs') else own;star=(self.cast.get((self.campaign,script)) or STARS.get((self.campaign,script))) if uses[script]==1 else None;own=(star or {}).get('Name') or (star or {}).get('name') or own;kind=owned.plain(kinds.get(o['pid']&0xffffff) or '') or ''
            if not star and kind in {p['Name'] for p in self.cast.values()}:kind=(owned.described(self.campaign,script) if script else '') or 'Townsperson'
            name=(own or kind or 'Townsperson').encode('cp1252','ignore').decode('cp1252')
            ranks=town.ranks(script) if town and script and script not in town.STILL else ()
            dead=len(o['values'] or ())>4 and bool(o['values'][4]&FALLEN)
            if art in BEASTS:made=self.beast(art,name,ed,not star and (hostile and art.startswith('mamt') or art in FIERCE or name.startswith('Wild')),star,ranks,dead)
            elif art=='magunn':made=None
            else:made=self.person(o,name,ed,hostile and stem=='raiders',star,ranks,town.SHOP if ranks and script=='killian' else 0,dead)
            if not made:self.lost[art]+=1;continue
            if own:known.append(own)
            spot=TURN@(np.array(o['at'],'f8')-middle)*M+origin;dx,dz=STEP[o['rotation']%6];way=TURN@np.array([dx,0,dz])
            at,yaw=(float(spot[0]),float(spot[1]),float(spot[2])+6),math.degrees(math.atan2(way[0],way[1]))%360
            if ranks and star and script in desk.DESKS:at,yaw=desk.furnish(self,script,town,at,output(self.campaign))
            self.count['people' if made[1]=='ACHR' else 'creatures']+=1
            if ranks:
                town.heard(script,self.voice if made[1]=='ACHR' else (0x2d,0,'beast'))
                if town.stand(made[0],script,at,yaw,made[1]):continue
            row=(made[0],at,yaw,made[1],ed+'Ref' if own else '')
            if room is None:self.loose.append(row)
            else:room.append((*row,bool(own),o['serial']))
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
