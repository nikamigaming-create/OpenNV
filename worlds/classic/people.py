"""Everyone who stands in the old towns, what they wear and carry, and what lies in the cupboards.

Who they are and where they stand is read from the player's own game while building.
Faces, bodies and clothes are ones that New Vegas already has.
"""
import hashlib,math
from collections import defaultdict,Counter
import numpy as np
from ..crosscountry import records as R
from ..crosscountry.records import sub,rec,ref,ui,u,text,P
from . import brought,cast,core,desk,owned,wares
from .source import TURN,M,output,place
from .target import sources
from .wares import THINGS
WASTELANDER,RAIDER,BRAHMIN,SANDBOX,GUARD=0x41e7d,0x21476,0x21472,0x18e6a,0x200d5
BEASTS={'mabrom':'CrBrahmin','maddog':'CrDog','mamtnt':'CrSuperMutant1GunA','mamtn2':'CrSuperMutant2GunA','mamurt':'CrMoleRat','mamrat':'CrMoleRat','masrat':'VCrGiantRatTier1TypeSmallC','mabran':'NVRatCaveROUS',
 'magcko':'NVCrGoldenGecko','magko2':'NVCrGecko','mascp2':'VCrRadscorpionTier1TypeSmallA','maantt':'CrAnt1Worker','maplnt':'CrSporePlant','mahand':'SSHQMrHandyJanitor','marobt':'CrSentryBotGL'}
# Those that go for anybody they see, and dogs that the old game calls wild. New Vegas's own packs come with the right enemies.
FIERCE={'mamurt','mamrat','masrat','mabran','magcko','magko2','mascp2','maantt','maplnt','marobt'}
SIZE={'masrat':.65,'mamrat':1.25}                    # where the old animal is smaller or larger than New Vegas's
AWAY=0x800                                           # a reference that is not there until a script shows it
FALLEN=0x80                                          # the old mark on a body that lies there dead
HOSTILE_TOWNS={'raiders','mbent','mbclose'}
ROUNDS={29,30,95,31,111,35,36,33,34,39,38,163,363,357,359}
FOOD={'Weap10mmPistol':'Ammo10mm','Weap10mmSubmachineGun':'Ammo10mm','WeapNV44Revolver':'Ammo44magnum','WeapNVHuntingShotgun':'Ammo12Ga','WeapHuntingRifle':'Ammo308','WeapNVAssaultCarbine':'Ammo5mm','WeapMinigun':'Ammo5mm','WeapLaserRifle':'AmmoMicroFusionCell','WeapSniperRifle':'Ammo308','WeapNV127mmPistol':'Ammo127mm'}
# The animal and the mutant everybody remembers have a body of their own in this game.
BODIES={('fallout-1','junkdog'):'FFEU255Dogmeat',('fallout-2','hcmarcus'):'JacobstownMarcus'}
STEP={0:(.866,-.5),1:(.866,.5),2:(0,1),3:(-.866,.5),4:(-.866,-.5),5:(0,-1)}
def pick(row,*key):return row[int(hashlib.sha1(repr(key).encode()).hexdigest()[:8],16)%len(row)]

