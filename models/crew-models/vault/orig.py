from PIL import Image,ImageDraw
import sys
film,times=sys.argv[1],[int(t) for t in sys.argv[2:]]
W,H=400,300; s=Image.new('RGB',(W*5,H*((len(times)+4)//5)))
for i,t in enumerate(times):
    p=Image.open(f'local/films/original/1-{film}/{t+1:03d}.jpg').resize((W,H)); ImageDraw.Draw(p).text((6,6),str(t),fill='yellow',font_size=26); s.paste(p,((i%5)*W,i//5*H))
s.save('local/crew-models/vault/orig.jpg')
