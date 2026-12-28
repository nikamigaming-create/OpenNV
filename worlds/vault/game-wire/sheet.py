"""sheet.py <story> [every]: the pictures of a story on one sheet, with their seconds. The pictures are gone afterwards."""
import sys, cv2, numpy as np
from room import SHOTS
story, every = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 3; tiles, across = [], 5
for file in sorted(SHOTS.glob(f'{story}-[0-9]*.png')):
    picture = cv2.imread(str(file)); small = cv2.resize(picture, (480, 270), interpolation=cv2.INTER_AREA) if picture is not None else np.zeros((270, 480, 3), 'u1')
    cv2.putText(small, f'{int(file.stem.split("-")[-1]) * every:.0f}', (8, 22), 0, .7, (80, 255, 255), 2); tiles.append(small); file.unlink()
tiles += [np.zeros((270, 480, 3), 'u1')] * (-len(tiles) % across)
cv2.imwrite(str(SHOTS / f'{story}.jpg'), np.vstack([np.hstack(tiles[k:k + across]) for k in range(0, len(tiles), across)]))
