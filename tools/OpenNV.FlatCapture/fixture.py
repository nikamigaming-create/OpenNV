"""Mount just the dedicated portable diagnostic profile for one unsaved run."""
from pathlib import Path
import re,os,sys,json,shutil,hashlib
import flat_desktop as desktop
import slot
from flat_desktop import home,qa,state
GAME=Path(os.environ.get('FC_FLAT_GAME',r'D:\SteamLibrary\steamapps\common\Fallout New Vegas'))
def default_studio():
    if 'FC_FLAT_STUDIO' in os.environ:return Path(os.environ['FC_FLAT_STUDIO'])
    for p in [home.parents[1]/'local/route-2077',home.parents[2]/'route-2077']:
        if (p/'player/portable.txt').is_file():return p
    return home.parents[1]/'local/route-2077'
STUDIO=default_studio()
MO=STUDIO/'player'
PROFILE=MO/'profiles/Flat TTW'
GATE=STUDIO.parent/'head-studio/turn.ps1'
PLUGIN='OpenNVPrivateSession.dll'
PRIVATE_DLL=slot.game/'Data/NVSE/Plugins'/PLUGIN
BACKUP=qa/'portable-state.json'
MASTERS=tuple(s+'.esm' for s in (
    'FalloutNV','DeadMoney','HonestHearts','OldWorldBlues','LonesomeRoad','GunRunnersArsenal',
    'Fallout3','Anchorage','ThePitt','BrokenSteel','PointLookout','Zeta','CaravanPack','ClassicPack',
    'MercenaryPack','TribalPack','TaleOfTwoWastelands','YUPTTW'))
PRODUCT=frozenset({'FCTheWaste.esp','FCFallout1Land.esp','FCFallout2Land.esp','FCMidwest.esp'})
FILES=('Fallout.ini','FalloutPrefs.ini','FalloutCustom.ini','plugins.txt','loadorder.txt','modlist.txt')

def rows(path):
    return [s.strip() for s in path.read_text('utf-8-sig').splitlines() if s.strip() and not s.startswith('#')]

def digest(data):return hashlib.sha256(data).hexdigest()

def check_local(path):
    if path.is_symlink() or not path.is_absolute() or path.resolve()!=path or (path.exists() and path.is_file() and path.stat().st_nlink!=1):
        raise ValueError('Not an independent local file or folder: '+str(path))

def protected():
    saves=PROFILE/'saves'
    check_local(saves)
    return {str(p.relative_to(saves)):slot.sha(p) for p in saves.rglob('*') if p.is_file()}

def inspect_profile():
    for p in (MO,PROFILE,MO/'ModOrganizer.ini',PROFILE/'settings.ini',*(PROFILE/f for f in FILES)):
        check_local(p)
        if not p.exists():raise FileNotFoundError(p)
    ini=slot.portable(MO).read_bytes()
    if b'selected_profile=@ByteArray(Flat TTW)' not in ini or b'title=Tale of Two Wastelands' not in ini:
        raise ValueError('Expected dedicated Flat TTW launch entry')
    if not {'LocalSaves=true','LocalSettings=true'}<=set(rows(PROFILE/'settings.ini')):
        raise ValueError('Require local saves and local settings')
    if not (MO/'mods/Tale of Two Wastelands 3.4').is_dir():raise ValueError('Required TTW profile unavailable')
    active=rows(PROFILE/'plugins.txt')
    if tuple(active[:len(MASTERS)])!=MASTERS or set(active[len(MASTERS):])-PRODUCT or len(set(active))!=len(active):
        raise ValueError('Not the supported Flat TTW test order. Other profiles are never changed.')
    return active

