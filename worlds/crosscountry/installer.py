"""Package the optional checkbox from the locally verified Filthy Casuals slots."""
from __future__ import annotations
import hashlib
from itertools import combinations
import json
from pathlib import Path,PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED

from tools import ttr_release as ttr_host
from ..names import ROAD
from .records import ROOT,OUT,MO,DATA,ESP,WORK
from .identity import sound
from .stories import JOBS,REGIONS
from .residents import RESIDENTS
from .signs import catalog

BASE=OUT/'Filthy-Casuals-TTR-1.2-Gameplay-QA.zip'
PACKAGE=OUT/f'Filthy-Casuals-TTR-{ttr_host.VERSION}-Playtest.zip'
KEY='TheWaste'
NAME=ROAD
TITLE=f'Filthy Casuals for TTR {ttr_host.VERSION} (playtest)'
OVERVIEW=(
    'Choose the VR features you want for Tale of Two Realities. Adjust reach and movement, use both hands, '
    'manage gear on your wrist, play pool, build a settlement and lead a crew. Optional travel modules add '
    'riding, driving and flight. The Long Haul adds a dangerous road between Vegas and D.C. '
    'Some modules require separate mods. Check the requirements beside each option.'
)
CONFIG='fomod/ModuleConfig.xml'
INFO='fomod/info.xml'
ART='fomod/images/the-long-haul.png'
PREVIEW=DATA.parent/'the-long-haul.png'
GUIDE=ROOT/'docs/wastes/The-Long-Haul.txt'
DESCRIPTION=(
    'Walk or drive the long way between Vegas and D.C. Eight regions stay put. Roads and ambushes change with each run. '
    'Take the lower freeway or the bridge into Fairfax. Scavenge wrecks, trade and take 24 voiced quests across eight towns. A breakdown can cost you your car. '
    'Start at Goodsprings West Pass, Jean Freight, '
    'Springvale or Fairfax. Requires TTW 3.4, YUPTTW, xNVSE and JIP LN. Enable FCTheLongHaul.esp. '
    'For driving in VR also install Uhmatt Drivable Cars 8b and select Ground driving for Uhmatt cars. '
    'The standard train stays available. Includes original dialogue with synthetic voices. Local playtest.'
)
# Only these already present modular files may be updated to the managed build.
CURRENT={
 'CityPlans/Filthy City Plans.esp',
 'FieldRuntime/NVSE/Plugins/FilthyFieldComfort.dll','GameCore/NVSE/Plugins/SeatedControls.dll',
 'GameInput/NVSE/Plugins/SeatedControls/SeatedInput.dll','FilthyMenu/NVSE/Plugins/FilthyCasualNativeSettings.dll',
 'FilthyMenu/menus/prefabs/RobCoEyebot/wrist.xml','VehicleRuntime/NVSE/Plugins/FilthyCasualVehicles.dll',
 'VehicleRuntime/NVSE/Plugins/FilthyCasualVehicles/FilthyCasualVehiclesInput.dll',
 'FieldControllerArt/NVSE/Plugins/FilthyCasualEnclave.dll','Pool/NVSE/Plugins/FilthyCasualPool.dll',
 'Pool/NVSE/user_defined_functions/FilthyCasualPool/SunnyTick.txt','ControlsBook/Filthy Casual Controls Book.esp',
 'ControlsBook/meshes/FilthyCasual/controls-book.nif',
}
if ttr_host.VERSION=='1.3':
    CURRENT.add('Settlements/NVSE/Plugins/FilthyCasualSettlements.dll')
EXTRA={'GameCore/'+file for file in ['meshes/FilthyCasual/wheel-guide.nif','textures/FilthyCasual/wheel-guide.dds']}
EXTRA.add('CityPlans/NVSE/user_defined_functions/FilthyCasual/City/Blueprints.txt')

def config(raw,art):
    doc=ET.fromstring(raw)
    if doc.find(f'.//plugin[@name="{NAME}"]') is not None:raise RuntimeError('Already applied')
    parent=doc.find('installSteps')
    step=ET.Element('installStep',name='Expansions')
    parent.insert(len(parent)-1,step)
    group=ET.SubElement(ET.SubElement(step,'optionalFileGroups',order='Explicit'),'group',name='Optional adventures',type='SelectAny')
    option=ET.SubElement(ET.SubElement(group,'plugins',order='Explicit'),'plugin',name=NAME)
    ET.SubElement(option,'description').text=DESCRIPTION
    if art:ET.SubElement(option,'image',path=ART)
    ET.SubElement(ET.SubElement(option,'files'),'folder',source=KEY,destination='')
    ET.SubElement(ET.SubElement(option,'typeDescriptor'),'type',name='Optional')
    doc.find('moduleName').text=TITLE
    ET.indent(doc,space='  ')
    return ET.tostring(doc,encoding='utf8',xml_declaration=True)

