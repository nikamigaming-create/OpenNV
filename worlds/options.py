"""A page in the Mod Configuration Menu, for whoever has that mod. Without it everything keeps its usual value.

MCM lists the items of one form list, and shows on the right what the script of the chosen mod writes there. So a land of
ours has one item that nobody ever carries, one number for each choice, and one script that runs while the menu is open.
Every choice is a switch that is on by default, and its number is 0 then: a save made before there was a page stays right.
"""
from dataclasses import dataclass
from .crosscountry.records import sub,rec,glob,P

MENU='The Mod Configuration Menu.esp'
MODS=0xae6                                  # MCM's own list of the mods it shows
PAUSED=1013                                 # the menu MCM lives in
SWITCH=4                                    # MCM's own number for an option that is on or off
UI='StartMenu/MCM/'

@dataclass(frozen=True)
class Choice:
    name:str        # the number in the plugin, without the key of the land: 1 is off
    title:str
    told:str        # one line under the page

QUIET=Choice('Quiet','News of the road','messages about what lies ahead.')
CALM=Choice('Calm','Raiders on the road','when off, nobody waits for you beside it. Counts from the next trip.')
CHOICES=(QUIET,CALM)

def records(key,title,first):
    """One item for the list and one number for each choice. ``first``: that many free forms in a row, and one more."""
    numbers=b''.join(glob(key+c.name,first+1+n) for n,c in enumerate(CHOICES))
    item=rec('MISC',first,sub('EDID',key+'Options')+sub('OBND',bytes(12))+sub('FULL',title)+sub('DATA',P('<if',1,0)))
    return dict(GLOB=numbers,MISC=item)

def begin(esp,first,script):
    """What the runner does once a save is loaded: the item goes on MCM's list, and the page is ready."""
    return f'''
if eval (IsModLoaded "{esp}") && (IsModLoaded "{MENU}")
    ref mods = GetFormFromMod "{MENU}" "{MODS:06X}"
    ref item = GetFormFromMod "{esp}" "{first&0xffffff:06X}"
    ref page = CompileScript "{script}"
    if eval (IsFormValid mods) && (IsFormValid item) && (IsFormValid page)
        if eval (ListGetFormIndex mods item) < 0
            ListAddForm mods item
        endif
        SetGameMainLoopCallback page 1 1 2
    endif
endif
'''

def page(esp,key):
    """Shows the choices when the page opens, and keeps what was chosen."""
    shown=kept=usual=''
    for n,c in enumerate(CHOICES,1):
        at=f'{UI}MCM_Options/Option{n}/'
        shown+=f'''        SetUIFloat "{at}_enable" 1
        SetUIFloat "{at}_type" {SWITCH}
        SetUIString "{at}_title" "{c.title}"
        SetUIString "{at}_textOn" "On"
        SetUIString "{at}_textOff" "Off"
        let fcOn := !{key}{c.name}
        SetUIFloat "{at}_value" fcOn
'''
        kept+=f'''        if fcOption == {n}
            let {key}{c.name} := !fcOn
        endif
'''
        usual+=f'        let {key}{c.name} := 0\n'
    told=' '.join(f'{c.title}: {c.told}' for c in CHOICES)
    return f'''int fcOption
int fcOn
begin function {{}}
    if eval !(MenuMode {PAUSED})
        return
    endif
    if eval (GetUIFloat "{UI}_ActiveMod") != (GetModIndex "{esp}")
        return
    endif
    if eval GetUIFloat "{UI}_Default"
        SetUIFloat "{UI}_Default" 0
{usual}        SetUIFloat "{UI}_Reset" 1
    endif
    if eval GetUIFloat "{UI}_NewValue"
        let fcOption := GetUIFloat "{UI}_ActiveOption"
        let fcOn := GetUIFloat "{UI}_Value"
{kept}        SetUIFloat "{UI}_NewValue" 0
        SetUIFloat "{UI}_ActiveOption" 0
        SetUIFloat "{UI}_Reset" 1
    endif
    if eval GetUIFloat "{UI}_Reset"
{shown}        SetUIString "{UI}MCM_Info/string" "{told}"
        SetUIFloat "{UI}MCM_Info/visible" 1
        SetUIFloat "{UI}_Reset" 0
    endif
end
'''
