"""Which of the game's own functions another mod has redirected, seen from outside by reading only.

keep() saves the running game's code for a run without that mod. compare() reads it again with the mod and lists every changed place
and the module the new jump, call or pointer ends in. The mod's own code is not read, and the saved code stays on this PC.
"""
from bisect import bisect_right
import collections
import ctypes
import json
from pathlib import Path
import struct

HOPS = 4


class Game:
    def __init__(self, pid):
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        self.kernel.OpenProcess.restype = ctypes.c_void_p
        self.process = ctypes.c_void_p(self.kernel.OpenProcess(0x410, False, pid))
        if not self.process.value:
            raise ctypes.WinError(ctypes.get_last_error())
        self.modules = self._modules()
        self.bases = [base for base, _, _ in self.modules]

    def close(self):
        self.kernel.CloseHandle(self.process)

    def read(self, address, size):
        data = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        self.kernel.ReadProcessMemory(self.process, ctypes.c_void_p(address), data, ctypes.c_size_t(size), ctypes.byref(got))
        return data.raw[:got.value]

    def _modules(self):
        class Info(ctypes.Structure):
            _fields_ = [('base', ctypes.c_void_p), ('size', ctypes.c_uint32), ('entry', ctypes.c_void_p)]
        tools = ctypes.WinDLL('psapi', use_last_error=True)
        handles, needed = (ctypes.c_void_p * 1024)(), ctypes.c_uint32()
        if not tools.EnumProcessModulesEx(self.process, handles, ctypes.sizeof(handles), ctypes.byref(needed), 1):
            raise ctypes.WinError(ctypes.get_last_error())
        found = []
        for handle in handles[:needed.value // ctypes.sizeof(ctypes.c_void_p)]:
            info, name = Info(), ctypes.create_unicode_buffer(1024)
            tools.GetModuleInformation(self.process, ctypes.c_void_p(handle), ctypes.byref(info), ctypes.sizeof(info))
            tools.GetModuleBaseNameW(self.process, ctypes.c_void_p(handle), name, 1024)
            found.append((info.base, info.size, name.value))
        return sorted(found)

    def owner(self, address):
        at = bisect_right(self.bases, address) - 1
        if at >= 0 and address < self.modules[at][0] + self.modules[at][1]:
            return self.modules[at][2]
        return None

    def ends_in(self, address):
        """Follow plain jumps through loose memory until a module owns the address."""
        for _ in range(HOPS):
            name = self.owner(address)
            if name:
                return name
            code = self.read(address, 6)
            if code[:1] == b'\xe9' and len(code) >= 5:
                address = address + 5 + struct.unpack('<i', code[1:5])[0] & 0xFFFFFFFF
            elif code[:2] == b'\xff\x25' and len(code) == 6:
                address, = struct.unpack('<I', self.read(struct.unpack('<I', code[2:])[0], 4).ljust(4, b'\0'))
            else:
                break
        return 'loose memory'

    def sections(self):
        base = next(base for base, _, name in self.modules if name.lower() == 'falloutnv.exe')
        head = self.read(base, 4096)
        start, = struct.unpack_from('<I', head, 0x3C)
        count, = struct.unpack_from('<H', head, start + 6)
        table = start + 24 + struct.unpack_from('<H', head, start + 20)[0]
        for place in range(table, table + 40 * count, 40):
            name = head[place:place + 8].rstrip(b'\0').decode('ascii', 'replace')
            size, offset = struct.unpack_from('<II', head, place + 8)
            if name in ('.text', '.rdata'):
                yield name, base + offset, self.read(base + offset, size)


def keep(pid, target):
    game, target = Game(pid), Path(target)
    try:
        target.mkdir(parents=True, exist_ok=True)
        for name, base, data in game.sections():
            (target / f'{name[1:]}-{base:08X}.bin').write_bytes(data)
        (target / 'modules.json').write_text(json.dumps(game.modules))
    finally:
        game.close()


def changes(before, now, gap=4):
    """Runs of changed bytes. Bytes closer than gap belong to one change."""
    start = last = None
    for block in range(0, min(len(before), len(now)), 4096):
        if before[block:block + 4096] == now[block:block + 4096]:
            continue
        for at in range(block, min(block + 4096, len(before), len(now))):
            if before[at] != now[at]:
                if start is not None and at - last > gap:
                    yield start, last + 1
                    start = None
                start = at if start is None else start
                last = at
    if start is not None:
        yield start, last + 1


def target_of(data, base, start, end):
    """The address a changed jump or call goes to, or a changed absolute pointer, else nothing."""
    for at in range(max(0, start - 4), start + 1):
        if data[at] in (0xE8, 0xE9) and at + 5 >= end and at + 5 <= len(data):
            return ('call' if data[at] == 0xE8 else 'jump'), base + at + 5 + struct.unpack_from('<i', data, at + 1)[0] & 0xFFFFFFFF
    return None


def compare(pid, source):
    game, rows = Game(pid), []
    try:
        for name, base, now in game.sections():
            before = (Path(source) / f'{name[1:]}-{base:08X}.bin').read_bytes()
            for start, end in changes(before, now):
                if name == '.rdata':
                    for at in range(start & ~3, end, 4):
                        rows.append((base + at, 'pointer', game.ends_in(struct.unpack_from('<I', now, at)[0])))
                    continue
                found = target_of(now, base, start, end)
                rows.append((base + start, found[0], game.ends_in(found[1])) if found else (base + start, f'{end - start} bytes', 'FalloutNV.exe'))
    finally:
        game.close()
    return rows


def report(rows):
    return collections.Counter((kind if kind in ('call', 'jump', 'pointer') else 'bytes', owner) for _, kind, owner in rows).most_common()
