"""Scripts find things by their number, not by their name.

The plain game keeps the names of its worlds, topics and variables, and forgets all others once it has read a plugin.
Some mods keep them, and Tale of Two Wastelands comes with such mods, but a world has to work without. So whoever writes
a script uses names, and this turns them into lookups by plugin and number at the head of the script.
"""
import re
from ..crosscountry.records import records,fields,body,text

KEPT=(b'GLOB',b'WRLD',b'CELL',b'DIAL',b'INFO')          # the game still knows these by name
GAME=(b'MISC',b'AMMO',b'WEAP',b'ALCH',b'BOOK',b'ARMO',b'KEYM',b'FACT',b'PACK',b'SOUN',b'EXPL',b'STAT')
# The argument in GetActorValue Lockpick means the skill, even though the item
# with that editor ID is a valid form in the very same line.
ACTOR_VALUE = r'\b(?:Get(?:Base|Permanent)?|Set|Mod|Damage|Restore|Force)(?:ActorValue|AV)\b[ \t]+[A-Za-z_]\w*'
WORD=re.compile(r'"[^"]*"|;.*|' + ACTOR_VALUE + r'|\b[A-Za-z_]\w*', re.I)
BEGIN=re.compile(r'^\s*begin function\b.*$',re.I|re.M)

def names(plugins,kinds=()):
    """Where every named thing is: name to file and number. ``plugins``: file name and content. ``kinds``: only these."""
    found={}
    for file,raw in plugins:
        for tag,form,flags,at,size,_ in records(raw,tops=kinds) if kinds else records(raw):
            if tag in KEPT:continue
            name=next((text(v) for k,v in fields(body(raw,flags,at,size)) if k==b'EDID'),'')
            if name:found.setdefault(name.lower(),(file,form&0xffffff))
    return found

def numbered(script,known):
    """The same function with a variable in the place of each such name."""
    used={}
    def word(m):
        name=m[0]
        return used.setdefault(name.lower(),'at'+name) if name.lower() in known else name
    begin=BEGIN.search(script)
    if not begin:return script
    rest=WORD.sub(word,script[begin.end():])
    if not used:return script
    declared=''.join(f'ref {v}\n' for v in used.values())
    looked=''.join(f'\n    let {v} := GetFormFromMod "{known[k][0]}" "{known[k][1]:06X}"' for k,v in used.items())
    return script[:begin.start()]+declared+begin[0]+looked+rest

def rewrite(data,ours,game):
    """All functions under ``data``. ``ours``: file name and content of each plugin of ours. ``game``: the same of the game's."""
    known={**names((game,),GAME),**names(ours)}
    for path in data.glob('NVSE/user_defined_functions/**/*.txt'):
        said=path.read_text('cp1252');made=numbered(said,known)
        if made!=said:path.write_bytes(made.replace('\r\n','\n').replace('\n','\r\n').encode('cp1252'))
