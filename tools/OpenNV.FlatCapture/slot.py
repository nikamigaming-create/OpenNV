"""A private stock-game directory of same-disk read-only inputs.
The portable organiser is redirected for this job only. Everything generated,
including logs and the graphics library, stays below the local capture root.
"""
from pathlib import Path
import os,sys,re,json,hashlib,struct,shutil,ctypes as C
from flat_desktop import state,qa,guard
game=state/'game'
receipt=qa/'stock.json'
original=qa/'portable.ini.temporary'
binding=qa/'binding.json'
rootnames={'FalloutNV.exe','FalloutNVLauncher.exe','FalloutNV.ico','Fallout_default.ini','nvse_1_4.dll','nvse_loader.exe','nvse_steam_loader.dll',
           'atimgpud.dll','binkw32.dll','GDFFalloutNV.dll','libvorbis.dll','libvorbisfile.dll','ogg.dll','ssce5432.dll','steam_api.dll','steam_appid.txt',
           'low.ini','medium.ini','high.ini','VeryHigh.ini','MainTitle.wav'}
required={'FalloutNV.exe','nvse_1_4.dll','nvse_loader.exe','steam_api.dll','Fallout_default.ini','Data/FalloutNV.esm'}
assets={'.esm','.bsa','.nam','.sdp','.bik','.ogg','.mp3','.wav','.txt'}
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def identity(p):
    # Standard version resource. No executable byte patterns or addresses.
    with p.open('rb') as f:
        if f.read(2)!=b'MZ':raise ValueError('Invalid application')
        f.seek(60);offset=int.from_bytes(f.read(4),'little')
        f.seek(offset)
        if f.read(6)!=b'PE\0\0L\x01':raise ValueError('Expected Win32 x86')
    api=C.windll.version
    size=api.GetFileVersionInfoSizeW(str(p),None)
    if not size:raise ValueError('Version required')
    buf=C.create_string_buffer(size)
    val=C.POINTER(C.c_ulong)()
    n=C.c_ulong()
    if not api.GetFileVersionInfoW(str(p),0,size,buf) or not api.VerQueryValueW(buf,'\\',C.byref(val),C.byref(n)):
        raise RuntimeError('Missing version metadata')
    return dict(version='.'.join(map(str,(val[2]>>16,val[2]&65535,val[3]>>16,val[3]&65535))),arch='x86',sha256=sha(p))
def own(path):
    if path.resolve()!=path or not path.is_relative_to(state) or path.is_symlink():raise ValueError('Unexpected local redirect '+str(path))
def sync(owned):
    owned=owned.resolve(strict=True)
    if not owned.is_dir() or owned.is_relative_to(state) or state.is_relative_to(owned):raise ValueError('Choose the separate owned installation')
    qa.mkdir(exist_ok=True,parents=True)
    own(qa);own(game)
    if game.exists() and not receipt.is_file():raise FileExistsError('Unrecognised test slot')
    if receipt.exists():
        old=json.loads(receipt.read_bytes())
        if old['owned']!=str(owned):raise ValueError('Different installed product')
    else:old={}
    src={p.name:p for p in owned.iterdir() if p.name in rootnames and p.is_file()}
    for p in (owned/'Data').rglob('*'):
        if not p.is_file():continue
        key=p.relative_to(owned).as_posix()
        if p.suffix.lower() in assets or key.lower()=='data/nvse/nvse_config.ini':src[key]=p
    if required-set(src):raise FileNotFoundError(tuple(required-set(src)))
    ids={f:identity(src[f]) for f in ('FalloutNV.exe','nvse_1_4.dll','nvse_loader.exe')}
    if ids['FalloutNV.exe']['version']!='1.4.0.525':raise ValueError('Unsupported build for native visits')
    dll=state/'build/d3d9.dll'
    if not dll.is_file():raise FileNotFoundError('Run build.cmd first')
    ids['systemGraphics']=identity(Path(os.environ['WINDIR'])/'SysWOW64/d3d9.dll')
    ids['display']=sha(dll)
    voice=state/'build/dsound.dll'
    ids['audio']=sha(voice)
    manifest={'owned':str(owned),'identity':ids,'links':sorted(src)}
    if old and set(old['links'])-set(src):raise ValueError('An owned file disappeared. Reconcile the dedicated links.')
    if not old:receipt.write_text(json.dumps(manifest,indent=1))
    game.mkdir(exist_ok=True)
    for key,p in src.items():
        if p.resolve()!=p or p.is_symlink():raise ValueError('Expected a local stock game '+key)
        dest=game/key
        own(dest)
        if not dest.exists():
            dest.parent.mkdir(parents=True,exist_ok=True)
            os.link(p,dest)
        if not dest.samefile(p):raise ValueError('Source changed '+key)
    for label,dll in [('display',dll),('audio',voice)]:
        chosen=game/dll.name
        own(chosen)
        if chosen.exists():
            if chosen.stat().st_nlink!=1 or sha(chosen) not in (old.get('identity',{}).get(label),ids[label]):
                raise ValueError('Unrecognised local library. No replacement.')
        if not chosen.exists() or sha(chosen)!=ids[label]:
            part=game/(label+'.part')
            if part.exists() or part.is_symlink():raise FileExistsError(part)
            try:
                shutil.copyfile(dll,part)
                if sha(part)!=ids[label]:raise ValueError('Unverified local build')
                part.replace(chosen)
            finally:part.unlink(missing_ok=True)
    receipt.write_text(json.dumps(manifest,indent=1))
    return manifest

