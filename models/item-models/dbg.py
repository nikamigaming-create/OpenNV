from radio_parts import *
import item_kit
valve(2.3, 11.4, cap=True, getter=.42, sides=24)
q=[p for p in PARTS if p['m']=='anode']
for p in q: print('A', len(p['f']), p['v'].min(0).round(2), p['v'].max(0).round(2))
p=q[0]; f=p['f'][0]; c=p['v'][list(f)]; n=np.cross(c[1]-c[0],c[2]-c[0]); print('N',c.mean(0),n)
item_kit.bury()
for p in q: print('B', len(p['f']))
