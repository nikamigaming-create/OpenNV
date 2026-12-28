"""Writes the names on the map anew, without baking anything again. Runs in Blender."""
import os, sys, numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.getcwd())
import words
d = dict(np.load('out/map.npz', allow_pickle=False)); (d['label plate|v'], d['label plate|t']), (d['label text|v'], d['label text|t']) = words.labels(d['land|v'][:, :3] / 70)
np.savez('out/map.npz', **d); print('names', len(d['label text|v']), 'points')