def rewrite(data,src,dst):
    count=0
    for a,b in [(src.as_posix(),dst.as_posix()),(str(src).replace('\\','\\\\'),str(dst).replace('\\','\\\\'))]:
        a=a.encode('utf8');b=b.encode('utf8')
        count+=data.count(a)
        data=data.replace(a,b)
    if not count:raise ValueError('Portable paths do not match the selected game')
    return data
def portable(organizer):
    organizer=organizer.resolve(strict=True)
    ini=organizer/'ModOrganizer.ini'
    if not (organizer/'portable.txt').is_file() or ini.is_symlink() or ini.resolve()!=ini:
        raise ValueError('A separate portable organizer is required')
    if not (organizer/'ModOrganizer.exe').is_file():raise FileNotFoundError('Portable MO2')
    return ini
def enter(owned,organizer):
    guard()
    ini=portable(organizer)
    if original.exists() or binding.exists():raise RuntimeError('Restore the prior portable settings before mounting')
    doc=sync(owned)
    raw=ini.read_bytes()
    changed=rewrite(raw,owned.resolve(strict=True),game)
    if game.as_posix().encode('utf-8')+b'/nvse_loader.exe' not in changed:raise ValueError('Missing xNVSE launch setting')
    original.write_bytes(raw)
    binding.write_text(json.dumps({'ini':str(ini),'before':sha(original),'during':hashlib.sha256(changed).hexdigest()}))
    try:ini.write_bytes(changed)
    except BaseException:
        ini.write_bytes(raw);original.unlink();binding.unlink();raise
    print('Isolated stock input',doc['identity']['FalloutNV.exe']['version'],len(doc['links']),'links')
def leave(organizer):
    ini=portable(organizer)
    bind=json.loads(binding.read_bytes())
    if str(ini)!=bind['ini'] or sha(original)!=bind['before']:raise RuntimeError('Original settings changed, preserved')
    if sha(ini)==bind['during']:ini.write_bytes(original.read_bytes())
    elif sha(ini)!=bind['before']:
        owned=Path(json.loads(receipt.read_bytes())['owned'])
        raw=rewrite(ini.read_bytes(),game,owned)
        if raw!=original.read_bytes():
            # Only restore our stock paths when MO2 also changed unrelated settings.
            print('Retained unrelated organizer changes',flush=True)
        ini.write_bytes(raw)
    if game.as_posix().encode('utf-8') in ini.read_bytes():raise RuntimeError('Private path retained')
    print('Restored game path, original INI byte-identical',sha(ini)==bind['before'])
    original.unlink();binding.unlink()
if __name__=='__main__':
    if sys.argv[1]=='enter':enter(Path(sys.argv[2]),Path(sys.argv[3]))
    elif sys.argv[1]=='leave':leave(Path(sys.argv[2]))
    elif sys.argv[1]=='check':
        m=sync(Path(sys.argv[2]));print('Win32 stock links',len(m['links']),m['identity']['FalloutNV.exe']['version'])
    else:raise ValueError('Require enter, leave or check')
