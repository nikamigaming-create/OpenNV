"""The film from beginning to end: which piece of which test film, and how many beats of the music it lasts."""
from dataclasses import dataclass

BEAT = 60 / 168
ROOM = 'room'                               # the empty room, with the camera going slowly closer


@dataclass
class Piece:
    name: str
    film: str
    begins: float                           # seconds in the test film
    beats: int
    clock: float = 0                        # what the plugin's clock said when the test film began
    at: float = 0                           # seconds in the finished film

    @property
    def lasts(self):
        return self.beats * BEAT


STORY = [
    Piece('opening', ROOM, 39.8, 16),
    Piece('agnes', 'behind', .35, 20, 101667.43),
    Piece('deacon', 'cold', .45, 20, 101682.46),
    Piece('wick', 'steam', .35, 20, 101697.55),
    Piece('pleasant', 'shot', .40, 20, 101712.77),
    Piece('fight', 'fight', 0, 108, 101581.92),
    Piece('hotwater', 'hotwater', 4.15, 24, 101792.93),
    Piece('claim', 'claim', 4.33, 24, 101821.21),
    Piece('childhood', 'childhood', 4.15, 20, 101849.25),
    Piece('goodbye', ROOM, 40.2, 24),
]

for before, piece in zip(STORY, STORY[1:]):
    piece.at = before.at + before.lasts
PIECES = {piece.name: piece for piece in STORY}
WHOLE = STORY[-1].at + STORY[-1].lasts


def moment(name, seconds):
    """Where a second of a test film lies in the finished film."""
    return PIECES[name].at + seconds - PIECES[name].begins


STAMPED = 31.79                             # the Verdict comes down, in seconds of the test film
BEATEN = 26.63
