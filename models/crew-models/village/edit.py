"""edit(file, rows): replaces text that stands exactly once, and waits while somebody else reads the file."""
import time
D = 'D:/code/OpenNV/runtime/src/Campaigns/Classic/Films/'
def edit(name, rows):
    s = open(D + name, encoding='utf-8').read()
    for a, b in rows:
        assert s.count(a) == 1, (name, s.count(a), a[:100])
        s = s.replace(a, b)
    for _ in range(60):
        try:
            with open(D + name, 'r+', encoding='utf-8', newline='') as f: f.seek(0); f.write(s); f.truncate()
            return
        except OSError: time.sleep(2)
    raise OSError(name)
