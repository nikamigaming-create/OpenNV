"""Every weapon of Fallout and Fallout 2 from the owned installs, with its own pictures and the model that stands in for it in OpenNV."""
import json, os, struct, zlib
STEAM = r'D:\SteamLibrary\steamapps\common'
class Dat:
    def __init__(self, folder, two):
        self.files = {}; self.two = two; self.folder = folder
        for n in (['master.dat', 'patch000.dat'] if two else ['MASTER.DAT']):
            p = os.path.join(folder, n)
            if not os.path.isfile(p): continue
            with open(p, 'rb') as d:
                if two:
                    d.seek(-8, 2); end = d.tell() + 8; tree, _ = struct.unpack('<II', d.read(8)); d.seek(end - tree - 8); b = d.read(tree); q = 4
                    for _ in range(struct.unpack_from('<I', b)[0]): m = struct.unpack_from('<I', b, q)[0]; name = b[q + 4:q + 4 + m].decode('latin1'); q += 4 + m; packed, real, size, at = struct.unpack_from('<BIII', b, q); q += 13; self.files[name.replace('\\', '/').lower()] = (p, packed, real, size, at)
                else:
                    u = lambda: struct.unpack('>I', d.read(4))[0]; s = lambda: d.read(d.read(1)[0]).decode('latin1'); n = u(); d.read(12); dirs = [s() for _ in range(n)]
                    for folder_ in dirs:
                        k = u(); d.read(12)
                        for _ in range(k): name = s(); fl, at, real, size = u(), u(), u(), u(); self.files[(('' if folder_ == '.' else folder_ + '/') + name).replace('\\', '/').lower()] = (p, fl == 0x40, real, size or real, at)
    def read(self, name):
        loose = os.path.join(self.folder, 'data', name)
        if os.path.isfile(loose): return open(loose, 'rb').read()
        p, packed, real, size, at = self.files[name.lower()]
        with open(p, 'rb') as d: d.seek(at); b = d.read(size)
        return b if not packed else zlib.decompress(b) if self.two else lzss(b)
def lzss(b):
    out, p = bytearray(), 0
    while p + 2 <= len(b):
        n = struct.unpack_from('>h', b, p)[0]; p += 2
        if n == 0: break
        if n < 0: out += b[p:p - n]; p -= n; continue
        end = p + n; ring = bytearray(b' ' * 4096); r = 4078
        while p < end:
            f = b[p]; p += 1
            for i in range(8):
                if p >= end: break
                if f >> i & 1: c = [b[p]]; p += 1
                else:
                    lo, hi = b[p], b[p + 1]; p += 2; at = lo | (hi & 0xf0) << 4; c = []
                    for k in range((hi & 15) + 3): x = ring[(at + k) & 4095]; c.append(x); ring[r] = x; r = (r + 1) & 4095
                    out += bytes(c); continue
                out += bytes(c); ring[r] = c[0]; r = (r + 1) & 4095
    return bytes(out)
def png(w, h, rgba):
    raw = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h)); c = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + c(b'IDAT', zlib.compress(raw)) + c(b'IEND', b'')
def picture(dat, name):
    b = dat.read(name); pal = dat.read('color.pal'); at = 62 + struct.unpack_from('>I', b, 34)[0]; w, h = struct.unpack_from('>HH', b, at); px = b[at + 12:at + 12 + w * h]
    return png(w, h, b''.join(b'\0\0\0\0' if i == 0 else bytes((min(255, pal[3 * i] * 4), min(255, pal[3 * i + 1] * 4), min(255, pal[3 * i + 2] * 4), 255)) for i in px))
HOLD = ['Nothing', 'Knife', 'Club', 'Hammer', 'Spear', 'Pistol', 'SMG', 'Rifle', 'Big gun', 'Minigun', 'Launcher']
def weapons(root):
    held = json.load(open(root + '/config/classic-humanoids-v1.json', encoding='utf-8'))['HeldItems']; props = {}
    world = json.load(open(root + '/config/classic-world-assets-v1.json', encoding='utf-8')); lying = world['Props']
    for r in json.load(open(root + '/config/classic-prop-models-v1.json', encoding='utf-8'))['Props']: props.setdefault(r['Art'].lower(), r)
    dats, rows = {}, []
    for game, folder, two in (('Fallout', STEAM + r'\Fallout', False), ('Fallout 2', STEAM + r'\Fallout 2', True)):
        d = dats[game] = Dat(folder, two); lines = lambda n: [x.split()[0].lower() if x.split() else '' for x in d.read(n).decode('latin1').splitlines()]
        protos, arts, inven = lines('proto/items/items.lst'), lines('art/items/items.lst'), lines('art/inven/inven.lst')
        import re; words = {int(a): t for a, t in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', d.read('text/english/game/pro_item.msg').decode('cp1252', 'replace'))}
        for name in protos:
            try: b = d.read('proto/items/' + name)
            except KeyError: continue
            pid, msg, fid = struct.unpack_from('>III', b); kind = struct.unpack_from('>I', b, 0x20)[0]
            if kind != 3: continue
            pid &= 0xffffff; look = struct.unpack_from('>I', b, 0x34)[0]; hold, low, high = struct.unpack_from('>III', b, 0x39); ground = arts[fid & 0xffffff] if fid & 0xffffff < len(arts) else ''; bag = inven[look & 0xffffff] if look != 0xffffffff and look & 0xffffff < len(inven) else ''
            exact = next((r for r in held if r['Pid'] == pid and r['WeaponAnimation'] == hold), None); same = next((r for r in held if r['WeaponAnimation'] == hold), None); art = ground.split(',')[0]; camp = 'fallout-2' if two else 'fallout-1'
            prop = next((r for r in lying if r.get('ArtPattern') and camp in (r.get('Campaigns') or [camp]) and (not r.get('Pids') or pid in r['Pids']) and re.search(r['ArtPattern'], art, re.I)), None) or props.get(art.replace('.frm', '')) or (dict(Model=world['RockModel']) if re.search(world['RockPattern'], art, re.I) else None)
            rows.append(dict(game=game, pid=pid, name=words.get(msg, name), about=words.get(msg + 1, ''), hold=HOLD[hold] if hold < 11 else str(hold), damage=[low, high], ground=ground.split(',')[0], bag=bag.split(',')[0], held=(exact or {}).get('Model'), fallback=None if exact else (same or {}).get('Model'), prop=prop))
    return dats, rows
