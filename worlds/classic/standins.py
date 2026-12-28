"""What stands in New Vegas for a Fallout 3 model that New Vegas alone does not have.

A street building has its front on its own -Y side, and so has every building named here. A diner sign and a Ferris
wheel have nothing that could pass for them, so without Tale of Two Wastelands those two are left out.
"""

TOWN='architecture/urban/oldtown/'
DECO='architecture/urban/artdeco/'
BLOCK='architecture/urban/buildingscomplete/'
WASTELAND='architecture/wasteland/'
CLIFF='landscape/rocks/cliffs/cliffcanyon'
CANYON='landscape/nv_rocks/nvn_cliffcanyon'
BOARD='clutter/billboards/billboard'
WRECK='vehicles/wreckage/car'

RED,BROWN,PALE='architecture/noso/rowhousebasecred01_nv','architecture/noso/rowhousebasebred01_nv','architecture/noso/rowhouse02_nv'
PLAIN='architecture/freeside/atomicwranglerext'
SHOP,SHOP2='architecture/westside/nvwestsideliquorstore','architecture/westside/nvwestsideliquorstore02'
OFFICE='architecture/repconhq/officebldg0'
FLATS='architecture/generic/apartmentpre0'
HOUSE='nvdlc03/architecture/wasteland/wastelandhomeext02'
VILLAGE='nvdlc03/architecture/village/villagehome01'
GOODSPRINGS='architecture/goodsprings/nv_goodspr_home0'
RANCH='architecture/noso/nv_noso_ranchhouse03'

MODELS={
    TOWN+'rowhouse01':TOWN+'otbldg03',
    TOWN+'rowhouse02':PALE,
    TOWN+'rowhouse03':SHOP,
    TOWN+'rowhouse04':TOWN+'otbldg03',
    TOWN+'otbldg01':RED,
    TOWN+'otbldg02':BROWN,
    TOWN+'otbldg04':SHOP2,
    DECO+'artdeco01':BROWN,
    DECO+'artdeco02':RED,
    DECO+'artdeco03':PALE,
    DECO+'artdeco04':PLAIN,
    DECO+'artdecocor01':RED,
    DECO+'artdecocor02':PLAIN,
    BLOCK+'blddupontangled02':BLOCK+'blddupontangled01',
    BLOCK+'classicbldcmall01':OFFICE+'2',
    BLOCK+'classicbldcoval01':OFFICE+'3',
    BLOCK+'schoolchunk01':FLATS+'1',
    BLOCK+'schoolchunk02':FLATS+'2',
    WASTELAND+'wastelandhomeext02':HOUSE,
    WASTELAND+'wastelandhomeext03':VILLAGE,
    WASTELAND+'wastelandhomeext04':GOODSPRINGS+'2',
    WASTELAND+'wastelandhomeext05':HOUSE,
    WASTELAND+'wastelandhomeext06':RANCH,
    WASTELAND+'wastelandhomeext07':VILLAGE,
    WASTELAND+'wastelandhomeext08':GOODSPRINGS+'3',
    WASTELAND+'gasstation01':'architecture/novac/novac_gasstationanv',
    WASTELAND+'superdupermart01':OFFICE+'1',
    WASTELAND+'satellitefacilitybroken01':'nvdlc03/architecture/wasteland/satellitefacilitybroken01',
    WASTELAND+'highway/concretedivider01':'architecture/paradisefalls/parkinglot/jerseybarricade02',
    WASTELAND+'highway/concretedivider02':'architecture/paradisefalls/parkinglot/jerseybarricade04',
    'architecture/urban/streetdressing/trafficlight02':'architecture/urban/streetdressing/streetlight03',
    'architecture/urban/rubble/ibeam02':'architecture/urban/rubble/ibeam01',
    'clutter/dumpster/dumpsteraltstorage01':'clutter/dumpster/dumpsteraltstorage03',
    CLIFF+'l01':CANYON+'l01',
    CLIFF+'l02':CANYON+'l02',
    CLIFF+'l03':CANYON+'l03',
    CLIFF+'m01':CANYON+'m01',
    BOARD+'01a':BOARD+'08b',
    BOARD+'01b':BOARD+'08b',
    BOARD+'02a':BOARD+'08b',
    BOARD+'03a':BOARD+'tallnv',
    'vehicles/carhulk01':WRECK+'01hulkbodystatic',
    'vehicles/carhulk02':WRECK+'03hulkbodystatic02',
    'vehicles/carhulk03':WRECK+'03hulkbodystatic',
    'vehicles/car10hulk':WRECK+'10hulkbodystatic'}
# The same fire, but New Vegas only has it as something to cook on.
RECORDS={'clutter/camps/campfire01':(0x13e3fa,'ACTI')}
ABSENT={'architecture/diner/dinersign','dlc04/architecture/boardwalk/dlc04ferriswheelstatic01'}

# The shared cast dresses one man in clothes that came with an early order of the game.
CLOTHES={'preordarmortribalraiding':'NVDLC02DeadHorseStalker'}

def clothes(name):
    """The clothes that are really worn for ``name``."""
    return CLOTHES.get(name.lower(),name) if name else name

def model(name):
    """The model that is really drawn for ``name``."""
    return MODELS.get(name,name)

def fill(found,ending=''):
    """Let every stand-in be found under the name of what it stands in for."""
    for name,other in MODELS.items():found[name+ending]=found[other+ending]
    return found
