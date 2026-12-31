"""Fallout 2 adds up what somebody thinks of the player from many small things: a little more for a good name, a lot less
for a slaver. Every one of them is a question of its own, so the same words come up on hundreds of ways that differ in one
number only. Here those numbers become one sum that asks the questions itself."""
from fractions import Fraction
from functools import lru_cache
import numpy as np
from .intcode import holds

SETS=('set_local_var','set_map_var','set_global_var','set_script_var')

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

@lru_cache(maxsize=256)
def partitions(answers, wanted):
    """Exact affine sums, splitting once on a question if a step is conditional.

    A question skipped by the source is unknown on that path. It may only
    contribute within a branch where every selected path knows its answer.
    Return no rewrite unless every row is explained, with integer weights.
    """
    def explain(indices):
        columns = [j for j, column in enumerate(answers)
                   if {column[i] for i in indices} == {True, False}]
        unique = {}
        for i in indices:
            key = tuple(answers[j][i] for j in columns)
            if unique.setdefault(key, wanted[i]) != wanted[i]:
                return None
        if len(unique) == 1:
            return indices, wanted[indices[0]], ()
        by = fit(list(unique), list(unique.values()))
        if by is None:
            return None
        weights = tuple((j, add) for j, add in zip(columns, by[1:]) if add)
        if any(by[0] + sum(answers[j][i] * add for j, add in weights) != wanted[i] for i in indices):
            return None
        return indices, by[0], weights

    whole = explain(tuple(range(len(wanted))))
    if whole is not None:
        return (whole,)
    if len(wanted) < 4:
        return ()
    for column in answers:
        groups = {}
        for i, answer in enumerate(column):
            groups.setdefault(answer, []).append(i)
        results = []
        for group in groups.values():
            result = explain(tuple(group))
            if result is None:
                break
            results.append(result)
        else:
            if len(results) < len(wanted):
                return tuple(results)
    return ()


def even_out(paths, worth, kept=()):
    """Give ways that differ only in the numbers of their sums the same sums, where the questions asked on them explain the
    numbers. ``worth`` tells whether a script can work out a value."""
    # The result script writes its shared script slots after its ordinary
    # assignments. Include those sums in the same proof. Otherwise a copy
    # of the old numeric expression still gives each response its own key.
    suffixes = []
    for path in paths:
        start = len(path.then)
        for slot in kept:
            value = path.globals.get(slot)
            if isinstance(value, tuple) and value[0] in ('+', '-'):
                path.then.append(('set_script_var', slot, value))
        suffixes.append(start)
    try:
        _fold(paths, worth)
        for path, start in zip(paths, suffixes):
            for _, slot, value in path.then[start:]:
                path.globals[slot] = value
    finally:
        for path, start in zip(paths, suffixes):
            del path.then[start:]


def _fold(paths, worth):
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
        known = {}
        for e in asked:
            row = tuple(holds(path, e) for path, _ in family)
            if len(set(row)) > 1 and worth(truth(e)) is not None:
                known[e] = row
        keys = tuple(known)
        for place in range(len(family[0][1])):
            wanted = tuple(numbers[place][1] for _, numbers in family)
            if len(set(wanted))<2:continue
            for group, base, weights in partitions(tuple(known.values()), wanted):
                if not weights:
                    continue
                questions = [(keys[j], add) for j, add in weights]
                for i in group:
                    path, numbers = family[i]
                    n = numbers[place][0]
                    step = path.then[n]
                    if changed_before(path.then[:n], questions):
                        continue
                    parts, _ = split(step[2])
                    total = parts[0]
                    for part in parts[1:]:
                        total = ('+', total, part)
                    for e, add in questions:
                        total = ('+', total, ('*', add, truth(e)))
                    path.then[n] = (step[0], step[1], ('+', total, base), *step[3:])

def truth(e):
    """A question as the number 1 or 0."""
    if e[0]=='not':return ('==',truth(e[1]),0)
    return e if e[0] in ('==','!=','<','>','<=','>=') else ('!=',e,0)

def changed_before(steps,questions):
    """Whether something a question asks about is no longer what it was when it was asked."""
    text=str(questions);return any(step[0] in SETS and str((step[0][4:],step[1])) in text for step in steps)
