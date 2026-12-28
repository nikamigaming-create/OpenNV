import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutant import *
import mutant
print(open(REF + '/smskel.json').read()[:10])
