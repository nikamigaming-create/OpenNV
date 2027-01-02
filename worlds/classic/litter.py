"""What two centuries leave lying in a street: rubble along the walls, sheet metal, planks, tyres, paper, wrecks.

Only open air is touched, never a room; nothing lies before a door or on anybody's spot, and paths go round what is in the way.
How much there is depends on the town. People who sweep their steps have paper in the gutter at most.
"""
import math
import numpy as np
from .source import M
from .growth import forms
from .wild import boxes
from .paths import STEP,SIDE
HOW=(('Necropolis',1.),('Glow',1.),('Old Town',1.),('Boneyard',.9),('Den',.9),('Gecko',.7),('Reno',.75),('Junktown',.75),('Merchants',.8),('Heights',.12),('Hub',.85),('Klamath',.6),('Raiders',.5),('Vault 15',.6),
     ('Redding',.4),('Broken Hills',.4),('San Francisco',.45),('Modoc',.3),('Ghost Farm',.4),('Military Base',.35),('Sierra',.5),('Cathedral',.25),('Shady Sands',.1),('NCR',.12),('Vault City',.03),('Arroyo',.06),('Brotherhood',.1))
U='architecture/urban/';J='clutter/junk/'
# models; how far from the wall, in metres; one to so many square metres at full measure; room it needs; how wide it is to walk round; how deep it sits; laid along the wall
# Pieces made to go deeper than the rest of their kind: posts with their footings, a truss half under the ground.
DEEP={'clfencedestroyedendlt01':64,'clfencedestroyedendrt01':64,'junkwallcorner01':22,'trusswork01':120,'concretedivider01':3,'concretedivider02':3}
KINDS=((tuple(U+'rubblepiles/rubblepileedging01'+s for s in ('','brick')),(1.0,1.9),45,3.3,1.1,1,True),
 ((U+'decals/streetlitter01',U+'decals/streetlitter02',U+'decals/streetlitterdark01',U+'decals/streetlitterdark02'),(2.2,99),34,3.4,0,-7,False),
 (tuple(J+f'woodplanksgroup0{n}' for n in range(1,6)),(1.6,7),95,2.4,0,-4,False),
 (tuple(J+f'metalgroup0{n}' for n in range(1,5)),(1.6,9),110,2.4,0,-4,False),
 ((J+'tirestatic01',J+'tire01static',J+'cinderblock01static'),(.6,6),60,.6,0,0,False),
 ((J+'tirepile01',J+'tirepile02',J+'tirestack02','clutter/barrelpile02'),(1.8,4),420,3.,1.9,3,False),
 (('clutter/barrel02','clutter/barrel03static','clutter/garbagecan/garbagecanurban01','clutter/dumpster/dumpsteraltstorage01'),(.7,1.5),80,1.,.7,1,True),
 ((U+'rubble/rubchunk02',U+'rubble/rubchunk05',U+'rubble/rubchunk04',U+'rubble/concreteslab01'),(3.4,99),130,3.2,2.1,8,False),
 (('vehicles/wreckage/car01hulkbodystatic','vehicles/wreckage/car03hulkbodystatic','vehicles/wreckage/car03hulkbodystatic02'),(4.6,99),260,4.6,2.9,4,False),
 (('vehicles/wreckage/carstack01','vehicles/wreckage/carstack03'),(4.,99),1500,4.8,3.,3,False),
 ((U+'rubble/trusswork01','architecture/suburban/rubblepiles/suburbanrubblepilesm01'),(5.5,99),420,5.,3.4,5,False),
 # What is left of taller things: a slab of an upper floor standing in the street, beams, lamps, and what people dragged across it.
 ((U+'rubble/bld03chunk01',),(4.2,99),520,4.6,2.4,60,False),
 ((U+'rubble/ibeam01',U+'rubble/ibeam02',U+'rubble/ibeam03'),(2.4,99),190,2.6,1.3,6,False),
 ((U+'streetdressing/streetlight01',U+'streetdressing/streetlight02',U+'streetdressing/streetlight03'),(2.,4.5),330,1.4,.4,4,True),
 (('architecture/paradisefalls/parkinglot/jerseybarricade01','architecture/paradisefalls/parkinglot/jerseybarricade03','clutter/junk/roadblock01','architecture/wasteland/highway/concretedivider01','architecture/wasteland/highway/concretedivider02'),(2.6,99),210,2.2,1.1,0,False),
 (('clutter/clfence/clfencedestroyedendlt01','clutter/clfence/clfencedestroyedendrt01','architecture/wasteland/junkwallcorner01'),(3.2,99),380,3.,1.6,3,False),
 (('clutter/sandbag/sandbag_straight01','clutter/sandbag/sandbag_90degrees'),(2.6,8),420,3.2,1.8,2,True),
 (('landscape/trees/nvdatepalm01',),(4.5,99),480,3.2,.7,6,False))

