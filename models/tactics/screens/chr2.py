from inv import *
P('back/CharReview',0,0)
def C(s,l,r,y): W(s,l,y,'Large',PL,r-l)
C('MICK',0,134,2);C('AGE 19',134,215,2);C('MALE',215,297,2);C('HUMAN',297,502,2)
sp=art('font/spin_large')
def spin(n,x,y):
    for i,c in enumerate('%02d'%n): SC.alpha_composite(sp.crop((int(c)*13,0,int(c)*13+13,22)),(x+15*i,y))
for i,(n,v,w) in enumerate(zip(['ST','PE','EN','CH','IN','AG','LK'],[8,5,7,4,5,8,5],['Great','Average','V. Good','Fair','Average','Great','Average'])):
    W(n,10,38+32*i,'Large',PL); spin(v,41,40+32*i); W(w,78,47+32*i)
W('Hit Points 37/37',171,47)
for i,(a,b) in enumerate([('Armor Class','23'),('Melee Dmg.','3'),('Bonus Dmg.','0%'),('Damage Res.','25%'),('Poison Res.','35%'),('Rad. Res.','14%'),('Action Pts.','7'),('Carry Wt.','225'),('Heal Rate','2'),('Crit. Chance','5'),('Skill rate','15'),('Perk rate','3')]):
    W(a,170,174+11*i);W(b,257,174+11*i)
for i,a in enumerate(['Level: 1','Experience: 0','Next Level: 1000']): W(a,22,275+11*i)
P('btn/statustab2',5,317)
C('PERKS',8,106,322);C('STATUS',106,195,322);C('KILLS',195,292,322)
W('Rank: Initiate',16,361);W('Reputation: Warrior',16,373)
W('SKILLS',325,38,'Large',PL);W('PTS.',530,38,'Large',PL);spin(0,493,40)
sk='Small Guns,Big Guns,Energy Weapons,Unarmed,Melee Weapons,Throwing,First Aid,Doctor,Sneak,Lockpick,Steal,Traps,Science,Repair,Pilot,Barter,Gambling,Outdoorsman'.split(',')
for i,a in enumerate(sk): W(a,340,68+10*i);W('24%',540,68+10*i)
P('btn/splus_up',578,62);P('btn/sminus_up',578,73)
W('Status',315,270,'tallthin',(0,0,0))
D.rectangle((315,297,590,298),fill=(0,0,0))
for i,a in enumerate(['Outlines the status of','this character within','the Brotherhood and','the wasteland.']): W(a,315,309+11*i,c=(0,0,0))
P('pip/status',496,308)
knob('small',318,441,'DONE');knob('small',450,441,'CANCEL');knob('small',640,441,'OPTIONS')
from glob import glob
for i,k in enumerate(['core_prefab1','core_prefab2','core_prefab3']):
    q=[n for n in N if n.startswith('gui/char/') and n.count('/')==2 and n.endswith('.zar')][i][4:-4]; P(q,626+(i%2)*80,35+(i//2)*131)
F=Image.open('man/i12_0.png').convert('RGB')
o=Image.new('RGB',(1610,480)); o.paste(SC.convert('RGB').crop((0,0,800,472)),(0,0)); o.paste(F.crop((0,0,790,468)),(810,4)); o.save('o.png')
o.crop((0,0,300,480)).resize((900,1440)); 
import numpy as np
g=np.asarray(F.convert('L'))
for n,b in dict(tag=(335,64,400,72),big=(335,74,400,82),ac=(252,170,264,178),dr=(252,203,275,211),pr=(252,214,275,222),plus=(320,38,375,52)).items(): c=g[b[1]:b[3],b[0]:b[2]]; print(n,np.percentile(c,[90,97,99]))
P('btn/sk_slider',551,57); P('btn/splus_up',578,62);P('btn/sminus_up',578,73)
a=SC.convert('RGB').crop((520,40,600,100)).resize((640,480),0); b=F.crop((515,36,595,96)).resize((640,480),0)
o=Image.new('RGB',(1290,480)); o.paste(a,(0,0)); o.paste(b,(650,0)); o.save('o.png')
