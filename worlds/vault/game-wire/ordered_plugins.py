"""Honor the profile's plugin order without re-dating installed files or hard links."""
from pathlib import Path
import hashlib
import os
import shutil
import struct


FOLDER = 'OpenNV Plugin Order'


def corrected(stamps):
    """Fewest copies with two seconds of separation between file times."""
    # Keep a longest subsequence with room to fit any intervening plugins.
    selected = []
    for i, t in enumerate(stamps):
        prior = [selected[j] for j in range(i) if t - stamps[j] >= (i-j)*2]
        selected.append(max(prior, key=len, default=[]) + [i])
    keep = set(max(selected, key=len, default=[]))
    if not keep:
        return {}
    fixed = {}
    first = min(keep)
    previous = stamps[first] - (first+1)*2
    for i, t in enumerate(stamps):
        if i not in keep:
            t = fixed[i] = previous + 2
        if t < previous + 2:
            raise ValueError('Impossible timestamp order')
        previous = t
    return fixed


def plan(files):
    regular, master_times = [], []
    for file in files:
        with file.open('rb') as stream:
            prefix = stream.read(12)
        if len(prefix) != 12 or prefix[:4] != b'TES4':
            raise ValueError(f'Unexpected plugin header for {file.name}')
        if struct.unpack_from('<I', prefix, 8)[0] & 1:
            if regular:
                raise ValueError('A master follows an ordinary plugin')
            master_times.append(int(file.stat().st_mtime))
        elif file.suffix.casefold() == '.esp':
            regular.append(file)
        else:
            raise ValueError(f'Unexpected non-master {file.name}')
    if any(a >= b for a, b in zip(master_times, master_times[1:])):
        raise ValueError('Inconsistent order among master files')
    changes = corrected([int(file.stat().st_mtime) for file in regular])
    return {regular[i]: t for i, t in changes.items()}


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').digest()


def stage(profile, layers, destination):
    """Install the few out-of-sequence optional ESPs in an isolated winning layer."""
    order = (profile / 'plugins.txt').read_text(encoding='utf-8-sig').splitlines()
    files = []
    seen = set()
    for name in order:
        if not name or name.startswith('#'):
            continue
        if name.casefold() in seen or Path(name).name != name or Path(name).suffix.lower() not in ('.esm', '.esp'):
            raise ValueError('Unexpected plugin order')
        seen.add(name.casefold())
        path = next((layer / name for layer in layers if (layer / name).is_file()), None)
        if not path:
            raise FileNotFoundError(name)
        files.append(path)
    fixes = plan(files)
    if not fixes and not destination.exists():
        return False
    if destination.resolve() != destination:
        raise RuntimeError('Expected a separate plugin order directory')
    if not destination.exists():
        destination.mkdir()
        for original, seconds in fixes.items():
            target = destination / original.name
            with original.open('rb') as src, target.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            if target.samefile(original) or target.stat().st_nlink != 1:
                raise RuntimeError('Refusing to re-date a linked file')
            os.utime(target, (seconds, seconds))
    if {p.name.casefold() for p in destination.iterdir()} != {p.name.casefold() for p in fixes}:
        raise RuntimeError('Plugin order overlay changed')
    for original, seconds in fixes.items():
        target = destination / original.name
        if (target.resolve() != target or target.samefile(original) or int(target.stat().st_mtime) != seconds
                or digest(target) != digest(original)):
            raise RuntimeError(f'Wrong ordered copy of {target.name}')
    print('Plugin order synchronized with', len(fixes), 'independent copies', flush=True)
    return bool(fixes)
