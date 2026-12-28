"""Read-only survey of TTW roads/encounter and quest references around two D.C. anchors."""
from collections import Counter
import json, math, mmap, struct, re
from pathlib import Path
from wastes.plugin_records import records, fields, body

def splitfid(raw, names):
    return names[raw>>24].lower(),raw&0xffffff
mo2=Path(r'D:\TTWVR\Filthy Flashlight')
gamedata=Path(r'D:\SteamLibrary\steamapps\common\Fallout New Vegas\Data')
profile=mo2/'profiles/FC Private Playtest'
target='fallout3.esm',0x07ea1f
entry={'Springvale':(-7217.642,-13202.84),'Fairfax Ruins':(-14996.86,-48794.94)}
mods=[mo2/'overwrite']+[mo2/'mods'/l[1:] for l in (profile/'modlist.txt').read_text(encoding='utf-8-sig').splitlines() if l.startswith('+')]+[gamedata]
plugins=[l.strip().lstrip('*') for l in (profile/'plugins.txt').read_text(encoding='utf-8-sig').splitlines() if l.strip() and not l.lstrip().startswith('#')]
width=13000.
placed={}
statics={}
cells={}
eligible=set()
for name in plugins:
    if name.lower()=='the wastes.esp':continue
    f=next((r/name for r in mods if (r/name).is_file()),None)
    if f is None:raise ValueError(f'Profile-listed plugin unavailable: {name}')
    with f.open('rb') as fp,mmap.mmap(fp.fileno(),0,access=mmap.ACCESS_READ) as m:
        first=next(records(m,tops=(b'WRLD',b'STAT',b'ACTI',b'DOOR',b'MSTT',b'FLOR')))
        if first[0]!=b'TES4':raise ValueError(name)
        names=[v.rstrip(b'\x00').decode('ascii') for k,v in fields(body(m,*first[2:5])) if k==b'MAST']+[name]
        if target[0] not in {s.lower() for s in names} and name.lower()!='falloutnv.esm':continue
        for typ,fid,flags,pos,n,groups in records(m,tops=(b'WRLD',b'STAT',b'ACTI',b'DOOR',b'MSTT',b'FLOR')):
            if typ in (b'STAT',b'ACTI',b'DOOR',b'MSTT',b'FLOR'):
                d=dict(fields(body(m,flags,pos,n)))
                key=splitfid(fid,names)
                statics[key]=(typ.decode(),d.get(b'EDID',b'').rstrip(b'\x00').decode('latin1'),d.get(b'MODL',b'').rstrip(b'\x00').decode('latin1'))
            elif typ in (b'CELL',b'REFR',b'ACHR',b'ACRE',b'NAVM'):
                world=next((splitfid(int.from_bytes(g,'little'),names) for kind,g in groups if kind==1),None)
                if world!=target:continue
                if typ==b'NAVM':
                    eligible.add(name)
                    continue
                d=dict(fields(body(m,flags,pos,n)))
                key=splitfid(fid,names)
                if typ==b'CELL':
                    if b'XCLC' in d:cells[key]=struct.unpack_from('<ii',d[b'XCLC'])
                    continue
                pose=d.get(b'DATA',b'')
                base=d.get(b'NAME',b'')
                if len(pose)<24 or len(base)!=4:continue
                world_pos=struct.unpack_from('<6f',pose)
                placed[key]={'pos':world_pos[:3],'heading_deg':math.degrees(world_pos[5]),'base':splitfid(int.from_bytes(base,'little'),names),'winner':name,'kind':typ.decode(),'deleted_or_disabled':bool(flags & (0x20|0x800)),'linked_door':b'XTEL' in d,'encounter_zone':b'XEZN' in d,'marker':d.get(b'FULL',b'').decode('latin1').rstrip('\x00') if b'XMRK' in d else ''}
def identify(key,r,at):
    detail=statics.get(r['base'],('','',''))
    return dict(r,ref=f'{key[0]}:{key[1]:06X}',distance_units=round(math.dist(at,r['pos'][:2]),2),static_edid=detail[1],mesh=detail[2])
report={}
for key,xy in entry.items():
    candidates=[identify(k,r,xy) for k,r in placed.items() if not r['deleted_or_disabled'] and math.dist(xy,r['pos'][:2])<width]
    candidates.sort(key=lambda x:x['distance_units'])
    road=[r for r in candidates if re.search(r'road|street|highway|asphalt',r['mesh'],re.I) and not re.search(r'barrier|sign|mail|post|litter|debris|cone',r['mesh'],re.I)]
    obstacles=[r for r in candidates if r['linked_door'] or r['encounter_zone'] or bool(re.search(r'trigger|raider|ambush|roadblock|barricade',r['static_edid'],re.I))]
    report[key]={'anchor':xy,'world_records_in_range':len(candidates),'road_candidate_count':len(road),'candidates_nearest':road[:14],'near_protected_markers':obstacles[:10]}
print(json.dumps({'scope':'winning-record survey, never vehicle clearance or gates','capital_world':'Fallout3.esm:07EA1F','plugins_with_capital_navmesh_records':sorted(eligible),'regions':report},indent=2))
