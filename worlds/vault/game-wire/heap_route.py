"""Check the two public xNVSE FormHeap entry points inside the private Win32 observer."""
import json
from pathlib import Path
import re
import struct


def module_at(modules, address):
    owners = [m['name'].casefold() for m in modules if m['base'] <= address < m['base'] + m['size']]
    return owners[0] if len(owners) == 1 else None


def destination(modules, address, code):
    """Only a direct transfer to an identified image can establish a redirect."""
    if len(code) != 5:
        raise ValueError('Incomplete FormHeap entry')
    if code[0] != 0xe9:
        return None
    offset, = struct.unpack_from('<i', code, 1)
    return module_at(modules, (address + 5 + offset) & 0xffffffff) or 'unresolved jump'


def route(modules, entry, read):
    """Check a direct branch at the SDK wrapper or one of its direct game callees."""
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    engine.detail = True
    entry_code = read(entry, 48)
    jump = destination(modules, entry, entry_code[:5])
    if jump:
        return [jump]
    routes = []
    for instruction in engine.disasm(entry_code, entry):
        if instruction.mnemonic in ('ret', 'int3', 'jmp'):
            break
        if instruction.mnemonic != 'call' or instruction.operands[0].type != CS_OP_IMM:
            continue
        target = instruction.operands[0].imm & 0xffffffff
        owner = module_at(modules, target)
        if owner == 'falloutnv.exe':
            owner = destination(modules, target, read(target, 5))
        if owner:
            routes.append(owner)
    return routes


def inspect(observer, session, modules, game):
    """Only the public wrappers and their first game hop. Never read plugin code or heap data."""
    if session['mode'] != 'observe' or not any(
            m.get('path') and Path(m['path']) == game / 'FalloutNV.exe' for m in modules):
        raise RuntimeError('Expected the observed private game')
    adapter = Path(__file__).resolve().parents[1] / 'smooth-land/form_heap.hpp'
    entries = re.findall(r'constexpr uintptr_t (Allocate|Free) = (0x[0-9A-Fa-f]+);', adapter.read_text())
    if [key for key, value in entries] != ['Allocate', 'Free']:
        raise ValueError('Missing public heap adapter')
    def read_game(address, size):
        if (size not in (5, 48) or module_at(modules, address) != 'falloutnv.exe' or
                module_at(modules, address + size - 1) != 'falloutnv.exe'):
            raise ValueError('Expected the x86 game image')
        reply = observer.ask('tools/call', dict(name='process_read',
                             arguments=dict(session_id=session['session_id'], addr=hex(address), size=size)))
        if reply.get('isError'):
            raise RuntimeError('Observer could not read the public heap entry')
        read = json.loads(reply['content'][0]['text'])
        if read.get('error') or read['va'] != address or read['bytes_read'] != size or len(read['bytes']) != size:
            raise RuntimeError('Short read at the public heap entry')
        return bytes(read['bytes'])
    return {name: route(modules, int(text, 16), read_game) for name, text in entries}
