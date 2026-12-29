"""Fallout Tactics in New Vegas: its missions as places of one land, flat, with New Vegas alone.

Everything is read from the export that ``tools/OpenNV.SharedContent`` makes of the player's own Fallout Tactics, and
is built on the player's PC. Records, models and walking paths are written by High Water's kit, whose squad this land
is going to use too.
"""
import sys

from ..home import ROOT

HIGH_WATER = ROOT / 'mods/high-water'
if str(HIGH_WATER) not in sys.path: sys.path.insert(0, str(HIGH_WATER))
