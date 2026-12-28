"""sight.py <process number> <picture>: what one running New Vegas shows."""
import sys; sys.path.insert(0, 'D:/code/ttwvr-seated-controls/tests')
import flat_game as flat
flat.FAMILY.add(int(sys.argv[1])); print(flat.windows(), flat.picture(sys.argv[2]))
