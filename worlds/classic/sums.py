"""Fallout 2 adds up what somebody thinks of the player from many small things: a little more for a good name, a lot less
for a slaver. Every one of them is a question of its own, so the same words come up on hundreds of ways that differ in one
number only. Here those numbers become one sum that asks the questions itself."""
from fractions import Fraction
import numpy as np
from .intcode import holds

SETS=('set_local_var','set_map_var','set_global_var')

def split(value):
    """A sum as its parts that are not plain numbers, and the plain numbers added up."""
    if isinstance(value,(int,float)):return (),value
    if value[0]=='+':
        (a,x),(b,y)=split(value[1]),split(value[2]);return a+b,x+y
    if value[0]=='-' and isinstance(value[2],(int,float)):
        a,x=split(value[1]);return a,x-value[2]
    return (value,),0

def fit(rows,wanted):
    """What to add for every yes, and to begin with, so that each row of yes and no comes to its number. Nothing if it cannot be.
    A few rows settle it. Each that they do not explain joins them, until all are explained."""
    told=np.array([(1,*row) for row in rows],'f8');goal=np.array(wanted,'f8');picked=[0]
    while (found:=solve([(1,*rows[n]) for n in picked],[wanted[n] for n in picked])) is not None:
        wrong=np.flatnonzero(abs(told@np.array(found,'f8')-goal)>1e-6)
        if not len(wrong):return [int(x) for x in found] if all(x.denominator==1 for x in found) else None
        picked.append(int(wrong[0]))
    return None

def solve(rows,wanted):
    """The numbers by which every row comes to what is wanted, or nothing. Those that the rows leave open are 0."""
    width=len(rows[0]);table=[[*map(Fraction,row),Fraction(n)] for row,n in zip(rows,wanted)];pivots=[]
    for column in range(width):
        at=next((n for n in range(len(pivots),len(table)) if table[n][column]),None)
        if at is None:continue
        table[len(pivots)],table[at]=table[at],table[len(pivots)];lead=table[len(pivots)];lead[:]=[x/lead[column] for x in lead]
        for n,row in enumerate(table):
            if n!=len(pivots) and row[column]:
                by=row[column];table[n]=[x-by*y for x,y in zip(row,lead)]
        pivots.append(column)
    if any(row[-1] for row in table[len(pivots):]):return None
    out=[Fraction(0)]*width
    for column,row in zip(pivots,table):out[column]=row[-1]
    return out

def even_out(paths,worth):
    """Give ways that differ only in the numbers of their sums the same sums, where the questions asked on them explain the
    numbers. ``worth`` tells whether a script can work out a value."""
    families={}
    for path in paths:
        key,numbers=[],[]
        for n,step in enumerate(path.then):
            if step[0] in SETS:
                parts,number=split(step[2])
                if parts:key.append((step[0],step[1],parts));numbers.append((n,number));continue
            if step[0]!='debug_msg':key.append(step)
        families.setdefault(tuple(key),[]).append((path,numbers))
    for family in families.values():
        if len(family)<2 or len({tuple(number for _,number in numbers) for _,numbers in family})<2:continue
        asked=dict.fromkeys(e for path,_ in family for e,_ in path.when)
        # Only what is known on every one of the ways can explain them all.
        known={e:row for e in asked if None not in (row:=[holds(path,e) for path,_ in family]) and len(set(row))>1 and worth(truth(e)) is not None}
        for place in range(len(family[0][1])):
            wanted=[numbers[place][1] for _,numbers in family]
            if len(set(wanted))<2:continue
            rows=list(dict.fromkeys(zip(zip(*known.values()),wanted))) if known else []
            by=fit(*zip(*rows)) if rows else None
            if by is None:continue
            questions=[(e,add) for e,add in zip(known,by[1:]) if add]
            for path,numbers in family:
                n=numbers[place][0];step=path.then[n]
                if changed_before(path.then[:n],questions):continue
                parts,_=split(step[2]);total=parts[0]
                for part in parts[1:]:total=('+',total,part)
                for e,add in questions:total=('+',total,('*',add,truth(e)))
                path.then[n]=(step[0],step[1],('+',total,by[0]),*step[3:])

def truth(e):
    """A question as the number 1 or 0."""
    if e[0]=='not':return ('==',truth(e[1]),0)
    return e if e[0] in ('==','!=','<','>','<=','>=') else ('!=',e,0)

def changed_before(steps,questions):
    """Whether something a question asks about is no longer what it was when it was asked."""
    text=str(questions);return any(step[0] in SETS and str((step[0][4:],step[1])) in text for step in steps)
