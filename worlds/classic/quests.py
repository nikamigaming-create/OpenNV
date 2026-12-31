"""The quest list of the old games' Pip-Boy, as quests of New Vegas: one for each town, with an entry for every task.

The old scripts already keep a number for each task. From one value on it is on the list, and from another it is crossed
out. A slow loop looks at those numbers and does the same in the Pip-Boy.
"""
import re
from . import owned
from ..crosscountry.records import sub,rec,P

# Fallout 1 keeps its list in the program: the title's number among the Pip-Boy's messages, and the variable. One means
# given and two means done. The titles of a town follow the town's own name, which is the next round number below them.
FIRST=((701,238),(702,309),(703,308),(704,101),(705,188),(721,239),(722,240),(723,103),(724,43),(731,144),(733,143),(734,145),(736,555),
 (751,29),(752,31),(761,100),(762,112),(763,111),(764,106),(765,107),(771,108),(772,109),(791,140),(792,139),(801,135),(802,127),(803,129),(804,133),(805,138),(806,130),(807,128))
NUMBERS=0x380080                                     # of the quests. They lie before those of the factions, which grow with every town.
# Killing Killian (732) and stopping Gizmo (735) are Junktown's own quest, which junktown.py tells step by step.

def tasks(campaign):
    """Every task by its town: {town: [(what to do, variable, on the list from, done from)]}."""
    out={}
    if campaign=='fallout-1':
        words=owned.messages(campaign,'game\\pipboy.msg')
        for title,variable in FIRST:out.setdefault(words[title//10*10],[]).append((words[title],variable,1,2))
        return out
    words,places=owned.messages(campaign,'game\\quests.msg'),owned.messages(campaign,'game\\map.msg')
    for line in owned.read(campaign,'data\\quests.txt').decode('cp1252').splitlines():
        numbers=[int(n) for n in re.findall(r'-?\d+',line.split('#')[0])]
        if numbers:place,title,variable,shown,done=numbers;out.setdefault(places[place],[]).append((words[title],variable,shown,done))
    return out

def write(speech,save):
    """The quests' records, and the loop that follows the old numbers."""
    key,pages,steps=speech.key,b'',[]
    for n,(town,rows) in enumerate(tasks(speech.campaign).items()):
        name=f'{key}Quest{n:02}';page=sub('EDID',name)+sub('FULL',town)+sub('DATA',P('<BB2xf',1,50,0))+sub('INDX',P('<H',10));steps.append([])
        for at,(words,variable,shown,done) in enumerate(rows,1):
            speech.world(variable);number=f'{key}G{variable}';page+=sub('QOBJ',P('<i',at*10))+sub('NNAM',words)
            steps[-1].append(f'''
    if eval {number} >= {shown} && !(GetObjectiveDisplayed {name} {at*10})
        StartQuest {name}
        SetObjectiveDisplayed {name} {at*10} 1
    endif
    if eval {number} >= {done} && !(GetObjectiveCompleted {name} {at*10})
        SetObjectiveCompleted {name} {at*10} 1
    endif''')
        pages+=rec('QUST',speech.own|NUMBERS+n,page)
    # One town at a time: nobody notices a second's delay, and no single run gets long.
    for n,rows in enumerate(steps):save(f'{key}Quests{n:02}','begin function {}'+''.join(rows)+'\nend')
    turns='\n'.join(f'    {"if" if not n else "elseif"} fcTown == {n}\n        Call (CompileScript "FCWorlds/{key}Quests{n:02}.txt")' for n in range(len(steps)))
    speech.var('QuestTurn');turn=key+'QuestTurn'
    save(key+'Quests',f'''
int fcTown
begin function {{}}
    let fcTown := {turn}
{turns}
    endif
    let {turn} := (fcTown + 1) % {len(steps)}
end''')
    return dict(QUST=pages)