def files():
    actual={p.relative_to(DATA).as_posix():p for p in DATA.rglob('*') if p.is_file()}
    whitelist={ESP,'NVSE/Plugins/Scripts/ln_FCTheLongHaul.txt','textures/FCTheLongHaul/steel.dds','textures/FCTheLongHaul/road_n.dds'}
    whitelist.update({'meshes/FCTheLongHaul/track.nif','meshes/FCTheLongHaul/joint.nif','textures/FCTheLongHaul/creosote.dds'})
    from .printing import assets
    from .cellars import boards
    from .stencils import marks
    for _,name,*_ in marks():
        whitelist.update({f'meshes/FCTheLongHaul/{name}.nif',f'textures/FCTheLongHaul/{name}.dds'})
    for _,_,name in boards():
        whitelist.update({f'meshes/FCTheLongHaul/{name}.nif',f'textures/FCTheLongHaul/{name}.dds'})
    for _,_,obj,texture in assets():
        whitelist.update(p.relative_to(DATA).as_posix() for p in (obj,texture))
    for idx,*_ in catalog():
        whitelist.update({f'{folder}/FCTheLongHaul/road{idx:04x}.{suffix}' for folder,suffix in [('textures','dds'),('meshes','nif')]})
    for r,j in zip(REGIONS,JOBS):
        whitelist.update({f'meshes/FCTheLongHaul/front{r.number}.nif',f'textures/FCTheLongHaul/front{r.number}.dds'})
        from .cartography import paths
        from . import horizon,distance
        blocks=json.loads((WORK/'roads.json').read_text())['roads'][r.number-1]['blocks']
        sources=[*horizon.paths(r),*distance.textures(r),*(distance.destination(r,x,y) for x,y in blocks)]
        whitelist.update(p.relative_to(DATA).as_posix() for p in sources)
        whitelist.update(p.relative_to(DATA).as_posix() for p in paths(r))
        for i in range(len(j.lines(r))):
            for suffix in ('.lip','.ogg'):
                whitelist.add(sound(r,j,i).relative_to(DATA).with_suffix(suffix).as_posix())
    for r,w in zip(REGIONS,RESIDENTS,strict=True):
        for i in range(10,10+len(w.lines())):
            for suffix in ('.lip','.ogg'):
                whitelist.add(sound(r,w,i).relative_to(DATA).with_suffix(suffix).as_posix())
    from .witnesses import cast_rows
    for r,w,start in cast_rows():
        for i in range(start,start+len(w.lines())):
            for suffix in ('.lip','.ogg'):
                whitelist.add(sound(r,w,i).relative_to(DATA).with_suffix(suffix).as_posix())
    folder='NVSE/user_defined_functions/FCTheLongHaul/'
    whitelist.update(folder+f.name for f in Path(__file__).with_name('scripts').glob('*.txt') if not f.stem.startswith('ln_'))
    whitelist.update(folder+n+'.txt' for n in ('Dispatch','Zone','Drive','Local','Arrive','Cross','House','Silence',
        'Testimony','Options',*(f'{part}{n}' for part in ('Roll','Road','Room','Evidence') for n in range(1,9))))
    if actual.keys()!=whitelist:raise RuntimeError(('Check generated expansion payload',actual.keys()^whitelist))
    actual['docs/The-Long-Haul.txt']=GUIDE
    return actual

def verify(z):
    names=z.namelist()
    for name in names:
        path=PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or ':' in name or '\\' in name:raise RuntimeError(name)
    if len(names)!=len(set(k.casefold() for k in names)):raise RuntimeError('Duplicate payloads')
    doc=ET.fromstring(z.read(CONFIG))
    checks=doc.findall(f".//group[@type='SelectAny']/plugins/plugin[@name='{NAME}']")
    assert len(checks)==1 and checks[0].find('typeDescriptor/type').get('name')=='Optional'
    assert checks[0].find('files/folder').attrib==dict(source=KEY,destination='')
    assert len(doc.findall(f".//folder[@source='{KEY}']"))==1
    assert not doc.findall(f".//flagDependency[@flag='{KEY}']")
    assert not doc.findall(f".//file[@source='{KEY}']")
    expansion={key.split('/',1)[1] for key in names if key.startswith(KEY+'/')}
    assert expansion==set(files())
    folded={n.casefold() for n in expansion}
    for key in names:
        if key.startswith(KEY+'/'):continue
        if key.split('/',1)[1].casefold() in folded:raise RuntimeError('Payload leaks into '+key)
    with ZipFile(BASE) as src:
        old=ET.fromstring(src.read(CONFIG))
        original=[(p.get('name'),p.find('typeDescriptor/type').get('name')) for p in old.findall('.//plugin')]
        installed=[(p.get('name'),p.find('typeDescriptor/type').get('name')) for p in doc.findall('.//plugin') if p.get('name')!=NAME]
        assert installed==original
        # With the new option and label removed every rule, file, and original
        # default must match. This also covers all combinations of selections.
        steps=doc.find('installSteps')
        steps.remove(steps.find('installStep[@name="Expansions"]'))
        doc.find('moduleName').text=old.find('moduleName').text
        for el in (old,doc):
            for k in el.iter():
                if k.text is not None and not k.text.strip():k.text=None
                k.tail=None
        assert ET.tostring(old)==ET.tostring(doc)
    return sorted(expansion)

