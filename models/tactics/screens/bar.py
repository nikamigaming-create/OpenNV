from item import *
from measure import *
import numpy as np
F=Image.open('film/a02.png').convert('RGB'); T=F.crop((0,472,800,600))
o=(-112,472)   # art x 112 at film x 0
def m(p,box=None,n=1): return [(s,x+112,y-472) for s,x,y in find(F,p,box,n)]
Y=(0,0,0,255)
