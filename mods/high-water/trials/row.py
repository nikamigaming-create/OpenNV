"""Plays Separate Rooms from its first question to its last answer, by the rows of the talk and through the doors, and then lets the squad speak.

python row.py        while hold.py holds the game
"""
import sys
import time
from pathlib import Path

import lines
from game import SCRATCH, said
from wild import UNIT, Wild

ARDITH, NELL, CLERK, PAGE, QUEST = '001436', '001437', '002610', '002628', '002627'
BOAT, RAFT, DESK, OUT = '002604', '002605', '002606', '002607'
SQUAD, BANTER = ('001B10', '001B11', '001B12'), '002629'
ANSWERS = 'DialogMenu/NOGLOW_BRANCH/DM_TopicList'
DECK, DOCK, ROOF, LANDING = (-63., 23.6, 1.6), (-62.6, 13., .5), (-26.6, 39.55, 1.6), (-6.6, 22.5, .5)


class Row(Wild):
    def seen(self, name): said(name, self.game.picture(SCRATCH / f'look/row-{name}.jpg'))
    def stand(self, at): self.do('player.SetPosEx {} {} {}'.format(*(v * UNIT for v in at)))

    def goals(self):
        """What the game itself says about the quest."""
        ask = lambda what, more='': self.game.answer(self.find(QUEST) + f'SetFunctionValue ({what} rIt{more})', 'ref rIt')
        page = self.game.answer(self.find(PAGE) + 'SetFunctionValue (player.GetItemCount rIt)', 'ref rIt')
        return {'stage': ask('GetStage'), 'shown': [n for n in (10, 20, 30) if float(ask('GetObjectiveDisplayed', f' {n}')) > 0], 'ticked': [n for n in (10, 20, 30) if float(ask('GetObjectiveCompleted', f' {n}')) > 0],
                'over': ask('GetQuestCompleted'), 'pages': page, 'caps': self.game.answer('let rIt := GetFormFromMod "FalloutNV.esm" "00000F"\nSetFunctionValue (player.GetItemCount rIt)', 'ref rIt')}

    def answers(self):
        """The rows of the talk that are open: words and tile."""
        tiles = [f'{ANSWERS}/*:{n}' for n in range(8)]
        return {words: tile for tile in tiles if len((words := self.game.answer(f'SetFunctionValue (GetUIString "{tile}/string")')).strip(' 0.')) > 2 and not words.startswith(('does not', 'did not', 'no answer'))}

    def asks(self, name, form, words):
        """Speaks to somebody and picks the row that has the words."""
        self.do(self.find(form) + 'rIt.Activate player 1')
        rows = {}
        self.game.until(lambda: rows.update(self.answers()) or any(words in row for row in rows), 14)
        self.seen(f'{name}-asked')
        found = [tile for row, tile in rows.items() if words in row]
        said(f'{name} can be asked', list(rows))
        if not found: raise ValueError(f'{name} has no row with "{words}"')
        self.game.run(f'ClickMenuButton "{found[0]}"')
        time.sleep(4)
        self.seen(f'{name}-answers')
        time.sleep(11)                                     # the longest answer is over
        self.game.run('CloseAllMenus')
        time.sleep(1.2)
        said(f'after {name}', self.goals())

    def through(self, door):
        self.do(self.find(door) + 'rIt.Activate player 1')
        time.sleep(1)
        self.game.until(lambda: self.game.state().get('loading') == '0' and self.game.alive(), 25)
        time.sleep(1.5)

    def squad(self):
        self.do('SetNumericINISetting "bGeneralSubtitles:GamePlay" 1')
        for n, form in enumerate(SQUAD):
            self.do(self.find(form) + 'let rIt := player.PlaceAtMe rIt 1 120 0\nplayer.AuxVarSetRef "*HWTried" rIt')
            time.sleep(2)
            self.do(f'let rIt := player.AuxVarGetRef "*HWTried"\nrIt.SetRestrained 1\n' + self.find(BANTER, 'rMod') + f'let rTo := ListGetNthForm rMod {n}\nrIt.Say rTo')
            time.sleep(1.5)
            said('speaks', self.game.answer('let rIt := player.AuxVarGetRef "*HWTried"\nSetFunctionValue (rIt.IsTalking)', 'ref rIt'))
            self.seen(f'squad-{n}')
            time.sleep(3)


def main(part=''):
    c = Row('row')
    if part == 'squad':
        c.do('player.AuxVarSetFlt "_HWBeat" 8')
        c.game.move('HWGlades', *(v * UNIT for v in DECK))
        return c.squad()
    for name in 'Banter', 'Story': said(f'{name} does not compile', lines.faults(c.game, next(path for path in lines.SCRIPTS if path.stem == name)))
    c.do('player.AuxVarSetFlt "_HWBeat" 8')                    # the story of the first night is not what is tried here
    said('there', c.game.move('HWGlades', *(v * UNIT for v in DECK)))
    said('before', c.goals())
    c.asks('ardith', ARDITH, 'between you two')
    c.stand(DOCK)
    time.sleep(1)
    c.through(BOAT)
    c.stand(ROOF)
    time.sleep(1)
    c.through(DESK)
    c.asks('pell', CLERK, 'Hobbs')
    c.through(OUT)
    c.stand(LANDING)
    time.sleep(1)
    c.through(RAFT)
    c.stand(DECK)
    time.sleep(1)
    c.asks('ardith-again', ARDITH, 'the page')
    c.asks('nell', NELL, 'does not leak')
    c.squad()


if __name__ == '__main__': main(*sys.argv[1:])
