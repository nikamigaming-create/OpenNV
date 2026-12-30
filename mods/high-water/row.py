"""Separate Rooms, the first quest of Florida. Two sisters have not spoken since the flood, because each of them rang the hotel first. The
night clerk in Miami has it in his book: they rang in the same minute, and each took a room for the other. talk.py has the words, and
says with which of them a stage begins.
"""
import doors
import swampland
from kit.building import Build
from kit.models import write
from kit.records import OWN, P, field, record
from kit.scripts import CAPS, script
from talk import ROW

PAGE, REWARD = OWN | 0x2628, 250
QUEST_THING, ENDS = 0x400, 1
ARDITH, NELL = swampland.ARDITH_AT, swampland.NELL_AT
GOALS = ((10, "Take Nell's airboat to Miami and ask the night clerk who rang first.", doors.INSIDE), (20, 'Show Ardith the page from the guest book.', ARDITH), (30, 'Tell Nell what Ardith said.', NELL))
# What happens at each stage, and whether the quest ends with it.
STAGES = ((10, 0, (('SetObjectiveDisplayed', ROW, 10, 1), ('ForceActiveQuest', ROW))),
          (20, 0, (('AddItem', PAGE, 1), ('SetObjectiveCompleted', ROW, 10, 1), ('SetObjectiveDisplayed', ROW, 20, 1))),
          (30, 0, (('RemoveItem', PAGE, 1), ('SetObjectiveCompleted', ROW, 20, 1), ('SetObjectiveDisplayed', ROW, 30, 1))),
          (40, ENDS, (('SetObjectiveCompleted', ROW, 30, 1), ('AddItem', CAPS, REWARD))))


def quest():
    said = field('EDID', 'HWRow') + field('FULL', 'Separate Rooms') + field('DATA', P('<BB2xf', 1, 55, 0))
    for stage, ends, calls in STAGES: said += field('INDX', P('<H', stage)) + field('QSDT', bytes((ends,))) + script(*calls)
    for goal, words, who in GOALS: said += field('QOBJ', P('<I', goal)) + field('NNAM', words) + field('QSTA', P('<II', who, 0))
    return record('QUST', ROW, said)


def page(out):
    """A leaf torn out of the guest book, with two entries in two hands."""
    b = Build(201)
    b.box('bone', (-.11, -.15, 0), (.11, .15, .004), .001)
    for y in (.11, .06, .035, -.01, -.035, -.08): b.box('rubber', (-.09, y, .004), (b.chance.uniform(.02, .09), y + .003, .0044), .0001)
    b.solid_box((-.11, -.15, 0), (.11, .15, .02))
    write(out, 'HW', 'GuestPage', b)
    return record('MISC', PAGE, field('EDID', 'HWGuestPage') + field('OBND', P('<6h', -8, -11, 0, 8, 11, 2)) + field('FULL', 'Page from the Guest Book') + field('MODL', 'HighWater\\GuestPage.nif')
                  + field('ICON', 'Interface\\Icons\\PipboyImages\\Items\\items_note.dds') + field('DATA', P('<if', 0, 0.)), QUEST_THING)
