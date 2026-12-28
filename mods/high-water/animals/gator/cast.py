import sys
from pathlib import Path
at = sys.argv.index('--') + 1
sys.argv[at:] = ['gator', str(Path(sys.argv[at]).parent), *sys.argv[at + 1:]]
__file__ = str(Path(__file__).parents[1] / 'cast.py')
exec(compile(Path(__file__).read_text(), __file__, 'exec'))
