"""Original typographic mattes. Leave the composited eye completely intact."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np

FONT=Path('C:/Windows/Fonts')
WHITE='#f4e8ce'
SAFFRON='#efac42'
RED='#be4626'
BLACK='#100f0d'
WIDTH=1080
HEIGHT=1350
SIZE=WIDTH,HEIGHT
BAND=97
def lettering(d,y,s,face='AGENCYB',size=31,color=WHITE,gap=6,x=540):
    font=ImageFont.truetype(str(FONT/(face+'.ttf')),size)
    advances=[font.getlength(k) for k in s]
    pos=x-(sum(advances)+gap*(len(s)-1))/2
    for k,w in zip(s,advances):
        d.text((round(pos),y),k,fill=color,font=font,anchor='lm')
        pos+=w+gap
    return (pos-x)*2-gap

def matte(where,footer,top='FILTHY CASUALS'):
    art=Image.new('RGBA',SIZE,BLACK)
    d=ImageDraw.Draw(art)
    d.rectangle((0,BAND,WIDTH-1,HEIGHT-BAND-1),fill=(0,0,0,0))
    size=lettering(d,47,top,'arialnb',27,WHITE,10)
    lettering(d,HEIGHT-48,footer,'AGENCYB',32,SAFFRON,5)
    for x in [540-size/2-55,540+size/2+55]:
        d.line((x-16,48,x+16,48),SAFFRON,3)
    art.save(where)
def stamp(title='WASTE',subtitle='VEGAS    /    WASHINGTON D.C.'):
    # Original western stencil and fine sand abrasion, without stock footage.
    art=Image.new('RGB',SIZE,BLACK)
    d=ImageDraw.Draw(art)
    lettering(d,266,'A FILTHY CASUALS EXPANSION','arialnb',29,SAFFRON,8)
    lettering(d,467,'THE','impact',104,WHITE,18)
    size=lettering(d,687,title,'impact',354,WHITE,1)
    for flip in [-1,1]:
        x=540+flip*162
        for j in range(3):
            x1=540+flip*size/2
            d.line((x,443+22*j,x1,443+22*j),SAFFRON,8)
    d.line((540-size/2,862,540+size/2,862),SAFFRON,5)
    lettering(d,934,subtitle,'AGENCYB',44,SAFFRON,8)
    lettering(d,1100,'TTWVR','arialnb',30,WHITE,12)
    arr=np.asarray(art).astype('f4')
    rng=np.random.default_rng(991)
    dust=rng.random(arr.shape[:2])
    scuff=rng.random((120,110))
    cut=np.asarray(Image.fromarray((scuff*255).astype('u1')).resize(SIZE,Image.Resampling.BILINEAR))/255
    arr[(dust<.045)*(cut>.6)]=[19,18,16]
    for y in range(367,826):
        if rng.random()<.041:
            x=rng.integers(950)
            arr[y,x:x+rng.integers(34,160)]*=rng.uniform(.1,.72)
    shade=1-.26*((np.arange(1350)[:,None]-675)/675)**2
    arr=arr*shade[:,:,None]+rng.normal(0,4,(*arr.shape[:2],1))
    return Image.fromarray(np.clip(arr,0,255).astype('u1'))
