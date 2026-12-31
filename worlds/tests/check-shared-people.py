"""Everyone of a finished world against the shared core: the right clothes, hair and size, and one face each.

Reads the plugin's own bytes. How a face looks in the game is for the simulator and the headset.
"""
import json
import re
import sys
from functools import lru_cache
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from worlds.crosscountry import records as R
from worlds.classic import brought, bulk, cast, core, desk, junktown, owned
from worlds.classic.build import payload
from worlds.classic.looks import Looks
from worlds.classic.target import EXPORT,sources


@lru_cache(None)
def residents(campaign, stem):
    """Match a plugin serial to a script and its place on one floor. Display names may repeat."""
    from worlds.classic.people import FALLEN
    paths = sorted((EXPORT / campaign / 'maps').glob(stem.replace('_', '?') + '-*.json'))
    levels = {int(path.stem.rsplit('-', 1)[1]) for path in paths}
    result = defaultdict(set)
    for path in paths:
        name, level = path.stem.rsplit('-', 1)
        scripts = owned.scripts(campaign, name)
        people = defaultdict(list)
        for obj in json.loads(path.read_text(encoding='utf8'))['objects']:
            if obj['type'] != 1:
                continue
            values = obj['values'] or ()
            dead = len(values) > 4 and bool(values[4] & FALLEN)
            people[scripts.get(obj['script'])].append((obj['serial'], dead))
        ignore = junktown.MOVED if campaign == junktown.TOWN and name in junktown.MAPS else ()
        new = [one for one in brought.newcomers(campaign, name) if one.maker not in ignore
               and (one.level if one.level in levels else min(levels)) == int(level)]
        for index, one in enumerate(new):
            people[one.script].append((brought.FIRST + index, False))
        for script, holders in people.items():
            for rank, (serial, dead) in enumerate(sorted(holders)):
                person = cast.described(campaign, script, name, rank, len(holders))
                result[serial].add((script, person.key if person and person.face else None, dead))
    return result


def expected(campaign, editor, scripts):
    placed = re.fullmatch(r'[^_]+_(.+)_(\d+)', editor)
    if not placed:
        # An actor summoned by a town's own script has that script's editor name and faction.
        script = editor.partition('_')[2]
        cast_members = cast.everybody().get((campaign, script), ())
        if scripts != {script} or len(cast_members) != 1:
            raise ValueError(f'{editor} has no unique script owner')
        person = cast_members[0]
        return script, person.key if person.face else None, False
    stem, serial = placed.groups()
    possible = residents(campaign, stem).get(int(serial), set())
    if scripts:
        possible = {entry for entry in possible if entry[0] in scripts}
    if len(possible) != 1:
        raise ValueError(f'{editor} has {len(possible)} matching source identities')
    return next(iter(possible))

def forms(tag):
    """{form: its name} of one kind of record in the masters."""
    return {i:R.text(dict(r).get(b'EDID',b'')) for src in sources() for i,r in src.named(tag)}

def faults_of(person,d,row,on,hair,own,base):
    """What a described person has that their description does not say, or the other way round."""
    expected_clothes = [name.lower() for name in cast.garments(person.wears)]
    if on[:len(expected_clothes)] != expected_clothes:
        yield 'wrong clothes', on[:len(expected_clothes)]
    if (hair.get(R.ui(d[b'HNAM'])) if b'HNAM' in d else None)!=person.hair:yield 'wrong hair',
    if bool(R.ui(d[b'ACBS'][:4])&1)!=person.female:yield 'wrong sex',
    size=lambda form:own.get(form,'').split('_')[1:2]==[person.script]
    if person.script in bulk.HEAVY and not (size(R.ui(d[b'RNAM'][:4])) and size(R.ui(next(v for k,v in row if k==b'CNTO')[:4]))):yield 'not their own size',
    if person.script in desk.DESKS and next(R.ui(v[:4]) for k,v in row if k==b'PKID')!=desk.ids(base)[1]:yield 'does not sit at their desk',

