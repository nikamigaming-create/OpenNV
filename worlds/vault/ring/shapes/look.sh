#!/bin/bash
# look.sh <baby|cabinet|hatch|parcels|room|serum|stamp>: builds the model and puts its pictures side by side in obj/<name>.jpg.
cd D:/code/OpenNV/local/ring/shapes || exit 1
bash /d/code/OpenNV/local/bench/blender.sh -b -t 6 -P $1.py 2>&1 | grep -E "Error|error|line|triangles"
python - $1 <<'P'
import sys, cv2, numpy as np
from pathlib import Path
name, folder = sys.argv[1], Path('../obj'); files = sorted(folder.glob(f'{name}-*.png'))
cv2.imwrite(str(folder / f'{name}.jpg'), np.hstack([cv2.imread(str(file)) for file in files])); [file.unlink() for file in files]
P
