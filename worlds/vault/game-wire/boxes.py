"""The game's boxes with buttons: read what stands on them, and press one by its words."""
import time
from room import do
from wire import script
LIST = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList'
def open_menu(): return int(float(script('GetActiveMenuMode', 5) or 0))
def buttons():
    got = []
    for k in range(12):
        words = script(f'begin function {{}}\nSetFunctionValue (GetUIString "{LIST}/*:{k}/string")\nend', 4)
        if not words.strip(): words = script(f'begin function {{}}\nSetFunctionValue (GetUIString "{LIST}/*:{k}/ListItemText/string")\nend', 4)
        if not words.strip(): break
        got.append(words)
    return got
def press(words):
    found = buttons(); row = next((k for k, said in enumerate(found) if words in said), None)
    if row is None: return f'no "{words}" among {found}'
    do(f'ClickMenuButton "{LIST}/*:{row}"'); time.sleep(1.5); return True