class Folk:
    def __init__(self,campaign,key,own):
        self.campaign,self.key,self.own=campaign,key,own;self.npcs=bytearray();self.beasts=bytearray();self.boxes=bytearray();self.loose=[];self.heavy={};self.own_records={k:b'' for k in ('RACE','ARMO','FURN','LIGH','PACK')};self.whose={};self.brought={};self.refs={};self.count=Counter();self.lost=Counter();self.names={}
        self.things=THINGS;self.own_wares=wares.own(campaign,key,own);self.next={'npc':own|0x300000,'beast':own|0x310000,'box':own|0x320000};self.items={};self.faces=defaultdict(list);self.base={};race={};want=set(THINGS.values())|set(FOOD.values());self.cast=[p for row in cast.everybody().values() for p in row if p.campaign==campaign];self.dress=core.clothes();self.worn={};self.hair={};self.beards={};self.eyes={};self.donors={};self.races=race
        wear={n.lower() for b in self.dress.values() for n in cast.garments(filter(None,(b['Outfit'],b.get('Helmet'),*b.get('Outfits',()))))}|{n.lower() for p in self.cast for n in cast.garments(p.wears)};donors={p.face for p in self.cast if p.face}
        for n,src in enumerate(sources()):
            if n==0:
                for i,r in src.named(b'RACE'):race[i]=text(dict(r)[b'EDID'])
                for i,r in src.named(b'CREA'):
                    e=text(dict(r).get(b'EDID',b''))
                    if e in BEASTS.values() or e=='JacobstownMarcus':self.base[e]=(i,r)
                for i,r in src.named(b'HAIR'):self.hair[text(dict(r)[b'EDID'])]=i
                for i,r in src.named(b'HDPT'):
                    self.beards[text(dict(r)[b'EDID'])]=i
                for i,r in src.named(b'EYES'):self.eyes[text(dict(r)[b'EDID'])]=i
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
    def ware(self,pid):
        """An old thing in the new game: one of its own things, or a record of ours."""
        return self.own_wares[pid][0] if pid in self.own_wares else self.items.get(THINGS.get(pid))
    def id(self,kind):i=self.next[kind];self.next[kind]+=1;return i
    def goods(self,rows,scale=1):
        """Old things, in this game's words."""
        out=Counter()
        for o in rows:
            form=self.ware(o['pid'])
            if not form:self.lost[o['pid']]+=1;continue
            n=max(1,min(o.get('quantity') or 1,400));out[form]+=n*12 if o['pid'] in ROUNDS else n
        return [(f,min(n,400)) for f,n in out.items()]
    def lot(self,art,sex,seed):
        """Somebody of the crowd: a face of this game, and clothes that fit the old picture. The same seed gives the same one."""
        who=self.dress.get(art) or self.dress['nfpeas' if sex=='f' else 'nmpeas'];kind=who.get('Cast') or 'any'
        pool=self.faces['old'+sex] if kind=='old' else self.faces[kind] if kind in ('child','ghoul') else [q for r in who.get('Races',('any',)) for q in self.faces[r+sex]]
        suit=pick(who.get('Outfits') or [who['Outfit']],*seed,'suit')
        return pick(pool,*seed)[1],kind,cast.garments(filter(None,(suit,who.get('Helmet'))))
    def person(self,o,name,ed,hostile,star=None,ranks=(),sells=0,dead=False,seed=None):
        """One person of the old game as a record. ``star`` is their description; anybody else is drawn by ``seed``."""
        from . import bulk
        from .looks import Looks
        art=o['art'].replace('\\','/').split('/')[-1][:6];sex=art[1] if art[1] in 'mf' else 'm';look=art[2:6];looks=None
        if star and star.face:
            looks=Looks(star,self.donors[star.face],self);row,kind=looks.row,looks.kind;suit=cast.garments(star.wears) or self.lot(art,sex,(self.campaign,seed or ed))[2]
        else:row,kind,suit=self.lot(art,sex,(self.campaign,seed or ed))
        d=dict(row);female=ui(d[b'ACBS'][:4])&1
        items=[(self.worn[n.lower()],1) for n in suit]+([] if kind=='child' else self.goods(o['inventory']))
        big=bulk.dress(self,looks,suit[0],output(self.campaign)/'meshes/FCWorlds/people') if looks and star.script in bulk.HEAVY else None
        if big:items[0]=(big[1],1)
        for w,a in FOOD.items():
            if kind!='child' and any(i==self.items.get(w) for i,_ in items) and not any(i==self.items.get(a) for i,_ in items):items.append((self.items[a],24))
        keep={b'OBND',b'MODL',b'ACBS',b'VTCK',b'RNAM',b'EAMT',b'AIDT',b'CNAM',b'DATA',b'DNAM',b'PNAM',b'HNAM',b'LNAM',b'ENAM',b'HCLR',b'FGGS',b'FGGA',b'FGTS',b'NAM5',b'NAM6',b'NAM7'}
        out=sub('EDID',ed);faction=RAIDER if hostile else WASTELANDER;done=False
        for k,v in looks.fields() if looks else row:
            if k not in keep:continue
            if k==b'RNAM' and big:v=u(big[0])
            if k==b'ACBS':v=u(female|0x10)+v[4:8]+P('<H',6)+v[10:16]+bytes(4)+v[20:22]+bytes(2)
            if k==b'VTCK':v=u(0x2d+female) if kind not in ('ghoul','child') else v;self.voice=(ui(v),female,kind)
            # Some whose faces are borrowed have no health of their own, which would leave ours next to dead.
            # Somebody without any lies there as a body.
            if k==b'DATA':v=P('<i',0 if dead else max(40,int.from_bytes(v[:4],'little',signed=True)))+v[4:]
            if k==b'AIDT':
                for i,n in items:out+=sub('CNTO',P('<Ii',i,n))
                v=bytes([2 if hostile else 0,3 if hostile or ranks or look in ('cmbt','powr','metl','bmet') else 2,50,50,0,0,0,0])+u(sells)+v[12:14]+bytes([1 if ranks else 0])+bytes(5)
            if k==b'CNAM' and star and star.script in desk.DESKS:out+=sub('PKID',desk.ids(self.own)[1])
            if k==b'CNAM':out+=sub('PKID',GUARD if look=='powr' else SANDBOX)
            out+=sub(k.decode(),v)
            if k==b'OBND':out+=sub('FULL',name)
            if k==b'ACBS' and not done:out+=b''.join(sub('SNAM',P('<IB3x',f,0)) for f in (faction,*ranks));done=True
        i=self.id('npc');self.npcs+=rec('NPC_',i,out);return i,'ACHR'
    def beast(self,art,name,ed,hostile,body=None,ranks=(),dead=False):
        base=self.base.get(body or BEASTS[art])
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
    def settle(self,x,origin,middle,town=None,room=None,homes=None):
        """Put everyone of one map in place, out of doors or, with a list as ``room``, inside. Each row of that list is the
        form, the place, the way it faces, ACHR or ACRE, its editor name or nothing, whether scripts call it by name, and its number on the old map."""
        stem=x.name.rsplit('-',1)[0];run=dict(owned.scripts(self.campaign,stem));sharing=defaultdict(list);kinds=owned.kinds(self.campaign,'pro_crit');hostile=stem in HOSTILE_TOWNS;known=[]
        new=brought.ready(self.campaign,x,place,getattr(town,'MOVED',()));keys={o['serial']:one.key for o,one in new};run.update({o['script']:one.script for o,one in new})
        everybody=[o for o in x.objects if o['type']==1]+[o for o,_ in new]
        for o in everybody:sharing[run.get(o['script'])].append(o['serial'])
        for o in everybody:
            art=o['art'].replace('\\','/').split('/')[-1][:6];ed=f"{self.key}_{stem}_{o['serial']}".replace('-','_');script=run.get(o['script']);holders=sorted(sharing[script])
            alone=script and len(holders)==1;star=cast.described(self.campaign,script,stem,holders.index(o['serial']),len(holders)) if script else None
            own=star.name if star and star.name else owned.called(self.campaign,script) if alone else None;kind=owned.plain(kinds.get(o['pid']&0xffffff) or '') or ''
            if not star and kind in {p.name for p in self.cast}:kind=(owned.described(self.campaign,script) if script else '') or 'Townsperson'
            name=(own or kind or 'Townsperson').encode('cp1252','ignore').decode('cp1252')
            ranks=town.ranks(script) if town and script and script not in town.STILL else ()
            dead=len(o['values'] or ())>4 and bool(o['values'][4]&FALLEN)
            if art in BEASTS:made=self.beast(art,name,ed,not star and (hostile and art.startswith('mamt') or art in FIERCE or name.startswith('Wild')),BODIES.get((self.campaign,script)),ranks,dead)
            elif art=='magunn':made=None
            else:made=self.person(o,name,ed,hostile and stem=='raiders',star,ranks,town.SHOP if ranks and script=='killian' else 0,dead,script if alone else None)
            if not made:self.lost[art]+=1;continue
            if own:known.append(own)
            home = homes.get(o['tile']) if homes else None
            spot = home.spot(o['at']) if home else TURN @ (np.array(o['at'], 'f8') - middle) * M + origin
            dx, dz = STEP[o['rotation'] % 6]
            way = TURN @ np.array([dx, 0, dz])
            at,yaw=(float(spot[0]),float(spot[1]),float(spot[2])+6),math.degrees(math.atan2(way[0],way[1]))%360
            if ranks and star and script in desk.DESKS:
                at, yaw = desk.furnish(self, script, town, at, output(self.campaign), home)
            self.count['people' if made[1]=='ACHR' else 'creatures']+=1
            self.whose[made[0]]=script,o['pid'],(stem,int(x.name.rsplit('-',1)[1]))
            if o['serial'] in keys:self.brought[made[0]]=keys[o['serial']]
            if ranks:
                town.heard(script,self.voice if made[1]=='ACHR' else (0x2d,0,'beast'))
                number = town.stand(made[0], script, at, yaw, made[1], self.away(made[0]), home)
                if number:
                    self.refs[made[0]] = number
                    continue
            row=(made[0],at,yaw,made[1],ed+'Ref' if own else '')
            if home:
                home.people.append((*row, o['serial']))
            elif room is None:self.loose.append(row)
            else:room.append((*row,bool(own),o['serial']))
        return known
    def away(self,form):
        """The flag for a reference of somebody whom a script has yet to bring."""
        return AWAY if form in self.brought else 0
    def cupboards(self,x):
        """Serial numbers of what can be opened or picked up."""
        out={};names=owned.kinds(self.campaign,'pro_item')
        for o in x.objects:
            if o['type']!=0:continue
            if o['subtype']==1:out[o['serial']]=('box',names.get(o['pid'],'Container').split(' (')[0],self.goods(o['inventory']))
            else:
                form=self.ware(o['pid'])
                if form:out[o['serial']]=('thing',form)
        return out
    def box(self,ed,name,mesh,bounds,goods):
        i=self.id('box');said=sub('EDID',ed)+sub('OBND',P('<6h',*bounds))+sub('FULL',name.encode('cp1252','ignore').decode('cp1252'))+sub('MODL',mesh)
        for f,n in goods:said+=sub('CNTO',P('<Ii',f,n))
        self.boxes+=rec('CONT',i,said+sub('DATA',P('<Bf',0,0)));self.count['cupboards']+=1;return i
