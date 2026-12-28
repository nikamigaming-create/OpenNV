"""Warm light on the near road, falling away to a cooler pool at distance."""
from .records import P,SELF,rec,sub

def lamps():
    records=bytearray()
    for n,(name,radius,r,g,b,fade) in enumerate((
            ('FCWDipped',470,254,219,160,1.04),
            ('FCWDriving',862,242,230,183,1.35),
            ('FCWInstruments',65,255,172,86,.49))):
        # A dynamic, non-carryable game light. No meshes or looping effects.
        props=P('<iI4BIffII',-1,radius,r,g,b,0,1,1.,90.,0,0)
        records+=rec('LIGH',SELF+0x1740+n,sub('EDID',name)+sub('OBND',bytes(12))+
                     sub('DATA',props)+sub('FNAM',P('<f',fade)))
    return bytes(records)
