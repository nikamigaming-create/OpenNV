"""tryout.py <person>...: runs a person's own code on a coarse skin, to find mistakes before the long work."""
import sys; sys.path.insert(0, 'D:/code/OpenNV/local/heads')
from kit import *
import importlib, traceback
for n in sys.argv[sys.argv.index('--') + 1:]:
    fresh()
    try: w = importlib.import_module('people.' + n).person; s = w.sculpt(.34); w.show_parts('skin', s); print('FINE', n)
    except Exception: print('BROKEN', n); traceback.print_exc(limit=-3)
