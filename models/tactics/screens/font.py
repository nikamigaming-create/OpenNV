from art import *
def font(n):
    i=art('font/'+n); row=[i.getpixel((x,0)) for x in range(i.width)]
    m=[x for x,p in enumerate(row) if p[:3]==(255,0,255)]
    return i,m
def glyphs(n):
    i,m=font(n); g=[]
    for a,b in zip(m,m[1:]): g.append((a+1,b-a-1))
    return i,g
if __name__=='__main__':
    for n in ['fnt_Large','fnt_Lite','fnt_Medium','fnt_Monitor','fnt_Monitor_outline','fnt_tallthin']:
        i,m=font(n); _,g=glyphs(n); print(n,i.size,len(m),m[:4],m[-3:], 'zero-width',sum(1 for _,w in g if w==0),'rows w/ magenta',{y for y in range(i.height) if i.getpixel((0,y))[:3]==(255,0,255)})
        print([w for _,w in g][:20], [w for _,w in g][95:140])
        # draw the end of glyph list to see which code each is
        o=Image.new('RGB',(1600,110),(60,0,60)); d=ImageDraw.Draw(o); x=0;y=0
        for k,(a,w) in enumerate(g[90:],90):
            if x>1560: x=0;y+=55
            d.text((x,y),str(k+32),fill=(255,255,0)); s=i.crop((a,0,a+w,i.height)); o.paste(s,(x,y+16),s); x+=max(w,20)+4
        o.save(n+'.png')
