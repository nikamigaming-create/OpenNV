"""The first scene of Fallout 1: the Overseer sends somebody out of Vault 13, kindly, and the door says the rest.

He speaks as a man who has practised it. Nobody is meant to doubt him until the door is shut.
"""
from .scene import Actor, Cue, Line, Place, Roll, Shot, Voice

NAME, LAND = 'SendOut', 'FCFallout1.esp'

VOICES = {
    'overseer': Voice('A man of about seventy with a broad chest and a deep, slightly hoarse voice. Neutral American accent, slow. Warm and fatherly, tired, '
                      'choosing every word with care, as if he had practised this in front of a mirror. Close microphone, no music.'),
    'clerk': Voice('A polite young woman of twenty five, an office clerk. Light voice, American, a little nervous, eager to please. Close microphone, no music.', 'FemaleAdult01Default'),
}

LINES = {
    'early': Line('overseer', "You're early. I was still looking for a nice way to say it."),
    'chip': Line('overseer', "The water chip has failed. It's the size of a deck of cards, and nine hundred people drink out of it."),
    'vote': Line('overseer', "Somebody has to go outside and find another. We took a vote. I am sorry you weren't there."),
    'cup': Line('overseer', "There is a cup on the hook by the door. That one is yours. Nobody drinks from it until you are home."),
    'chair': Line('overseer', "I would go with you. But somebody has to mind the chair.", gesture=0x89444),
    'back': Line('overseer', "When you come back, there is something I should tell you.", cut=.72),
    'shut': Line('clerk', "It's shut, sir. They can't hear us.", steel=True),
    'showers': Line('overseer', "Good. Somebody turn the showers back on.", steel=True),
}

# His own place in the room, at the consoles with his back to it. Turns are degrees round him, 0 before his face.
ROOM = Place(
    cell=0x57e000, middle=(1863.8, 1621.6, 6.), facing=30., stand=(0, 108),
    actors=(Actor('overseer', 0x3001f8, (0, 0), 0, motion=0x70841),),
    shots=(
        Shot(5.2, (171, 330, 74), (176, 215, 88), look=(96, 100), wide=(48, 42)),              # up to his back, low, as one walks up to a desk
        Shot(8.0, (16, 84, 112), (8, 62, 113), look=(110, 111), wide=(40, 36)),
        Shot(6.8, (-52, 118, 104), (-42, 104, 106), look=(102, 104), wide=(46, 44)),
        Shot(8.0, (5, 60, 112), (3, 52, 112), look=(111, 111), wide=(35, 32)),
    ),
    cues=(Cue(1.6, 'early'), Cue(5.7, 'chip'), Cue(13.5, 'vote'), Cue(20.4, 'cup')),
)

# Before the great door, in the cave. Turns are degrees round the middle of the doorway, 0 straight out of the vault.
DOOR = Place(
    cell=0x574000, middle=(110., 2416.4, 0.), facing=150., stand=(0, 235),
    actors=(Actor('overseer', 0x3001f8, (180, 62), 0, motion=0x70841, turns=10.2),              # he does not wait for it to shut
            Actor('clerk', 0x3001da, (214, 150), 0)),
    shots=(
        Shot(4.9, (-24, 250, 96), (-16, 205, 100), look=(100, 104), wide=(46, 42)),
        Shot(3.4, (8, 104, 108), (6, 96, 108), look=(108, 108), wide=(36, 34)),
        Shot(1.6, (0, 300, 78), (0, 315, 80), look=(104, 104), wide=(52, 52)),                 # he gets smaller. The wheel does not
        Shot(1.3, (62, 150, 60), (58, 150, 60), look=(96, 96), wide=(50, 50)),
        Shot(2.3, (0, 350, 80), (0, 365, 82), look=(104, 104), wide=(50, 50)),
        Shot(15.3, (0, 235, 117), (0, 235, 117), look=(112, 112), wide=(62, 75)),              # one's own eyes again, before a wall of steel
    ),
    cues=(Cue(1.0, 'chair'), Cue(5.3, 'back'), Cue(21.2, 'shut'), Cue(24.3, 'showers')),
    sounds=((0., 0x171c7d), (27.9, 0x171c7d)),                                                 # the wind of the cave has the last word
    roll=Roll(0x574101, start=4.7, begins=2.5, rolls=5.2, far=193.5, middle=(103., 0., 115.5), before=26., pushes=(9.5, 4.5), sound=0x3066c),
)
PLACES = ROOM, DOOR
