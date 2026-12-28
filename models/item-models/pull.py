import struct, numpy as np
from PIL import Image
from dat import *
one, two = One(HOME + 'Fallout/MASTER.DAT'), Two(HOME + 'Fallout 2/master.dat')
want = 'chip geiger elecpic motor bcasefl trophy thand scorptal radslimb suprtool tanks rock'.split()
seen = {}
for game, a in (('fo1', one), ('fo2', two)):
    pal = a.read('color.pal')
    items = [x.split()[0].lower() for x in a.read('proto/items/items.lst').decode('latin1').splitlines() if x.strip()]
    ground = [x.split()[0].lower() if x.strip() else '' for x in a.read('art/items/items.lst').decode('latin1').splitlines()]
    bag = [x.split()[0].lower() if x.strip() else '' for x in a.read('art/inven/inven.lst').decode('latin1').splitlines()]
    key = next(k for k in a.d if k.endswith('english/game/pro_item.msg'))
    import re
    names = dict(re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', a.read(key).decode('latin1')))
    for n, pro in enumerate(items, 1):
        try: b = a.read('proto/items/' + pro)
        except KeyError: continue
        f = struct.unpack_from('>14I', b); g = ground[f[2] & 0xfff] if (f[2] & 0xfff) < len(ground) else ''
        if g.rsplit('.')[0] not in want: continue
        v = bag[f[13] & 0xfff] if f[13] != 0xffffffff else '-'
        print(game, n, g, v, names.get(str(f[1])), 'size', f[10], 'weight', f[11])
        for d, w in (('items', g), ('inven', v)):
            if w == '-' or 'art/%s/%s' % (d, w) not in a.d: continue
            im, i, o = frm(a.read('art/%s/%s' % (d, w)), pal)
            if (d, w) in seen and np.array_equal(seen[d, w], im): continue
            seen[d, w] = im; stem = 'ref/%s_%s_%s' % (d, w.rsplit('.')[0], game)
            Image.fromarray(im).save(stem + '.png'); print('   ', d, w, im.shape[1], im.shape[0], o)
