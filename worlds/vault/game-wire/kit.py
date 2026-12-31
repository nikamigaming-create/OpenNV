"""Our vault in the VR test kit of Filthy Casuals, as one more add-on. The kit puts everything back at the end.

  python -B kit.py open [mod folder ...] holds the game open, ray traced; run it through kit.sh. The vault first, then the lands it drives to
  python -B kit.py look [view ...]       the vault from each place, as shots/vr-<view>.png and vr-sheet.jpg
  python -B kit.py pick                  the right hand points at each name on the map, then A opens and shuts the box of a closed road and begins in the Mojave
None of the kit's own files is changed.
"""
import json, os, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; KIT = Path('D:/code/ttwvr-seated-controls'); SESSION = KIT / 'work/private-playtest'; SHOTS = HERE / 'shots'
DOCUMENTS = (Path.home() / 'OneDrive/Documents/My Games/FalloutNV').as_posix(); LOG = Path(DOCUMENTS) / 'TTWVR.log'
sys.path[:0] = [str(KIT / 'tests'), str(KIT / 'tools'), str(KIT)]
import picture_director as director

def hold(*folders):
    """The kit itself, with the vault among what it stages and with its rays on."""
    plugins = [file.name for folder in folders for kind in ('*.esm', '*.esp') for file in sorted(folder.glob(kind))]
    import races_qa
    own = races_qa.combined
    def combined(root, profile, mod, files, road):
        own(root, profile, mod, files, road)
        for folder in folders:
            for file in (f for f in folder.rglob('*') if f.is_file()):
                place = mod / file.relative_to(folder)
                if place.exists() or place in files: raise RuntimeError(f'{place} is taken')
                files[place] = file.read_bytes()
        for name in ('plugins.txt', 'loadorder.txt'): files[profile / name] = files[profile / name].rstrip() + b'\r\n' + '\r\n'.join(plugins).encode() + b'\r\n'
        print('Staging the vault', flush=True)
    races_qa.combined = combined
    script = KIT / 'tests/private-playtest.py'; said = script.read_text(encoding='utf-8'); was = "with render.open('xb') as f:f.write(config."
    if said.count(was) != 1: raise SystemExit('The kit writes its settings another way now')
    director.CLOSING.unlink(missing_ok=True); os.chdir(KIT)
    os.environ.update(FC_TTR_VERSION='1.3', FC_TTR_REVISION='1.3.1', FC_QA_PRIVATE_VFS='1', FC_ARCHERY_KIT='0', FC_WASTE_CASE='smoke')
    sys.argv = [str(script), DOCUMENTS, *(f for f in director.FLAGS.split() if f != '--raster' or os.getenv('NO_RAYS'))]
    exec(compile(said.replace(was, was + "replace(b'Ray Tracing=Off',b'Ray Tracing=On')." if not os.getenv('NO_RAYS') else was), str(script), 'exec'), {'__name__': '__main__', '__file__': str(script)})

def do(*lines): return director.send(['console', *lines])
def xr(*lines): return director.send(['xr', *lines])
def ask(*what): return director.send(['expr', *what])
def picture(name):
    """What the headset shows at this moment, both eyes."""
    said = SESSION / f'capture/{name}.json'; said.unlink(missing_ok=True); print(xr(f'shot {name}') or '', end='')
    for _ in range(150):
        time.sleep(.1)
        if said.exists():
            try: stats = json.loads(said.read_text())['stats']; break
            except ValueError: pass
    else: return 'no picture'
    time.sleep(.3)
    for eye in ('left', 'right', 'sbs'): (SHOTS / f'{name}-{eye}.png').write_bytes((SESSION / f'capture/{name}_{eye}.png').read_bytes())
    return round(stats['meanLumaL'], 1), round(stats['nonBlackPctL'])

VIEWS = {   'sign': ((-60, -1130, 2), 40, -2),   # place, then where the head looks: to the side and down. North is the great door.
    'enter': ((0, -1840, 2), 0, 12), 'high': ((-420, -1700, 60), -35, 16), 'map': ((0, -1720, 40), 0, 28), 'east': ((-420, -1408, 2), -90, 8), 'stairs': ((60, -900, 2), 0, 2), 'gear': ((0, -430, -90), 0, -4)}