def face_matches(data, face):
    for field, expected_values in ((b'FGGS', face.even), (b'FGGA', face.uneven), (b'FGTS', face.skin)):
        raw = data.get(field, b'')
        if len(raw) != 4 * len(expected_values):
            return False
        if not np.allclose(np.frombuffer(raw, '<f4'), expected_values, atol=1e-4):
            return False
    return True


def main(campaign):
    esp,files=payload(campaign);raw=next(p for r,p in files.items() if r.name==esp).read_bytes();faults=[];own={};talks_as={}
    worn={i:n.lower() for i,n in forms(b'ARMO').items()};hair=forms(b'HAIR')
    for t,i,fl,p,n,path in R.records(raw,tops=(b'RACE',b'ARMO',b'FACT')):
        if t==b'FACT':talks_as[i]=R.text(dict(R.fields(R.body(raw,fl,p,n)))[b'EDID']).split('Is_')[-1]
        if t in (b'RACE',b'ARMO'):
            own[i]=R.text(dict(R.fields(R.body(raw,fl,p,n)))[b'EDID'])
            if t==b'ARMO':worn[i]=own[i].split('_')[-1].lower()
    spoken={name for name in talks_as.values() if name in owned.programs(campaign)}
    described = {p.key: p for row in cast.everybody().values() for p in row if p.campaign == campaign and p.face}
    donors = {p.face for p in described.values()}
    records = {i: row for i, row in next(sources()).named(b'NPC_') if i in donors}
    folk = SimpleNamespace(races=forms(b'RACE'))
    allowed = {name.lower() for binding in core.clothes().values()
               for name in cast.garments([binding['Outfit'], *binding.get('Outfits', ())])}
    allowed.update(name.lower() for person in described.values() for name in cast.garments(person.wears)[:1])
    clothes, looks, people = Counter(), {}, 0
    for t,i,fl,p,n,path in R.records(raw,tops=(b'NPC_',)):
        if t!=b'NPC_':continue
        row=list(R.fields(R.body(raw,fl,p,n)));d=dict(row);who=R.text(d[b'FULL']);people+=1
        on=[worn[R.ui(v[:4])] for k,v in row if k==b'CNTO' and R.ui(v[:4]) in worn]
        health=int.from_bytes(d[b'DATA'][:4],'little',signed=True)
        editor = R.text(d[b'EDID'])
        scripts = {talks_as.get(R.ui(v[:4])) for k, v in row if k == b'SNAM'} & spoken
        try:
            _, key, dead = expected(campaign, editor, scripts)
        except ValueError as error:
            faults.append((who, str(error)))
            continue
        if health < 40 and not (health == 0 and dead):
            faults.append((who, 'next to dead'))
        if dead and health != 0:
            faults.append((who, 'should be a body'))
        if not on:faults.append((who,'has no clothes'));continue
        clothes[on[0]]+=1
        if on[0] not in allowed:
            faults.append((editor, 'unknown outfit', on[0]))
        if key is None:
            continue
        person = described[key]
        if person.name and who != person.name:
            faults.append((editor, 'wrong name', who, person.name))
        faults.extend((key, *fault) for fault in faults_of(person, d, row, on, hair, own, i & 0xff000000))
        if not face_matches(d, Looks(person, records[person.face], folk).face):
            faults.append((key, 'wrong face'))
        head = tuple(d.get(field) for field in (b'FGGS', b'FGGA', b'FGTS'))
        if looks.setdefault(key, head) != head:
            faults.append((key, 'has two faces'))
    missing = sorted(described.keys() - looks.keys())
    print(campaign, people, 'people in', len(clothes), 'kinds of clothes,', len(looks), 'of', len(described), 'described people found')
    print('missing', missing or 'none', 'faults', len(faults), faults[:12] or 'none')
    return not faults and not missing
if __name__=='__main__':raise SystemExit(not main(sys.argv[1] if len(sys.argv)>1 else 'fallout-1'))
