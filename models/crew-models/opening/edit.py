"""Small careful edits: every change must match once, and a file that a build holds is waited for."""
import re, time
D = 'D:/code/OpenNV/runtime/src/Campaigns/Classic/Films/'
rd = lambda n: open(D + n, encoding='utf-8').read()
def wr(n, s):
    for _ in range(60):
        try: open(D + n, 'w', encoding='utf-8', newline='').write(s); return
        except OSError: time.sleep(2)
    raise SystemExit('held: ' + n)
def sub(s, a, b):
    assert s.count(a) == 1, (s.count(a), a[:110]); return s.replace(a, b)
