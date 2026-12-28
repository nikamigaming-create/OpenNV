"""Every record of somebody else's plugin that ours changes: python worlds/tools/list-base-changes.py <our plugin>...

A record of the game that two mods change belongs to whichever is loaded last, so the shorter this list, the better.
"""
import sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from worlds.crosscountry import records as R

def places():
    """Where each master lies: in the game, or in the mods of Tale of Two Wastelands."""
    try:return {source.name:source.path for source in R.sources()}
    except FileNotFoundError:return {p.name:p for p in R.GAME.glob('*.es[mp]')}

def rows(path,tops=None):
    raw=Path(path).read_bytes()
    for tag,form,flags,at,size,_ in R.records(raw,tops=tops) if tops else R.records(raw):yield tag,form,flags,list(R.fields(R.body(raw,flags,at,size)))

def masters(path):
    return [R.text(v) for k,v in next(rows(path))[3] if k==b'MAST']

def changed(path):
    """Our version of each record whose number belongs to a master."""
    names=masters(path)
    for tag,form,flags,fields in rows(path):
        if tag!=b'TES4' and form>>24<len(names):yield names[form>>24],tag,form&0xffffff,flags,fields

def difference(ours,theirs):
    """Which fields are not as in the master, by name."""
    a,b=Counter(k+v for k,v in ours),Counter(k+v for k,v in theirs)
    return sorted({row[:4].decode() for row in (a-b)+(b-a)})

def main(paths):
    where=places()
    for path in paths:
        found=defaultdict(dict)
        for master,tag,form,flags,fields in changed(path):found[master][tag,form]=(flags,fields)
        print(f'{Path(path).name}: {sum(map(len,found.values()))} records of others')
        for master,wanted in found.items():
            if master not in where:print(f'  {master}: {len(wanted)} records, not compared');continue
            home=len(masters(where[master]))
            for tag,form,flags,theirs in rows(where[master],tuple({t for t,_ in wanted}|({b'WRLD',b'CELL'} if any(t==b'CELL' for t,_ in wanted) else set()))):
                if (tag,form&0xffffff) not in wanted or form>>24!=home:continue
                ours=wanted.pop((tag,form&0xffffff));name=next((R.text(v) for k,v in theirs if k==b'EDID'),'')
                print(f"  {master} {tag.decode()} {form&0xffffff:06X} {name}: {', '.join(difference(ours[1],theirs)) or 'same as in the master'}")
            for tag,form in wanted:print(f'  {master} {tag.decode()} {form:06X}: not found there')

if __name__=='__main__':main(sys.argv[1:])
