from inv import *
P('back/lequip',0,0);P('back/rloot',399,0)
for i in range(8): 
    x,y=27+399+200+i%2*67,41+i//2*37; W('x 10',x+41,y+30); D.rectangle((x,y,x+66,y+36),outline=(255,0,0))
W('Total Wt: 38/225',29+599,424)
P('btn/med/3',399+28,190);P('btn/med/up',399+28,190);W('TAKE ALL',399+60,192,'Medium',PL)
A=SC.copy()
P('back/Barter',189,180)
ox,oy=189,180
for bx in (18,305):
    for i in range(4): x,y=ox+bx,oy+26+i*37; W('x 5',x+41,y+30); D.rectangle((x,y,x+66,y+36),outline=(255,0,0))
W('2800rp',ox+21,oy+200);W('1250rp',ox+301,oy+200)
knob('med',ox+12,oy+256,'OFFER');knob('med',ox+252,oy+256,'CANCEL')
o=Image.new('RGB',(1600,1200)); o.paste(A.convert('RGB'),(0,0)); o.paste(SC.convert('RGB'),(800,0))
import glob
m=[Image.open(f).convert('RGB') for f in ('man/i12_1.png','man/i12_2.png') if os.path.exists(f)]
for i,q in enumerate(m): o.paste(q,(i*800+3,604))
o.save('o.png')
