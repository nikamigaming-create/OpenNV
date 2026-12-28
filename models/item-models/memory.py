"""memory.py [gigabytes] [minutes]: waits until that much memory is free; exit 1 when it never is."""
import ctypes, sys, time
class S(ctypes.Structure):
    _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ('all', 'free', 'a', 'b', 'c', 'd', 'e')]
def free():
    s = S(); s.n = ctypes.sizeof(S); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)); return s.free / 2 ** 30
need, until, good = float(sys.argv[1]) if len(sys.argv) > 1 else 2.5, time.time() + 60 * float(sys.argv[2] if len(sys.argv) > 2 else 90), 0
while time.time() < until:
    good = good + 1 if free() > need else 0
    if good >= 2: print('free %.1f GB' % free()); sys.exit(0)
    time.sleep(8)
print('never enough memory: %.1f GB' % free()); sys.exit(1)
