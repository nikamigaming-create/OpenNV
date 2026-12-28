"""refs.py out.png name[#seq] ...: sprites of the owned game, enlarged, for my eyes only."""
import sys
sys.dont_write_bytecode = True
from sheet import pic, read
from PIL import Image, ImageDraw
def show(names, out, cell=440, cols=4):
    rows = -(-len(names) // cols); S = Image.new('RGB', (cols * cell, rows * (cell + 16)), (120, 120, 130)); D = ImageDraw.Draw(S)
    for j, n in enumerate(names):
        k = {}; s = n
        if '#' in n: s, q = n.split('#'); k = dict(step=int(q.split(':')[1]) if ':' in q else 0); q = q.split(':')[0]; k.update(dict(index=int(q)) if q.isdigit() else dict(seqname=q))
        x, y = j % cols * cell, j // cols * (cell + 16)
        im, z, c, d = pic('sprites/' + s + '.spr', **k); im = im.crop(im.getbbox()); f = min(6, (cell - 8) / im.width, (cell - 8) / im.height); im = im.resize((int(im.width * f), int(im.height * f)), 3 if f < 1 else 0)
        S.paste(im, (x + 4, y + cell - im.height), im); D.text((x + 4, y + cell + 1), n.split('/')[-1] + str([a * .25 for a in z]) + ' x%.1f' % f, fill='white')
        if not k: print(s, z, 'dirs', d, [(q[0], len(q[1])) for q in read('sprites/' + s + '.spr')[3]])
    S.save(out)
if __name__ == '__main__': show(sys.argv[2:], sys.argv[1])