def change(name,data,mode):
    if name.endswith('.ini'):
        text=data.decode('latin-1')
        settings={'bFull Screen':0,'iSize W':1920,'iSize H':1080,'iPresentInterval':0,
                  'bPreemptivelyUnloadCells':1,'bAlwaysActive':1,'bSaveOnTravel':0,'bSaveOnRest':0,
                  'bSaveOnWait':0,'bSaveOnInteriorExteriorSwitch':0,'bMusicEnabled':0}
        for key,v in settings.items():
            text=re.sub('(?im)^'+re.escape(key)+r'=\d+',key+'='+str(v),text)
        if not re.search(r'(?im)^bAlwaysActive=',text):
            text=re.sub(r'(?im)^\[General\]',r'[General]\r\nbAlwaysActive=1',text,count=1)
        return text.encode('latin-1')
    lines=data.decode('utf-8-sig').splitlines()
    if name in ('plugins.txt','loadorder.txt') and mode=='base':lines=list(MASTERS)
    elif name=='loadorder.txt':lines=[s for s in lines if s not in ('FCRead1.esp','FCRead2.esp')]
    if name=='modlist.txt':
        def active(line):
            if line=='+05 Test' or (mode=='base' and re.match(r'^\+\d\d ',line)):return '-'+line[1:]
            return line
        lines=[active(line) for line in lines]
    return ('\r\n'.join(lines)+'\r\n').encode('utf-8')

def stage(mode):
    desktop.guard()
    if mode not in {'base','project'}:raise ValueError('Select base or project')
    active=inspect_profile()
    dll=state/'build'/PLUGIN
    if not dll.is_file():raise FileNotFoundError('Build the recorder first')
    if BACKUP.exists() or PRIVATE_DLL.exists() or slot.binding.exists() or slot.original.exists():
        raise RuntimeError('Unfinished session. Check previous job before recovery.')
    data=dict(profile=str(PROFILE),saves=protected(),plugin=slot.sha(dll),files={})
    updates={}
    for f in FILES:
        raw=(PROFILE/f).read_bytes()
        new=change(f,raw,mode)
        data['files'][f]={'before':raw.hex(),'mounted':new.hex()}
        updates[f]=new
    slot.enter(GAME,MO)
    try:
        slot.own(PRIVATE_DLL)
        PRIVATE_DLL.parent.mkdir(parents=True,exist_ok=True)
        with BACKUP.open('x',encoding='ascii') as dst:json.dump(data,dst)
        with PRIVATE_DLL.open('xb') as dst,dll.open('rb') as src:shutil.copyfileobj(src,dst)
        if slot.sha(PRIVATE_DLL)!=data['plugin']:raise ValueError('Session plugin build changed')
        for f,b in updates.items():
            if bytes.fromhex(data['files'][f]['before'])!=b:(PROFILE/f).write_bytes(b)
        print('Prepared',mode,len(active) if mode=='project' else len(MASTERS),'plugins and the diagnostic companion',flush=True)
    except BaseException:
        if BACKUP.exists():restore()
        else:slot.leave(MO)
        raise

def restore():
    desktop.guard()
    check_local(BACKUP)
    data=json.loads(BACKUP.read_bytes())
    if data['profile']!=str(PROFILE) or set(data['files'])!=set(FILES):raise ValueError('Unexpected portable backup')
    conflicts=[]
    try:
        for f,doc in data['files'].items():
            p=PROFILE/f
            check_local(p)
            before=bytes.fromhex(doc['before'])
            desired=bytes.fromhex(doc['mounted'])
            raw=p.read_bytes()
            if raw==before:continue
            if raw!=desired:
                if f.endswith('.ini'):
                    conflicts.append(f);continue
                lines=[s for s in desired.decode('utf-8-sig').splitlines() if s and not s.startswith('#')]
                if sorted(rows(p))!=sorted(lines):
                    conflicts.append(f);continue
            p.write_bytes(before)
            if p.read_bytes()!=before:conflicts.append(f)
        if PRIVATE_DLL.exists():
            check_local(PRIVATE_DLL)
            if slot.sha(PRIVATE_DLL)!=data['plugin']:conflicts.append(PLUGIN)
            else:PRIVATE_DLL.unlink()
        if protected()!=data['saves']:conflicts.append('saves')
    finally:
        if slot.binding.exists():slot.leave(MO)
    if conflicts:raise RuntimeError(('Preserved changed files. Review portable backup',conflicts))
    BACKUP.unlink()
    print('Original profile files and local saves verified',flush=True)
if __name__=='__main__':
    if sys.argv[1:] in (['stage','base'],['stage','project']):stage(sys.argv[2])
    elif sys.argv[1:]==['restore']:restore()
    else:raise ValueError('Unsupported worker operation')