def selection(enabled,source=PACKAGE):
    with ZipFile(source) as z:
        exact=verify(z)
        if not enabled:return {}
        return {Path(key):z.read(KEY+'/'+key) for key in exact}

def package():
    # The fixed seed contains only add-on files. Replace the adapter DLLs
    # from the matching version's integrity-checked headset installation.
    if ttr_host.sha(BASE)!='9460b4b177b56a887d87aec32429598a76310a454f9c2217f4e84c04042043ec':
        raise RuntimeError('Unexpected modular seed')
    slot=MO/'mods'/('FC Headset Test'+ttr_host.SUFFIX)
    baseline=json.loads((slot/'.fc-headset-candidate').read_text())
    def current(key):
        rel=key.split('/',1)[1]
        data=(slot/rel).read_bytes()
        if hashlib.sha256(data).hexdigest()!=baseline[rel]:raise RuntimeError('Slot changed '+rel)
        return data
    items=files()
    tmp=PACKAGE.with_suffix('.pending')
    try:
        with ZipFile(BASE) as src,ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=4) as dst:
            assert CURRENT<=set(src.namelist()) and EXTRA.isdisjoint(src.namelist())
            for p in src.namelist():
                if p in CURRENT:raw=current(p)
                elif p==CONFIG:raw=config(src.read(p),PREVIEW.exists())
                elif p==INFO:
                    info=ET.fromstring(src.read(p))
                    info.find('Name').text=TITLE
                    info.find('Description').text=OVERVIEW
                    raw=ET.tostring(info,encoding='utf8',xml_declaration=True)
                else:raw=src.read(p)
                if ttr_host.VERSION=='1.3':
                    if p in {'Readme/docs/Filthy-field-install.txt','Readme/docs/Filthy-gameplay-controls.txt',
                             'ControllerRemapping/docs/CONTROLS-EDITOR.md'}:
                        raw=raw.replace(b'for TTR 1.2',b'for TTR 1.3',1)
                    if p=='Flashlight/README.md':
                        raw=(b'# 1.3 playtest\n\nVerified host SHA-256 \x60'+ttr_host.EXPECTED.encode()+
                            b'\x60. The notes below describe the earlier 1.2 build.\n\n'+raw)
                    if p=='Reference/docs/TTR-1.2-controls.txt':
                        raw=(b'TTR 1.3 playtest supplement\n'
                             b'Hold Grip on a backpack stack for three seconds to take it all.\n'
                             b'Check both ammo counters on the pouch. Holsters now tap once.\n'
                             b'The attached manual describes the earlier 1.2 controls and settings.\n'
                             b'Use the in-game bindings for any custom mappings.\n\n'+raw)
                dst.writestr(p,raw)
            for k in sorted(EXTRA):dst.writestr(k,current(k))
            if ttr_host.VERSION=='1.3':
                # All nine host-facing modules and the shared pool input layer
                # must come out byte-for-byte identical to the private build.
                shared=[p for p in src.namelist() if p.lower().endswith('.dll') and not p.startswith('Support/')]
                if len(shared)!=10 or any(src.read(k)!=current(k) for k in shared if k not in CURRENT):
                    raise RuntimeError('Check adapter or input module set')
            if PREVIEW.exists():dst.write(PREVIEW,ART)
            for k,p in sorted(items.items()):dst.write(p,KEY+'/'+k)
        assert selection(False,tmp)=={}
        picked=selection(True,tmp)
        assert all(data==items[path.as_posix()].read_bytes() for path,data in picked.items())
        with ZipFile(tmp) as z:
            if z.testzip():raise ValueError('Archive checksum mismatch')
            print(len(z.namelist()),'archive entries. Off 0. On',len(picked),'The Long Haul files.')
        tmp.replace(PACKAGE)
        print(PACKAGE,PACKAGE.stat().st_size,hashlib.sha256(PACKAGE.read_bytes()).hexdigest())
    finally:tmp.unlink(missing_ok=True)
if __name__=='__main__':package()
