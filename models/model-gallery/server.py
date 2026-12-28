"""Local gallery of the models made for OpenNV. Reads models from the checkout and surfaces from the owned install; stores neither."""
import collections, glob, http.server, json, os, re, struct, subprocess, sys, threading, urllib.parse, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', 'runtime')); ASSETS = os.path.join(ROOT, 'assets')
GAMES = [r'D:\SteamLibrary\steamapps\common\Fallout New Vegas\Data', r'D:\SteamLibrary\steamapps\common\Fallout 3 goty\Data']
PORT = 8777
load = lambda n: json.load(open(os.path.join(ROOT, 'config', n + '.json'), encoding='utf-8'))
props, world, kit = load('classic-prop-models-v1'), load('classic-world-assets-v1'), load('classic-interior-kit-v1')

wanted = set()
for f in props['Finishes'].values(): wanted |= {f['Texture'], f.get('Normal')}
KITS = {k: world[k] for k in ('IndustrialFinish', 'OutdoorStone', 'RoofLining', 'Joinery')}
for f in KITS.values(): wanted |= {f['Albedo'], f['Normal']}
wanted = {w.lower() for w in wanted if w}
where = {}
for data in GAMES:
    for path in glob.glob(data + r'\*.bsa'):
        if len(where) == len(wanted): break
        with open(path, 'rb') as d:
            m, v, off, fl, nf, nfi, lf, ln, ff = struct.unpack('<4s8I', d.read(36)); recs = [struct.unpack('<QII', d.read(16)) for _ in range(nf)]; fs = []
            for _, c, o in recs:
                n = d.read(1)[0]; name = d.read(n)[:-1].decode('latin1'); block = d.read(16 * c)
                fs += [(name, *struct.unpack_from('<II', block, 16 * i + 8)) for i in range(c)]
            for (folder, size, at), name in zip(fs, d.read(ln).split(b'\0')):
                full = (folder + '/' + name.decode('latin1')).replace('\\', '/').lower()
                if full in wanted and full not in where: where[full] = (path, fl, size, at)
def texture(name):
    path, fl, size, at = where[name]
    with open(path, 'rb') as d: d.seek(at); b = d.read(size & 0x3fffffff)
    if fl & 0x100: b = b[1 + b[0]:]
    if bool(fl & 4) ^ bool(size & 0x40000000): b = zlib.decompress(b[4:])
    return b
