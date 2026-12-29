"""Only in a disposable worker. Observe New on a monitor using the unmodified playtest slot."""
import time
import wire
import license_wire
import machine_wire as desk
from locker import require

PLUGINS = ()
EXTRA_MODS = desk.EXTRA_MODS
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', .03))


def run(profile):
    import flat_desktop
    from flat_package import verify
    flat_desktop.guard()
    verify()
    require(not list((profile / 'saves').glob('*.fos')), True, 'empty profile')
    license_wire.first()
    first = time.monotonic()
    seen = set()
    while time.monotonic() - first < 155:
        status = wire.state()
        if not wire.alive():
            raise RuntimeError('Lost game')
        if status.get('loading') == '0':
            stage = desk.value('*FCMapState')
            marker = float(desk.value('*FCMapTime'))
            zone = status.get('cell', '')
            if stage == '3':
                for label, start, end in (('people', 8.5, 12), ('fall', 46.8, 51),
                                          ('rig', 90, 96), ('driver', 111, 114.5)):
                    if start <= marker <= end and label not in seen:
                        print('Table', label, marker, round(time.monotonic()-first, 1), status, flush=True)
                        desk.diagnostic_frame('opening-' + label)
                        seen.add(label)
            elif zone.endswith('000A00 kind 57') and 'drive' not in seen:
                desk.until('player.AuxVarGetFlt "*FCRoadLoop"', '1', 5)
                require(desk.value('*FCTruckMatch'), '1', 'surviving rig')
                time.sleep(2.1)
                desk.diagnostic_frame('opening-drive')
                seen.add('drive')
            elif zone.endswith('000800 kind 57') and desk.value('*FCLMode') == '1':
                desk.diagnostic_frame('opening-robco')
                break
        time.sleep(.22)
    require(sorted(seen), sorted(('people','fall','rig','driver','drive')), 'normal sequence')
    require(desk.value('*FCLSlide'), '1', 'license first page')
    require(desk.exits(), ['1'] * 3, 'closed exits')
    require(desk.card_count(), '0', 'empty wallet')
    desk.identify()
    desk.portrait()
    desk.dials()
    desk.printer()
    require(desk.exits(), ['1'] * 3, 'closed until pickup')
    desk.pickup()
    require(desk.card_count(), '1', 'one card')
    require(desk.exits(), ['0'] * 3, 'open after pickup')
    print('Flat New through license in one game', flush=True)
