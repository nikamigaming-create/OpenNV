"""Plants, rocks and wrecks of the open country, all from the player's own New Vegas by reference."""
import numpy as np
from ..crosscountry.records import text
from . import standins
from .source import M
from .target import remembered,sources
def many(where,every,least,most,sink,*models):return [(m,where,every*len(models)**.5,least,most,sink) for m in models]
# The same mix OpenNV grows here. ``every`` is one chance in each square of so many metres beside a road; wild land gets fewer.
KINDS=[*many('open',15,.6,1.5,.05,'clutter/creosotebush/creosotebushlg','clutter/creosotebush/creosotebushsm','landscape/plants/nvsagebrush'),
 *many('open',17,.75,1.3,.03,'trees/barrel_cactus/nv_barrelcactus02','trees/prickly_pear_cactus/nv_pricklypearcactus02','landscape/trees/yuccacnv'),
 *many('open',26,.85,1.3,.05,'landscape/trees/yuccaanv','landscape/trees/yuccabnv'),
 *many('open',38,.8,1.3,.1,'landscape/trees/treejoshanv','landscape/trees/treejoshbnv','landscape/trees/treejoshcnv','landscape/trees/treejoshdnv'),
 *many('open',170,.7,1,.1,'landscape/trees/treedead01','landscape/trees/nvsassafrasdead01','landscape/trees/nvhoneymesquitewithered'),
 *many('open',26,.8,1.5,.2,'landscape/nv_rocks/nvn_rockcanyon12','landscape/nv_rocks/nvn_rockcanyon06','landscape/nv_rocks/nvn_rockcanyon13'),
 *many('slope',20,.9,2.1,.35,'landscape/nv_rocks/nvn_rockcanyon12','landscape/nv_rocks/nvn_rockcanyon06','landscape/nv_rocks/nvn_rockcanyon13','landscape/nv_rocks/nvn_rockcanyon19'),
 *many('slope',38,.7,1.5,.5,'landscape/nv_rocks/nvn_rockcanyon01','landscape/nv_rocks/nvn_rockcanyon03','landscape/nv_rocks/nvn_rockcanyon07','landscape/nv_rocks/nvn_rockcanyon08','landscape/nv_rocks/nvn_rockcanyon14'),
 *many('side',95,1,1,.05,'vehicles/carhulk01','vehicles/carhulk02','vehicles/carhulk03','dlcanch/vehicles/dlcanchtruckhulk05static','vehicles/car10hulk'),
 *many('ruin',420,1,1,.05,'architecture/suburban/houseruined01','architecture/suburban/houseruined02','architecture/suburban/houseruined03','vehicles/camper01','vehicles/wreckage/bushulkbackstatic01')]

def forms():
    """Which record of the player's load order draws a model."""
    return remembered('models.json',drawn)

def drawn():
    found={}
    for src in sources():
        for tag in (b'STAT',b'TREE',b'MSTT',b'SCOL'):
            for i,row in src.named(tag):
                m=text(dict(row).get(b'MODL',b'')).lower().replace('\\','/')
                if m:found.setdefault(m,(i,tag.decode()))
    for name,row in standins.RECORDS.items():
        found.setdefault(name+'.nif',row)
    return standins.fill(found,'.nif')

def plant(g,used):
    """Yield (form, x, y, z, yaw, scale). ``used`` answers whether something stands within some metres of a spot."""
    known=forms();missing=[];rng=np.random.default_rng(76);wide,high=g.hx*4096,g.hy*4096
    gy,gx=np.gradient(g.heights*8.,128.);slope=1-1/np.sqrt(gx*gx+gy*gy+1)
    for model,where,every,least,most,sink in KINDS:
        got=known.get(model+'.nif')
        if not got:missing.append(model);continue
        step=every*M;nx,ny=int(2*wide/step),int(2*high/step);n=nx*ny
        x=(np.tile(np.arange(nx),ny)+rng.random(n))*step-wide;y=(np.repeat(np.arange(ny),nx)+rng.random(n))*step-high
        i=np.clip(np.rint((x-g.x0)/128).astype(int)+1,0,len(g.x)-1);j=np.clip(np.rint((y-g.y0)/128).astype(int)+1,0,len(g.y)-1)
        road,town,lean,z=g.road[j,i],g.town[j,i],slope[j,i],g.heights[j,i]*8/M
        near=np.where(road<55,1.,np.where(town<70,.8,.09));dry=z>-2.6;mx,my=g.land.map(x,y);inside=(mx>4)&(my>4)&(mx<g.land.width-5)&(my<g.land.height-5)
        if where=='open':ok=(lean<.08)&(road>5.5)
        elif where=='slope':ok=(lean>.05)&(lean<.32)&(road>8);near=np.where(road<110,1.,.16)
        elif where=='side':ok=(road>5)&(road<9.5)&(lean<.05);near=np.ones(n)
        else:ok=(road>16)&(road<70)&(lean<.02);near=np.ones(n)
        ok&=dry&inside&(town>(12 if where=='ruin' else 3))&(rng.random(n)<near)
        for k in np.nonzero(ok)[0]:
            if used(x[k],y[k],9 if where=='ruin' else 2):continue
            size=float(rng.uniform(least,most));yield got[0],float(x[k]),float(y[k]),float(g.z(x[k],y[k]))-sink*M*size,float(rng.uniform(0,360)),size
    if missing:print('no such model in this load order:',missing)