def mean(name, part):
    """The average colour, from a small copy of the picture inside the file."""
    b = texture(name); h, w = struct.unpack_from('<II', b, 12); kind = b[84:88]; unit = 8 if kind == b'DXT1' else 16; at = 128
    if not kind.startswith(b'DXT'): return [.2, .2, .2]
    while max(w, h) > 64: at += max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * unit; w = max(1, w // 2); h = max(1, h // 2)
    lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    total, count, across = [0, 0, 0], 0, max(1, (w + 3) // 4)
    for y in range(max(1, (h + 3) // 4)):
        for x in range(across):
            if not (part[0] <= (x * 4 + 2) / w <= part[2] and part[1] <= (y * 4 + 2) / h <= part[3]): continue
            o = at + (y * across + x) * unit + unit - 8
            if o + 8 > len(b): continue
            c0, c1, bits = struct.unpack_from('<HHI', b, o); rgb = lambda c: [(c >> 11) / 31, (c >> 5 & 63) / 63, (c & 31) / 31]; a, z = rgb(c0), rgb(c1)
            mix = [0, 1, 1 / 3, 2 / 3] if c0 > c1 or unit == 16 else [0, 1, .5, .5]
            for i in range(16):
                t = mix[bits >> 2 * i & 3]; count += 1
                for k in range(3): total[k] += lin(a[k] * (1 - t) + z[k] * t)
    return [t / max(1, count) for t in total]
finishes = {}
for name, f in props['Finishes'].items():
    f = {k[0].lower() + k[1:]: v for k, v in f.items()}; f['texture'] = f['texture'].lower(); f['normal'] = f.get('normal') and f['normal'].lower()
    if f['texture'] not in where: continue
    f['mean'] = mean(f['texture'], f.get('part') or [0, 0, 1, 1]); finishes[name] = f

used, dyes = collections.defaultdict(list), {}
for row in props['Props']:
    for part in (row.get('Model') or '').split('+'):
        if part.strip().startswith('own:'):
            n = part.strip()[4:].split('@')[0]; used[n].append(row['Art'].split('#')[0])
            if row.get('Dye') and n not in dyes: dyes[n] = row['Dye']
for row in kit['Bindings']:
    for n in {row.get('Model'), row.get('Joint')} - {None}: used[n] += row['Art'].replace('(', '').replace(')', '').split('|')
KINDS = {'architecture': 'Buildings', 'props': 'Props and signs', 'arroyo': 'Arroyo', 'vehicles': 'Vehicles', 'creatures': 'Creatures', 'fauna': 'Creatures', 'furniture': 'Furniture', 'geology': 'Rocks', 'interface': 'Launcher and gear', 'device': 'Launcher and gear', 'player': 'Launcher and gear'}
models = []
for p in sorted(glob.glob(ASSETS + '/**/*.glb', recursive=True)):
    b = open(p, 'rb').read(); n = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + n]); name = os.path.basename(p)[:-4]; folder = os.path.basename(os.path.dirname(p))
    count = sum(j['accessors'][q.get('indices', q['attributes']['POSITION'])]['count'] // 3 for m in j['meshes'] for q in m['primitives'])
    low, high = [1e9] * 3, [-1e9] * 3
    for m in j['meshes']:
        for q in m['primitives']:
            a = j['accessors'][q['attributes']['POSITION']]
            for k in range(3): low[k] = min(low[k], a['min'][k]); high[k] = max(high[k], a['max'][k])
    label = re.sub(r'_lod1$', ' (distant version)', name); label = re.sub(r'^(ad|cell|town)_', lambda m: {'ad': 'billboard ', 'cell': 'vault ', 'town': 'town '}[m[1]], label).replace('_', ' ')
    models.append(dict(id=folder + '/' + name, name=label[0].upper() + label[1:], folder=folder, kind=KINDS[folder], path=os.path.relpath(p, ASSETS).replace('\\', '/'), tris=count, parts=[m.get('name', '') for m in j.get('materials', [])],
        bytes=len(b), size=[high[k] - low[k] for k in range(3)], art=sorted(set(used.get(name, []))), dye=dyes.get(name) if folder == 'props' else None, moves=bool(j.get('animations')), far=name.endswith('_lod1')))
INDEX = json.dumps(dict(models=models, finishes=finishes, kits={k: dict(v, Albedo=v['Albedo'].lower(), Normal=v['Normal'].lower()) for k, v in KITS.items()})).encode()
print(f'{len(models)} models, {sum(m["tris"] for m in models):,} triangles, {len(where)}/{len(wanted)} surfaces found', flush=True)

# The weapons of all four games: read from the installs when the gallery starts, kept in memory only.
import weapons as W, standins as S
archives, arms, faults = W.everything(); glbs, pics = {}, {}; SHORT = {'New Vegas': 'nv', 'Fallout 3': 'f3'}; GAME = {v: k for k, v in SHORT.items()}
def entry(key, w, glb, tris, size, **more):
    glbs[f'weapon/{key}.glb'] = glb; g = SHORT[w['game']]
    return dict(dict(id='weapon/' + key, name=w['name'], folder='weapon', path=f'weapon/{key}.glb', game=g, tris=tris, size=size, art=[], dye=None, moves=False, far=False, parts=[], bytes=len(glb)), **more)
def facts(w): return ' '.join(x for x in [f"Damage {w['damage']}." if w['damage'] else '', f"Holds {w['clip']}." if w['clip'] else '', f"Weighs {w['weight']}." if w['weight'] else ''] if x)
rows = [entry(f'{i}', w, glb, tris, size, kind=w['kind'], note=(' and '.join(sorted(w['games'])) + (', ' + W.DLC[w['plugin'][:-4]] if w['plugin'][:-4] in W.DLC else '')) + '. ' + facts(w)) for i, (w, glb, tris, size, _) in enumerate(arms)]
ARMS = json.dumps(dict(models=rows, finishes={}, kits={}, title='weapons in Fallout 3 and New Vegas', about='Every named weapon, once per look, with the fully modded New Vegas ones as well.')).encode()
dats, olds = S.weapons(ROOT); merged = {}
for r in olds:
    k = (r['pid'], r['name']); merged.setdefault(k, dict(r, games=[]))['games'].append(r['game'])
pairs = []
for (pid, name), r in merged.items():
    lying = (r['prop'] or {}).get('Model'); use = r['held'] or lying or r['fallback']; key = f'old{pid}-{len(pairs)}'; m = None
    pic = f'{key}.png'
    try: pics[pic] = S.picture(dats[r['game']], 'art/inven/' + r['bag'])
    except Exception: pics[pic] = None
    if use and use.startswith('meshes/'):
        for g in GAME:
            try: glb, tris, size, _ = W.build(archives[GAME[g]], dict(path=use)); m = entry(key, dict(name=name, game=GAME[g]), glb, tris, size); break
            except Exception as e: fault = e
    elif use and use.startswith('own:'):
        own = next((x for x in models if x['id'] == 'props/' + use[4:].split('@')[0]), None); m = own and dict(own, id='weapon/' + key, name=name)
    pairs.append(dict(m or dict(id='weapon/' + key, name=name, folder='none', path='', tris=0, size=[1, 1, 1], art=[], far=False, bytes=0), kind=r['hold'] if r['hold'] != 'Nothing' else 'Fists and thrown', pic=pic if pics[pic] else None, held=r['held'], lying=lying, uses=use, bare=not m, pid=pid, note=' and '.join(r['games']) + '. ' + f"Damage {r['damage'][0]} to {r['damage'][1]}."))
BETTER = {384: ('Fallout 3', 'meshes/clutter/junk/wrench01.nif'), 522: ('New Vegas', 'meshes/nvdlc05/weapons/1handmelee/nvdlc05katana.nif'), 421: ('New Vegas', 'meshes/weapons/1handgrenadethrow/grenade_holy.nif'), 350: ('New Vegas', 'meshes/nvdlc05/weapons/2handautomatic/nvdlc05bozarmachinegun.nif')}
for p in pairs:
    if p['pid'] in BETTER: g, path = BETTER[p['pid']]; glb, tris, size, _ = W.build(archives[g], dict(path=path)); p['better'] = entry(f"better{p['pid']}", dict(name=p['name'], game=g), glb, tris, size)
OLD = json.dumps(dict(models=pairs, finishes=finishes, kits=json.loads(INDEX)['kits'], title='weapons in Fallout and Fallout 2, and what stands in for them', about='The original picture is on the left, the model OpenNV shows is on the right.')).encode()
print(f'{len(rows)} weapons, {len(faults)} not readable; {len(pairs)} old weapons, {sum(p["bare"] for p in pairs)} with nothing standing in', flush=True)

film = {}; lock = threading.Lock()
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, body, kind='application/octet-stream', code=200):
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-cache'); self.end_headers()
        try: self.wfile.write(body)
        except OSError: pass
    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if path in ('/', '/index.html'): return self.send(open(os.path.join(HERE, 'index.html'), 'rb').read(), 'text/html; charset=utf-8')
        if path in ('/look.js', '/film.js', '/platter.js', '/pile.js', '/armsfilm.js', '/best.js'): return self.send(open(os.path.join(HERE, path[1:]), 'rb').read(), 'text/javascript; charset=utf-8')
        if path == '/models.json': return self.send(INDEX, 'application/json')
        if path == '/weapons.json': return self.send(ARMS, 'application/json')
        if path == '/standins.json': return self.send(OLD, 'application/json')
        if path.startswith('/model/') and path[7:] in glbs: return self.send(glbs[path[7:]], 'model/gltf-binary')
        if path.startswith('/old/') and pics.get(path[5:]): return self.send(pics[path[5:]], 'image/png')
        if path[:9] in ('/skin/nv/', '/skin/f3/'):
            for g in (path[6:8], 'nv', 'f3'):
                try: return self.send(archives[GAME[g]].read(path[9:]))
                except KeyError: pass
            return self.send(b'not here', 'text/plain', 404)
        if path.startswith('/surface/') and path[9:] in where: return self.send(texture(path[9:]))
        if path.startswith('/model/') and any(m['path'] == path[7:] for m in models): return self.send(open(os.path.join(ASSETS, path[7:]), 'rb').read(), 'model/gltf-binary')
        self.send(b'not here', 'text/plain', 404)
    def do_POST(self):
        # Only the gallery's own page may write, and only the film.
        if self.headers.get('Origin') not in (f'http://localhost:{PORT}', f'http://127.0.0.1:{PORT}'): return self.send(b'no', 'text/plain', 403)
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        with lock:
            if self.path.startswith('/film/start'):
                film['name'] = 'weapons-raw.mp4' if self.path.endswith('weapons') else 'montage.mp4'
                if film.get('run'): film['run'].kill()
                film['run'] = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', '30', '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(HERE, film.get('name', 'montage.mp4'))], stdin=subprocess.PIPE)
            elif self.path == '/film/frame': film['run'].stdin.write(body)
            elif self.path == '/film/end': film['run'].stdin.close(); film['run'].wait(); film['run'] = None
        self.send(b'ok', 'text/plain')
print(f'Gallery: http://localhost:{PORT}', flush=True)
http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
