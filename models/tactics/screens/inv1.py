from inv import *
import inv
P('back/lequip',0,0)
its=[k for k in S if k.startswith('sprites/items')]
def fnd(*w): return [k for k in its if all(x in k for x in w)][0]
L=[fnd('smg') if any('smg' in k for k in its) else its[0]]+its[5:300:40]
sx,sy=27,41
for i,k in enumerate(L):
    x,y=sx+i%2*67,sy+i//2*37
    try: I(k,x,y+36)
    except Exception as e: print(k,e)
    W('x 10',x+41,y+30)
W('Total Wt: 38/225',29,424)
X,Y0=217,34
W('Mick',X,Y0); D.rectangle((X,Y0+13,X+144,Y0+13),fill=GR)
for i,n in enumerate(['ST','PE','EN','CH','IN','AG','LK']): W(n,X+99,Y0+24+i*10); W('5',X+140-width('5','fnt_Monitor'),Y0+24+i*10)
W('Hit Points:',X+4,Y0+106); W('30/30',X+140-width('30/30','fnt_Monitor'),Y0+106)
D.rectangle((X,Y0+119,X+144,Y0+119),fill=GR)
W('Colt',X+2,Y0+124);W('Dmg: 5-12',X+2,Y0+134);W('Rng: 25',X+82,Y0+134);W('Ammo: 12/12',X+2,Y0+144)
D.rectangle((X,Y0+159,X+144,Y0+159),fill=GR)
W('Armor Class: 6',X+20,Y0+163)
for i,n in enumerate(['Normal','Fire','Gas','Explode','Energy','Electric']): W(n,X+30,Y0+173+i*10);W('0/0%',X+80,Y0+173+i*10)
W('ARMOR',226,302,'Large',PL,130)
knob('small',220,432,'DONE')
A=[k for k in S if 'armour' in k or 'armor' in k]; print(A[:5],its[:3])
if A: 
    try: I(A[0],291,367,'guibig',True)
    except Exception as e: print(e)
M=Image.open('man/i11_1.png').convert('RGB')
o=Image.new('RGB',(810,480)); o.paste(SC.convert('RGB').crop((0,0,401,472)),(0,0)); o.paste(M.crop((0,0,401,472)),(405,4)); o.save('o.png')
