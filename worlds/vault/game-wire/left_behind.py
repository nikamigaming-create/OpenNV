"""Clears up after runs that were ended from outside, as when the player starts the game. Those could not do it themselves."""
import ctypes
import os

NOTE = 'run.txt'
MAY_WAIT, ENDED = 0x100000, 0


def sign(root):
    """Writes down whose folder this is."""
    (root / NOTE).write_text(str(os.getpid()))


def alive(number):
    kernel = ctypes.WinDLL('kernel32')
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.OpenProcess(MAY_WAIT, False, number))
    if not handle:
        return False
    try:
        return kernel.WaitForSingleObject(handle, 0) != ENDED
    finally:
        kernel.CloseHandle(handle)


def sweep(folder, unlink, clean):
    """Removes each folder whose run has ended. First every link in it goes, wherever it is: some lead to the player's own files.
    A folder nobody signed stays: it may be somebody's."""
    for root in folder.glob('private-wire-*'):
        note = root / NOTE
        if note.is_file() and not alive(int(note.read_text())):
            unlink(root)
            clean(root)
