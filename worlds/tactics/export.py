"""Reads the documents of the shared export. ``docs/shared-content.md`` says what they hold."""
import json
import re
from functools import lru_cache

import numpy as np

from .. import home

FOLDER = home.HOME / 'exports/fallout-tactics'
NUMBERS = {'float32': '<f4', 'int32': '<i4', 'uint32': '<u4', 'int16': '<i2', 'uint16': '<u2', 'uint8': 'u1'}


class Document:
    """One document with the lists that it keeps in files of their own."""

    def __init__(self, name):
        self.folder = FOLDER
        self.said = json.loads((FOLDER / f'{name}.json').read_text(encoding='utf8'))

    def __getitem__(self, name): return self.said[name]

    def array(self, row):
        """A list as rows of numbers, or nothing where there is none."""
        if row is None: return None
        number, wide = re.fullmatch(r'([a-z]+\d+)(?:x(\d+))?', row['Type']).groups()
        wide = int(wide or 1)
        numbers = np.fromfile(FOLDER / row['File'], NUMBERS[number], row['Count'] * wide, offset=row['Offset'])
        if len(numbers) != row['Count'] * wide: raise ValueError(f"{row['File']} ends too early")
        return numbers.reshape(-1, wide) if wide > 1 else numbers


@lru_cache(None)
def document(name): return Document(name)