def look(names):
    from PIL import Image
    do('coc FCVault'); time.sleep(8); do('tm', 'player.SetAngle Z 0'); print('cell', ask('player.GetInCell FCVault', 'GetActiveMenuMode'), flush=True)
    xr('spectator off', 'capture layers off', 'capture size 1920 1440', 'capture lens 40 32.18', 'fov eye l -51 51 40 -40', 'fov eye r -51 51 40 -40', 'hand l grip pose -.30 .60 .10 0 12 0', 'hand r grip pose .30 .60 .10 0 -12 0')
    taken = []
    for name in names or VIEWS:
        (x, y, z), side, down = VIEWS[name]
        do(f'player.SetPos X {x}', f'player.SetPos Y {y}', f'player.SetPos Z {z}', 'player.SetAngle Z 0'); xr(f'head pose 0 1.65 0 {side} {-down} 0'); time.sleep(3)
        print(name, picture(f'vr-{name}'), ask('player.GetPos X', 'player.GetPos Y', 'player.GetPos Z', 'player.GetAngle Z'), flush=True); taken.append(SHOTS / f'vr-{name}-left.png')
    pictures = [Image.open(p).convert('RGB').resize((960, 720)) for p in taken]; sheet = Image.new('RGB', (1920, 720 * ((len(pictures) + 1) // 2)))
    for k, p in enumerate(pictures): sheet.paste(p, (k % 2 * 960, k // 2 * 720))
    sheet.save(SHOTS / 'vr-sheet.jpg', quality=88)
    print(*[l[:300] for l in LOG.read_text(errors='replace').splitlines() if any(k in l for k in ('Ray Tracing', 'ray tracing', 'eyes lit', 'eyeres', 'upscaler:'))][-8:], sep='\n')

PLACES = {'Mojave': (-2.2, .16, .82), 'Capital': (2.4, .42, .76), 'Vault 13': (-2.7, -.48, .62), 'Arroyo': (-2.42, 1.22, .93), 'Brotherhood': (-.3, .55, .65), 'Long Haul': (-.52, -.8, .63)}      # the middles of the framed names, metres; the player stands 4.91 before the middle of the table
HAND = (.2, 1.35, -.35); STEP = .23       # the hand in the play space, and how far the play space stands above the floor of the hall
def point(name, side=0, up=0):
    """The right hand towards a name, as a person would hold it out."""
    import math
    x, y, z = PLACES[name]; ahead = y + 4.91 + HAND[2]; right = x - HAND[0]
    yaw = -math.degrees(math.atan2(right, ahead)) + side; pitch = math.degrees(math.atan2(z - HAND[1] - STEP, math.hypot(right, ahead))) + up
    xr(*(f'hand r {part} pose {HAND[0]} {HAND[1]} {HAND[2]} {yaw:.2f} {pitch:.2f} 0' for part in ('grip', 'aim'))); time.sleep(.5)

def pick():
    from PIL import Image
    do('coc FCVault'); time.sleep(8); do('StartQuest FCBegin', 'player.SetPos X 0', 'player.SetPos Y -1752', 'player.SetPos Z 2', 'player.SetAngle Z 0'); time.sleep(3)
    xr('spectator off', 'capture layers on', 'capture size 1920 1440', 'capture lens 40 32.18', 'fov eye l -51 51 40 -40', 'fov eye r -51 51 40 -40', 'head pose 0 1.65 0 0 -8 0', 'hand l grip pose -.30 .60 .10 0 12 0')
    print('stands', ask('player.GetPos X', 'player.GetPos Y', 'player.GetPos Z', 'GetQuestRunning FCBegin', 'GetNumericGameSetting "iActivatePickLength"', 'GetActiveMenuMode'), flush=True); taken = []
    TILT = 60       # the ray leaves the hand this much lower than the hand is held
    def under(): return str(ask('GetCrosshairRef')[0])[-6:]
    def shot(name): said = picture(f'pick-{name}'); taken.append(SHOTS / f'pick-{name}-left.png'); return said
    for k, name in enumerate(PLACES): point(name, 0, TILT); print(name, under() == f'{0xc5a + k:06X}', flush=True)
    point('Vault 13', 0, TILT); xr('btn a press 150'); time.sleep(2.5); print('box', ask('GetActiveMenuMode'), shot('box'), flush=True)
    xr('btn a press 150'); time.sleep(2); print('closed with A', ask('GetActiveMenuMode'), flush=True)
    point('Mojave', 0, TILT); print('Mojave', under(), flush=True); xr('btn a press 150'); time.sleep(6); print('film', picture('pick-film'), flush=True); taken.append(SHOTS / 'pick-film-left.png')
    end = time.time() + 200
    while time.time() < end:
        try: there = ask('player.GetInCell GSDocMitchellHouse', 'GetActiveMenuMode', 'player.GetPos X')
        except SystemExit as why: print('no answer', why, flush=True); break
        if there[0] == 1: break
        time.sleep(3)
    print("at the doctor's", there, flush=True); xr('head pose 0 1.65 0 0 -8 0')
    for k in range(4): time.sleep(6); print('later', k, ask('GetActiveMenuMode', 'player.GetPos X', 'player.GetPos Z'), shot(f'doc-{k}'), flush=True)
    pictures = [Image.open(p).convert('RGB').resize((800, 600)) for p in taken]; sheet = Image.new('RGB', (1600, 600 * ((len(pictures) + 1) // 2)))
    for k, p in enumerate(pictures): sheet.paste(p, (k % 2 * 800, k // 2 * 600))
    sheet.save(SHOTS / 'pick-sheet.jpg', quality=86)

if __name__ == '__main__':
    if sys.argv[1] == 'open': hold(*(Path(folder).resolve() for folder in sys.argv[2:] or [HERE.parent / 'map-world/hall']))
    elif sys.argv[1] == 'look': look(sys.argv[2:])
    elif sys.argv[1] == 'pick': pick()
    else: raise SystemExit(__doc__)
