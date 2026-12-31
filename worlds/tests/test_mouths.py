"""The way into a stretch: every scene its own, and always room for a truck to drive through it."""
import math,sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/'worlds/vault/map-world')]
from worlds.crosscountry import mouths
from worlds.crosscountry.atlas import REGIONS

HALF,HIGH=300,350                        # half the width a truck needs, and how high it reaches with its load

def turned(v,yaw,pitch,roll):
    """As the engine turns a thing: about its own x, then y, then z, each clockwise."""
    for axis,a in ((0,pitch),(1,roll),(2,yaw)):
        c,s=math.cos(math.radians(a)),math.sin(math.radians(a));i,j=[(1,2),(2,0),(0,1)][axis];v=v.copy();p,q=v[:,i].copy(),v[:,j].copy();v[:,i]=c*p+s*q;v[:,j]=c*q-s*p
    return v

class Mouths(unittest.TestCase):
    def test_no_two_alike(self):
        names=[s.__name__ for pair in mouths.SCENES for s in pair];self.assertEqual(len(names),16);self.assertEqual(len(set(names)),16)
        big=[max(s(),key=lambda p:(p[5] if len(p)>5 else 1)*(p[0] not in (mouths.SAND,mouths.RUBBLE,mouths.PINE,mouths.FIR)))[0] for pair in mouths.SCENES for s in pair]
        self.assertGreater(len(set(big)),12)
    def test_both_roads_differ(self):
        for r in REGIONS:
            for end in (1,-1):
                seen=[{p[3] for p in mouths.pieces(r) if p[0]==end and p[1]==low and not p[2]} for low in (False,True)]
                self.assertNotEqual(*seen)
    def test_a_truck_fits(self):
        try:
            import shapes
            from worlds.inspector import shapes as both
            from worlds.classic.growth import forms
            from worlds.crosscountry.records import sources,text
            models={i:text(dict(f)[b'MODL']).lower().replace('/','\\') for s in sources() for t in (b'STAT',b'SCOL',b'MSTT') for i,f in s.named(t) if b'MODL' in dict(f)}
        except Exception as gone:self.skipTest(f'needs the player\'s own game: {gone!r}')
        parts=[(s.__name__,p) for pair in mouths.SCENES for s in pair for p in s()]+[('tunnel',p) for p in mouths.tunnel(1.35)]
        missing={hex(p[0]) for _,p in parts if p[0] not in models};self.assertEqual(missing,set())
        got=shapes.taken({'meshes\\'+models[p[0]] for _,p in parts});kept={};blocked=[];unread=set()
        for name,(base,u,v,lift,turn,*more) in parts:
            scale,pitch,roll=(*more,*(1,0,0)[len(more):])
            if base not in kept:
                # Both what is drawn and what one bumps into: they are not the same shape in the game's own rocks.
                try:kept[base]=both.read(got['meshes\\'+models[base]]).corners
                except Exception:unread.add((name,models[base]));kept[base]=None
            if kept[base] is None:continue
            w=turned(kept[base].reshape(-1,3)*scale,turn,pitch,roll).reshape(-1,3,3)+(v,u,lift);low,high=w.min(1),w.max(1)
            if ((high[:,0]>-HALF)&(low[:,0]<HALF)&(high[:,2]>25)&(low[:,2]<HIGH)).any() and u>-1500:blocked.append(f'{name} {models[base]} at {u:.0f} {v:.0f} reaches {np.abs(w[...,0][(high[:,2]>25)&(low[:,2]<HIGH)]).min():.0f}')
        print('not readable here:',sorted(unread));self.assertFalse(blocked,'\n'+'\n'.join(blocked))

if __name__=='__main__':unittest.main()
