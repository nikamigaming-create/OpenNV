from PIL import Image, ImageDraw
import glob, os, sys
def sheet(files, out, cell=(560, 420), across=3, back=(120,125,130)):
    rows = -(-len(files)//across); s = Image.new('RGB', (cell[0]*across, cell[1]*rows), back); d = ImageDraw.Draw(s)
    for n, f in enumerate(files):
        im = Image.open(f); k = min((cell[0]-10)//im.width, (cell[1]-30)//im.height, 14); im = im.resize((im.width*k, im.height*k), 0)
        x, y = n%across*cell[0], n//across*cell[1]; s.paste(im, (x+5, y+22), im); d.text((x+5, y+5), os.path.basename(f)+' x%d'%k, fill=(255,255,0))
    s.save(out, quality=92)
f = lambda *n: [g for x in n for g in sorted(glob.glob('ref/'+x+'_*.png'))]
sheet(f('items_chip','inven_water','inven_exchip','items_geiger','inven_geiger4','inven_geigon','items_elecpic','inven_elecpic','inven_elockpk2'), 'ref/s1.jpg')
sheet(f('items_motor','inven_motor','items_bcasefl','inven_bcase2a','items_trophy','inven_trophy','items_thand','inven_thand','items_scorptal','inven_scorp','items_radslimb','inven_radslimb'), 'ref/s2.jpg')
sheet(f('items_suprtool','inven_suprtool','items_tanks','inven_tank','inven_flmfuel2','items_rock','inven_rock','inven_rock3','inven_gaunt'), 'ref/s3.jpg')
