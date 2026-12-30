"""What is said on the road, in writing, for whoever has the game's subtitles on. Also for whoever has no radio plugin.

The words come from the list the voices were recorded from, and the numbers from the plugin's own list. So neither can drift apart from what one hears.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICE = next(up / 'mods/road-voice' for up in HERE.parents if (up / 'mods/road-voice').is_dir())
CREW = 201                                  # the crew of the airship, a sound of its own


def spoken():
    """number -> (who, what)"""
    sys.path.insert(0, str(VOICE))
    from direction import BEATS, VOICES
    from sky_crew import LINES
    names = re.findall(r'"(\w*)"', re.search(r'speech\[\]\s*=\s*\{([^}]*)\}', (VOICE / 'radio/cues.hpp').read_text('utf-8'))[1])
    said = {number: (VOICES.get(name, 'Wren'), BEATS[name][0]) for number, name in enumerate(names) if name}
    said[CREW] = 'Above', ' / '.join(words for _, words, _ in LINES)
    return said


def script():
    lines = ['; The words of line iCue, in the corner. Written by captions.py.', 'int iCue', 'int iShown', 'begin function {iCue}',
             '    let iShown := GetNumericINISetting "bGeneralSubtitles:GamePlay"', '    let iShown += GetNumericINISetting "bDialogueSubtitles:GamePlay"',
             '    let iShown += player.AuxVarGetFlt "*FCNoRadio"', '    if iShown == 0',
             '        return', '    endif']
    for k, (number, (who, words)) in enumerate(spoken().items()):
        if re.search(r'["%]', words) or not words.isascii():
            raise ValueError(f'The game cannot write line {number}: {words}')
        words += '' if words[-1] in '.?!' else ' -'            # somebody else ends it
        lines += [f'    {"elseif" if k else "if"} iCue == {number}', f'        MessageExAlt {max(2.5, 1.2 + .065 * len(words)):.1f} "{who}: {words}"']
    return '\n'.join([*lines, '    endif', 'end', ''])


def made(out):
    path = Path(out) / 'nvse/user_defined_functions/FCVault/Caption.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='ascii', newline='\n') as stream:
        stream.write(script())
