"""The film props' tool kit, with its scratch and pictures kept in this folder."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'film-models'))
import kit

kit.WORK = os.path.join(HERE, 'work')
kit.PICTURES = os.path.join(HERE, 'out')

_engine = kit.engine


def _modest(samples=1):
    """Others work on this machine too."""
    scene = _engine(samples)
    scene.render.threads = 4
    return scene


kit.engine = _modest
