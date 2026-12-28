"""go.py <model> [final] [renders views]: runs one model script with this folder on the path."""
import os, sys, runpy
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
a = sys.argv.index('--'); name = sys.argv[a + 1]; del sys.argv[a + 1]
runpy.run_path(os.path.join(here, name + '.py'), run_name='__main__')
