"""Rays against many triangles, by a small library that is built here when it is needed."""
import ctypes
import subprocess
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).with_name('rays.cpp')
FINDER = 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe'
FAR = 1e6
NOBODY = -9                                     # no thing at all: -1 is the ground, -2 the water

# What a triangle is. One can be several of these.
BOTH, GLASS, LEAF, SOLID, GROUND, WATER = 1, 2, 4, 8, 16, 32
# BOTH: drawn from both sides. GLASS: one sees through it. LEAF: a picture with holes in it. SOLID: not drawn, but one bumps into it.
SEE_THROUGH = GLASS | LEAF | WATER


def library(folder):
    """Builds the library into ``folder`` if it is missing or old."""
    made = folder / 'rays.dll'
    if made.exists() and made.stat().st_mtime > SOURCE.stat().st_mtime:
        return made
    folder.mkdir(parents=True, exist_ok=True)
    where = subprocess.run([FINDER, '-latest', '-products', '*', '-property', 'installationPath'], capture_output=True, text=True, check=True).stdout.strip()
    lines = f'@call "{where}\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n@cl /nologo /std:c++17 /EHsc /W4 /O2 /MT /LD "{SOURCE}" /Fo:rays.obj /Fe:rays.dll\n'
    (folder / 'rays.cmd').write_text(lines)
    said = subprocess.run(['cmd', '/c', str(folder.resolve() / 'rays.cmd')], cwd=folder, capture_output=True, text=True)
    if said.returncode:
        raise SystemExit(said.stdout + said.stderr)
    return made


class Rays:
    def __init__(self, folder, corners, things, kinds):
        """``corners``: three points for each triangle. ``things``: whose it is. ``kinds``: its marks."""
        self.corners = np.ascontiguousarray(corners, np.float32)
        self.things = np.ascontiguousarray(things, np.int32)
        self.kinds = np.ascontiguousarray(kinds, np.uint8)
        if self.corners.shape[1:] != (3, 3):
            raise ValueError('Each triangle needs three XYZ vertices')
        count = len(self.corners)
        if self.things.shape != (count,) or self.kinds.shape != (count,):
            raise ValueError('Each triangle needs one owner and one set of marks')
        self.dll = ctypes.CDLL(str(library(folder).resolve()))
        self.dll.rays_scene.restype = ctypes.c_void_p
        self.dll.rays_forget.argtypes = [ctypes.c_void_p]
        self.held = ctypes.c_void_p(self.dll.rays_scene(_at(self.corners), _at(self.things), _at(self.kinds), len(self.corners)))

    def __del__(self):
        if hasattr(self, 'held'):
            self.dll.rays_forget(self.held)

    def cast(self, start, way, far=FAR, without=NOBODY, wanted=0, passed=SOLID, drawn=False):
        """How far each ray goes, the triangle it ends at (-1: none) and whether it met its back.

        ``way`` has the length 1. ``without``: a thing the ray goes through. ``wanted`` and ``passed``: marks of triangles that alone count, and that never do.
        ``drawn``: only sides that the game draws.
        """
        # Native code reads three floats per ray. A single XYZ pair is one row.
        start, way = np.broadcast_arrays(_vectors(start), _vectors(way))
        start, way = np.ascontiguousarray(start), np.ascontiguousarray(way)
        count = len(start)
        far = np.ascontiguousarray(np.broadcast_to(np.float32(far), count))
        without = np.ascontiguousarray(np.broadcast_to(np.int32(without), count))
        reach, number, back = np.empty(count, np.float32), np.empty(count, np.int32), np.empty(count, np.uint8)
        rules = [ctypes.c_int(int(value)) for value in (count, wanted, passed, BOTH, drawn)]
        self.dll.rays_cast(self.held, _at(start), _at(way), _at(far), _at(without), *rules, _at(reach), _at(number), _at(back))
        return reach, number, back.astype(bool)

    def whose(self, number):
        """The thing that each triangle belongs to: -1 for the ground, -2 for the water, NOBODY where there is no triangle."""
        return np.where(number >= 0, self.things[number], NOBODY)

    def marks(self, number):
        return np.where(number >= 0, self.kinds[number], 0)

    def normal(self, number):
        """The way the front of each triangle looks."""
        a, b, c = np.moveaxis(self.corners[number].astype(float), 1, 0)
        across = np.cross(b - a, c - a)
        return across / np.maximum(np.linalg.norm(across, axis=1), 1e-9)[:, None]


def _vectors(values):
    rows = np.atleast_2d(np.asarray(values, np.float32))
    if rows.shape[1:] != (3,):
        raise ValueError('Expected one XYZ vector or a row of three coordinates per ray')
    return rows


def _at(array):
    return array.ctypes.data_as(ctypes.c_void_p)


def sphere(count):
    """``count`` ways, evenly over the whole sphere."""
    k = np.arange(count) + .5
    high = 1 - 2 * k / count
    turn = np.pi * (1 + 5 ** .5) * k
    flat = np.sqrt(1 - high * high)
    return np.c_[flat * np.cos(turn), flat * np.sin(turn), high]
