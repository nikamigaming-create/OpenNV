"""The far land reaches every corner of a world: python worlds/tests/check-far-land.py

The game lays it out from the south-west corner, as far as the third number of the settings says. When that number stops
short, the rest of the world ends in the sky. Nothing is drawn here, so it needs no game and takes a moment.
"""
import struct
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from worlds.classic import ground
from worlds.crosscountry import horizon

ROAD=((4,24,12),(8,32,16),(16,32,32))

class Nowhere:
    """A world without land of its own."""
    key='FCTestLand';x0=y0=0;heights=None
    def albedo(self):return None

def main():
    kept=horizon.layer,horizon.images
    horizon.layer=lambda *_:b'';horizon.images=lambda *_:()
    try:
        with tempfile.TemporaryDirectory() as folder:
            for tiles in (None,ROAD):
                ground.distant(Nowhere(),Path(folder),tiles)
                _,largest,reach,west,south,east,north,_=struct.unpack('<iii4hi',horizon.settings(Nowhere).read_bytes())
                assert west+reach==east+1 and south+reach==north+1,(reach,west,south,east,north)
                assert reach%largest==0,(reach,largest)
    finally:horizon.layer,horizon.images=kept
    print('ok check-far-land')

if __name__=='__main__':main()
