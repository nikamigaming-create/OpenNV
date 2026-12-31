"""Probe the two Windows D3D9 device paths on an isolated non-input desktop."""
from pathlib import Path
import sys
import tempfile

from measure import HERE, LOCAL


def main():
    sys.path.insert(0, str(LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'))
    import flat_desktop as booth
    probe = HERE.parents[2] / 'local/flat-capture/build/test_adapter.exe'
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix='opennv-adapter-') as folder:
        booth.qa = Path(folder)
        result = booth.launch([probe.resolve(strict=True)], True)
        print((booth.qa / 'desktop-test.log').read_text(errors='replace'))
        return result


if __name__ == '__main__':
    sys.exit(main())
