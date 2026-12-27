"""Typed instructions for an unsaved observation. The native side rechecks
every field. No direct access to a console, scripts, or desktop controls.
"""
import math,re,json
def whole(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError(f'Expected an integer from {lo} to {hi}')
    return v
def angle(v,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid view direction')
    return f'{v:.4f}'
def identifier(x):
    if not isinstance(x,str) or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,72}',x):raise ValueError('Use an editor ID')
    return x
def item(q):
    if not isinstance(q,dict):raise ValueError('An action must be an object')
    op=q.get('action')
    fields={'cell':['id'],'world':['id','x','y'],'look':['yaw','pitch'],'watch':['seconds'],'film':['seconds','name'],'status':[],'finish':[]}
    if not isinstance(op,str) or op not in fields or set(q)!={'action',*fields[op]}:raise ValueError('Unknown action or fields')
    if op=='cell':return 'cell '+identifier(q['id'])
    if op=='world':return 'world {} {} {}'.format(identifier(q['id']),whole(q['x'],-999,999),whole(q['y'],-999,999))
    if op=='look':return 'look {} {}'.format(angle(q['yaw'],0,360),angle(q['pitch'],-85,85))
    if op=='watch':return 'watch '+str(whole(q['seconds'],1,180))
    if op=='film':
        if not isinstance(q['name'],str) or not re.fullmatch('[a-z][a-z0-9_-]{0,43}',q['name']):raise ValueError('Use a local clip name')
        return 'film {} {}'.format(whole(q['seconds'],1,45),q['name'])
    return op
def validate(plan):
    if not isinstance(plan,list) or not 1<=len(plan)<=96:raise ValueError('Provide between 1 and 96 actions')
    names=set();seconds=0;capture=0
    for i,q in enumerate(plan):
        item(q);key=q['action']
        if key=='finish' and i!=len(plan)-1:raise ValueError('Unexpected actions after finish')
        if key in ('watch','film'):seconds+=q['seconds']
        if key in ('cell','world'):seconds+=10
        if key=='film':
            if q['name'] in names:raise ValueError('Duplicate clip name')
            names.add(q['name']);capture+=q['seconds']
    if seconds>790 or capture>180:raise ValueError('Split this job to fit a single graphics lease')
    return plan
def load(src):
    def checked(pairs):
        d=dict(pairs)
        if len(d)!=len(pairs):raise ValueError('Duplicate JSON keys')
        return d
    return validate(json.loads(src,object_pairs_hook=checked))