def reach(solid,most):
    """How many squares away the nearest wall is, eight ways round."""
    far=np.where(solid,0,most+1).astype('i2');now=solid.copy()
    for n in range(1,most+1):
        wide=now.copy()
        for a,b in ((0,1),(1,0),(0,-1),(-1,0)):wide|=np.roll(now,(a,b),(0,1))
        if n%2:
            for a,b in ((1,1),(1,-1),(-1,1),(-1,-1)):wide|=np.roll(now,(a,b),(0,1))
        far[wide&~now]=n;now=wide
    return far

def scatter(paths,refs,arrivals=()):
    """Rows for the plugin writer: (form, x, y, z, yaw, scale). ``arrivals``: where somebody stands who comes out of a house."""
    known=forms();bottom=boxes();out=[];told={};missing=set();rng=np.random.default_rng(2077)
    doors=np.array([r[1][:2] for r in refs if '_door_' in r[0]]+[at[:2] for at in arrivals] or [(1e9,1e9)]);things=np.array([r[1][:2] for r in refs if '_cell_' not in r[0] and '_floor_' not in r[0]] or [(1e9,1e9)])
    for name,lo,open_,solid,level in paths.yards:
        much=next((v for k,v in HOW if k in name),.4)
        if much<=0 or not open_.any():continue
        most=24;far=reach(solid,most);keep=open_.copy();rows,cols=np.nonzero(open_);area=len(rows)*(STEP/M)**2;gy,gx=np.gradient(far.astype('f4'));count=0
        mine=lambda p:p[(np.abs(p-(lo+np.array(open_.shape[::-1])/2)*STEP)<np.array(open_.shape[::-1])*STEP*.6).all(1)]
        near=[(mine(doors),3.2*M),(mine(things),1.5*M)]
        for models,(a,b),every,room,stops,sink,along in KINDS:
            got=[(m,known[m+'.nif'][0]) for m in models if m+'.nif' in known and m in bottom];missing|={m for m in models if m+'.nif' not in known}
            if not got or much<.2 and stops:continue
            want=int(area/every*much+rng.random());tries=0
            while want>0 and tries<want*9+60:
                tries+=1;n=int(rng.integers(len(rows)));j,i=int(rows[n]),int(cols[n]);d=far[j,i]*STEP/M
                if not a<=d<=b:continue
                q=math.ceil(room*M/STEP/2);box=np.s_[max(0,j-q):j+q+1,max(0,i-q):i+q+1]
                if not (keep[box].mean()>(.52 if along else .93)):continue
                # A narrow alley stays an alley.
                if stops and far[max(0,j-9):j+10,max(0,i-9):i+10].max()*STEP/M<stops+2.1:continue
                x,y=(lo[0]+i+.5)*STEP,(lo[1]+j+.5)*STEP
                if any(len(p) and (np.hypot(p[:,0]-x,p[:,1]-y)<r+room*M*.35).any() for p,r in near):continue
                u,v=float(gx[j,i]),float(gy[j,i])
                if along and u*u+v*v<.05:continue
                # Its long side is its own y, so it lies across the way that leads from the wall.
                yaw=(math.degrees(math.atan2(u,v))+90+(180 if rng.random()<.5 else 0))%360 if along else float(rng.uniform(0,360))
                model,form=got[int(rng.integers(len(got)))];size=float(rng.uniform(.86,1.12)) if sink!=-7 else float(rng.uniform(.8,1.3));low=bottom[model][2]*size+DEEP.get(model.split('/')[-1],sink)
                out.append((form,x,y,level+3-low,yaw,size));keep[box]=False;want-=1;count+=1
                if stops:
                    k=math.ceil(stops*M/STEP)
                    for g in range(j-k,j+k+1):
                        for h in range(i-k,i+k+1):
                            if (g-j)**2+(h-i)**2>k*k:continue
                            s,t=int(lo[0]+h),int(lo[1]+g);sheet=paths.free.get((s//SIDE,t//SIDE))
                            if sheet is not None:sheet[t%SIDE,s%SIDE]=False
        told[name]=count
    print('  in the streets:',sum(told.values()),told,'missing',sorted(missing),flush=True);return out

def arrival(paths,rows,name,middle):
    """Where somebody who travels here should stand: open sky, room on every side, as near the middle of the town as that allows."""
    yard=next((y for y in paths.yards if y[0]==name),None)
    if yard is None:return middle
    _,lo,open_,_,_=yard;spots=np.array([r[1:3] for r in rows]);room=reach(~open_,9);n=int(room[open_].max()) if open_.any() else 0
    for least in range(min(n,7),0,-1):
        j,i=np.nonzero(open_&(room>=least));p=np.stack([(lo[0]+i+.5)*STEP,(lo[1]+j+.5)*STEP],1);order=np.argsort(np.hypot(p[:,0]-middle[0],p[:,1]-middle[1]))
        for x,y in p[order[:4000]]:
            if not len(spots) or np.hypot(spots[:,0]-x,spots[:,1]-y).min()>2.6*M:return float(x),float(y)
    return middle
