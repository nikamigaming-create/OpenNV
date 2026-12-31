"""One sheet: each item beside the ground picture and the inventory picture it stands for."""
from PIL import Image, ImageDraw, ImageFont
R=[('water_chip','chip_fo1','water_fo1','Water Chip'),('excavator_chip',None,'exchip_fo2','Excavator Chip'),('geiger_counter','geiger_fo1','geiger4_fo1','Geiger Counter'),('electronic_lockpick','elecpic_fo1','elecpic_fo1','Electronic Lock Pick'),('electric_motor','motor_fo1','motor_fo1','Motor'),('leather_briefcase','bcasefl_fo1','bcase2a_fo1','Briefcase'),('trophy_cup','trophy_fo1','trophy_fo1','Urn / Trophy'),('cyber_hand','thand_fo1','thand_fo1',"Tangler's Hand"),('scorpion_tail','scorptal_fo1','scorp_fo1','Radscorpion Tail'),('scorpion_pincers','radslimb_fo2','radslimb_fo2','Radscorpion Limbs'),('tool_kit','suprtool_fo2','suprtool_fo2','Super Tool Kit'),('fuel_tank','tanks_fo1','flmfuel2_fo2','Flamethrower Fuel'),('monument_chunk','rock_fo1','rock3_fo2','Monument Chunk')]
W,H=600,480; P=230; c=3; n=-(-len(R)//c); S=Image.new('RGB',(c*(W+P),n*H),(96,96,96)); d=ImageDraw.Draw(S); f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24)
def lay(path,x,y,w,h):
    i=Image.open(path).convert('RGBA'); b=i.getbbox() if i.mode!='RGBA' else i.getchannel('A').getbbox(); i=i.crop(b); z=max(1,min(w//i.width,h//i.height)) if i.width<=w and i.height<=h else min(w/i.width,h/i.height)
    i=i.resize((max(1,int(i.width*z)),max(1,int(i.height*z))),0 if z>=1 else 1); S.paste(i,(x+(w-i.width)//2,y+(h-i.height)//2),i)
for k,(m,g,v,t) in enumerate(R):
    x,y=k%c*(W+P),k//c*H; q=Image.open(f'renders/{m}.jpg'); q=q if q.width<=900 else q.crop((0,0,900,720)); S.paste(q.resize((W,H),1),(x+P,y))
    if g: lay(f'ref/items_{g}.png',x+8,y+36,P-16,150)
    lay(f'ref/inven_{v}.png',x+8,y+210,P-16,H-220); d.text((x+8,y+4),t,(240,235,220),f)
S.save('renders/contact.jpg',quality=88); print(S.size)
