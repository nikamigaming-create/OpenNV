"""preview.py <person> <step> [clay|skin] [views...]: the sculpture itself, before anything is baked."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import importlib, studio
A = sys.argv[sys.argv.index('--') + 1:]
who, step, how = A[0], float(A[1]), A[2] if len(A) > 2 else 'clay'
size = int(A[3]) if len(A) > 3 else 420
fresh()
person = importlib.import_module('people.' + who).person
studio.show_sculpt(person, step, how, size)
