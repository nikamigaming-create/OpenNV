"""Compile a reproducible route-state contract from the authored road/loot tables.

No form records, game locations, or current saves are touched by this tool.
"""
from pathlib import Path
import argparse,csv,hashlib,json

DOC=Path(__file__).resolve().parents[1]/'docs/wastes'
REGIONS=tuple(f'R{i}' for i in range(1,9))
VERSION='shattered-america-road-seed/v1'
POOLS=('service','garage','electrical','pantry','garage','electrical','clinic','service')
SAFETY={
    'main':('visible_checkpoint','clear_lane_roadside_wreck','lookout','quiet_warning_marks'),
    'bypass':('quiet','parked_trader','parked_motorist','wayfinder'),
    'dead end':('clear_spur','silent_wreck','stranded_driver','old_camp'),
}
def load():
    with (DOC/'roads.csv').open(newline='',encoding='utf-8-sig') as f:
        rr=list(csv.DictReader(f))
    atlas={}
    for row in rr:
        region,route=row['region'],row['route']
        if region=='TTW' and route=='feeder':continue  # protected external links, not a generated leg
        if region not in REGIONS or route not in SAFETY:raise ValueError(row)
        if (region,route) in atlas:raise ValueError('duplicate road family')
        atlas[region,route]=row
    if len(atlas)!=24:raise ValueError('eight complete authored regions expected')
    for i,r in enumerate(REGIONS):
        m,b,d=[atlas[r,x] for x in ('main','bypass','dead end')]
        if (m['from'],m['to'])!=(b['from'],b['to']) or m['risk']!='high' or b['risk']!='low':
            raise ValueError('missing safe alternate')
        if d['risk']!='low' or d['to'] in (m['from'],m['to']):
            raise ValueError('dead end must stay separate from through destinations')
        if i and atlas[REGIONS[i-1],'main']['to']!=m['from']:
            raise ValueError(f'broken chain {r}')
    with (DOC/'loot.csv').open(newline='',encoding='utf-8-sig') as f:
        loot=list(csv.DictReader(f))
    tables={k:[row for row in loot if row['pool']==k] for k in sorted(set(POOLS))}
    for k,pool in tables.items():
        if sum(int(x['percent']) for x in pool)!=100 or any(int(x['percent'])<=0 for x in pool):
            raise ValueError(f'bad loot odds: {k}')
    return atlas,tables
def rng(seed,*scope):
    blob=json.dumps([VERSION,seed,*scope],ensure_ascii=True,separators=(',',':')).encode()
    return int.from_bytes(hashlib.sha256(blob).digest()[:8],'big')
def pick(seed,pool,tables,r):
    v=rng(seed,r,'off_lane_cache',pool)%100
    for row in tables[pool]:
        v-=int(row['percent'])
        if v<0:return {k:row[k] for k in ('item_editor_id','count','origin_local_id','winning_plugin')}
    raise AssertionError(pool)
def assemble(seed,coast,atlas,tables):
    if not 0<=seed<2**64:raise ValueError('seed must be uint64')
    west=coast=='mojave'
    if not west and coast!='capital':raise ValueError('unknown origin')
    segments=[]
    for r in REGIONS if west else reversed(REGIONS):
        segment={'id':r,'roads':[]}
        for typ,kind in SAFETY.items():
            d=atlas[r,typ]; a=d['from'];b=d['to']
            if not west and typ!='dead end':a,b=b,a
            locs=[x.strip() for x in d['encounter_sites'].split('|')]
            order=locs if west or typ=='dead end' else list(reversed(locs))
            road={'id':r+'/'+typ.replace(' ','_'),'from':a,'to':b,'road':d['road'],'one_way_minutes':int(d['minutes_one_way']),'risk':d['risk'],'turnaround_required':typ=='dead end','placed_runtime':False}
            road['sites']=[{'id':f'{road["id"]}/{loc}','name':loc,'variant':kind[rng(seed,r,typ,loc)%len(kind)],'spawn_policy':'authored pocket off the live carriageway; do not activate while visible'} for loc in order]
            if typ=='dead end':
                pool=POOLS[int(r[1:])-1]
                road['one_time_cache']=pick(seed,pool,tables,r)
            segment['roads'].append(road)
        segments.append(segment)
    return {'version':VERSION,'seed':seed,'origin':coast,'destination':'capital' if west else 'mojave','region_plans':segments}
def check(atlas,tables):
    def identity(plan):
        return {s['id']:{r['id']:[sorted([(e['id'],e['variant']) for e in r['sites']]),r.get('one_time_cache')] for r in s['roads']} for s in plan['region_plans']}
    def chain(p):
        for i in (0,1):
            routes=[r['roads'][i] for r in p['region_plans']]
            assert len(routes)==8 and all(a['to']==b['from'] for a,b in zip(routes,routes[1:]))
    seen=set()
    for seed in range(256):
        a=assemble(seed,'mojave',atlas,tables);b=assemble(seed,'capital',atlas,tables)
        assert a==assemble(seed,'mojave',atlas,tables)
        assert identity(a)==identity(b)
        chain(a);chain(b)
        seen.add(json.dumps(identity(a),sort_keys=True))
    assert len(seen)>240
    print(f'256 repeatable seeds, both directions share site identity/loot, 24 authored routes, {len(seen)} unique profiles; no runtime test.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=7841)
    p.add_argument('--origin',choices=('mojave','capital'),default='mojave')
    p.add_argument('--check',action='store_true')
    a=p.parse_args(); atlas,tables=load()
    if a.check:check(atlas,tables)
    else:print(json.dumps(assemble(a.seed,a.origin,atlas,tables),indent=2))

