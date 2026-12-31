"""Private clinic diagnostic. Use after the native farewell and taking the bag.

probe(profile) observes without navigating. read_report(profile) leaves the
real Data page open for inspection. The caller closes it before checking the
quest on its next gameplay tick. Neither routine drives a desktop or starts a
game. UI clicks here are diagnostic evidence only.
"""
from pathlib import Path
import re
import time


DATA = 'MapMenu/GLOW_BRANCH'
TABS = DATA + '/MM_Tabline'
MAIN = DATA + '/MM_MainRect'
NOTES = MAIN + '/MM_NotesList'
TEXT = MAIN + '/MM_DataRect/MM_DataTextRect/MM_DataText'
TITLE = 'Dispatch Report - Plate 77'
TRIP = 'player.AuxVarGetRef "_FCDReport"'
CLINIC = 'form 00103DF9 kind 57'
NOTES_TAB = '3'                             # after Local Map, World Map and Quests, before Radio
# The flat game draws the menu on the screen of the Pip-Boy on the player's arm. Measured in a picture of 1280 by 720, from the tabs and
# the rows of notes. A wrong place cannot pass for a right one, because the game itself has to highlight the expected note.
SCREEN_SCALE, SCREEN_LEFT, SCREEN_TOP = .63, 406, 73


def _private(profile):
    import flat_desktop
    import flat_game
    import wire

    flat_desktop.guard()
    root = wire.WIRE.parent
    home = root / 'organizer'
    profile = Path(profile)
    if (not root.name.startswith('private-wire-') or wire.WIRE.name != 'wire'
            or flat_game.HOME != home or profile.parent != home / 'profiles'
            or profile.name not in ('new-vegas', 'ttw')
            or any(not p.is_dir() or p.resolve() != p for p in
                   (profile, wire.WIRE / 'in', wire.WIRE / 'out'))):
        raise RuntimeError('Expected a disposable private wire profile')
    state = wire.state()
    pid = int(state.get('process', '0'))
    if not wire.alive() or pid not in flat_game.games():
        raise RuntimeError('Missing private game')
    if state.get('cell') != CLINIC or any(state.get(k) != '0' for k in ('main_menu', 'loading')):
        raise RuntimeError('Expected a loaded clinic')
    return wire, pid


class _Report:
    def __init__(self, profile):
        self.profile = profile
        self.wire, self.pid = _private(profile)
        self.form = self.ask(TRIP)
        # NOTE is type 0x31. Only the ten Mojave reports belong in this clinic.
        match = re.fullmatch(r'form [0-9A-F]{2}(00190[4-9A-D]) kind 49', self.form)
        if not match:
            raise RuntimeError('No western trip report')
        self.local = match[1]
        if self.ask(f'GetFormFromMod "OpenNV.esp" "{self.local}"') != self.form:
            raise RuntimeError('Unexpected owner of the report')

    def ask(self, code):
        answer = self.wire.script(code, 5)
        if answer in ('does not compile', 'did not run') or answer.startswith('no answer'):
            raise RuntimeError(f'Private wire query failed ({code.split()[0]}): {answer}')
        return answer

    def ui(self, trait):
        return self.ask(f'GetUIFloat "{trait}"')

    def loaded(self, path):
        return self.ask(f'IsComponentLoaded "{path}"') == '1'

    def checked(self, body, *, label='report'):
        """Recheck the pinned form and handoff in the same frame as each input."""
        if _private(self.profile) != (self.wire, self.pid):
            raise RuntimeError('The private game changed')
        code = f'''ref rReport
ref rTrip
ref rSelected
ref rQuest
ref rPip
float fX
float fY
string_var sTitle
begin function {{}}
SetFunctionValue (0 - 1)
if eval (player.GetParentCell) != (GetFormFromMod "FalloutNV.esm" "103DF9")
    return
endif
let rQuest := GetFormFromMod "FalloutNV.esm" "104C1C"
if GetStage rQuest != 200
    return
endif
let rReport := GetFormFromMod "OpenNV.esp" "{self.local}"
let rTrip := {TRIP}
if eval !rReport || rTrip != rReport
    return
endif
if player.GetHasNote rReport == 0 || player.AuxVarGetFlt "_FCTripOrigin" != 1
    return
endif
let rPip := GetFormFromMod "FalloutNV.esm" "015038"
if player.GetItemCount rPip < 1
    return
endif
{body}
end'''
        try:
            result = self.ask(code)
        except RuntimeError as error:
            raise RuntimeError(f'Clinic {label}: {error}') from error
        if result not in ('0', '1'):
            raise RuntimeError('Expected the same carried report and a Pip-Boy after stage 200')
        return result == '1'

    def read(self):
        return self.checked('SetFunctionValue (GetNoteRead rReport)')

    def menu(self):
        return self.ask('GetActiveMenuMode')

    def ready(self):
        return (self.menu() == '1023' and self.ui(MAIN + '/visible') == '1'
                and self.ui(NOTES + '/visible') == '1' and self.ui(TABS + '/_CurrentTab') == '3')

    def open(self):
        if self.menu() == '0':
            self.checked('''if MenuMode || GetPlayerControlsDisabled 0 1 0 0 0 0 0
    return
endif
TogglePipBoy 1023
SetFunctionValue 1''', label='opening Data')
            _wait(lambda: self.menu() == '1023', 'Data did not open')
        if self.menu() != '1023':
            raise RuntimeError('Another menu is open')
        _wait(lambda: self.ui(MAIN + '/visible') == '1', 'Data is hidden')
        if not self.ready():
            self.turn_to_notes()
            _wait(self.ready, 'Data tab 3 did not show Notes')

    def turn_to_notes(self):
        """Click through the tabs until the notes show."""
        for path in _children(self, TABS, 16):
            if self.menu() != '1023' or _private(self.profile) != (self.wire, self.pid):
                raise RuntimeError('The Data page closed')
            if not self.checked(f'SetFunctionValue (ClickMenuButton "{path}")', label='turning the page'):
                raise RuntimeError('The tab refused the click')
            time.sleep(.4)
            if self.ui(TABS + '/_CurrentTab') == NOTES_TAB:
                return
        raise RuntimeError('There is no Notes page')

    def rows(self):
        # Match in the game. The wire only receives the comparison result.
        matches = []
        for path in _children(self, NOTES, 48):
            verdict = self.ask(f'''string_var sRow
begin function {{}}
let sRow := GetUIString "{path}/ListItemText/string"
SetFunctionValue 0
if eval sRow == "{TITLE}"
    SetFunctionValue 1
endif
sv_Destruct sRow
end''')
            if verdict not in ('0', '1'):
                raise RuntimeError('Could not inspect the Notes list')
            if verdict == '1':
                matches.append(path)
        return matches

    def measured(self, row):
        """The same row for a look at its own traits. The menu counts one way round for a child and for a click, and the other way round
        for a trait. The game has to confirm the choice: only the expected note may light up."""
        base, number = row.rsplit(':', 1)
        return f'{base}:{-int(number) % sum(1 for _ in _children(self, NOTES, 48))}'

    def point_or_read(self, row, click):
        place = self.measured(row)
        # JIP SetCursorPos moves only the game's UI cursor. Use the live layout.
        # The title is only a way to locate a row. All routes share this title.
        if click:
            action = f'''let rSelected := GetSelectedItemRef
if eval rSelected != rReport
    return
endif
SetFunctionValue (ClickMenuButton "{row}")'''
        else:
            # The menu and glow branch have no position traits. GetUIFloat
            # returns -999 for an absent trait, including an unset row X.
            action = f'''let fX := GetUIFloat "{place}/x"
if fX == (0 - 999)
    let fX := 0
endif
let fX += GetUIFloat "{MAIN}/x"
let fX += GetUIFloat "{NOTES}/x"
let fY := GetUIFloat "{MAIN}/y"
let fY += GetUIFloat "{NOTES}/y"
let fY += GetUIFloat "{place}/y"
if GetUIFloat "{place}/width" <= 0 || GetUIFloat "{place}/height" <= 0
    return
endif
let fX += (GetUIFloat "{place}/width") * 0.5
let fY += (GetUIFloat "{place}/height") * 0.5
if fX <= 0 || fY <= 0
    return
endif
let fX := fX * {SCREEN_SCALE} + {SCREEN_LEFT}
let fY := fY * {SCREEN_SCALE} + {SCREEN_TOP}
SetCursorPos fX fY
SetFunctionValue 1'''
        if not self.checked(f'''if GetActiveMenuMode != 1023 || GetUIFloat "{TABS}/_CurrentTab" != 3
    return
endif
if GetUIFloat "{MAIN}/visible" != 1 || GetUIFloat "{NOTES}/visible" != 1
    return
endif
if GetUIFloat "{place}/visible" != 1 || GetNoteRead rReport
    return
endif
let sTitle := GetUIString "{row}/ListItemText/string"
if eval sTitle != "{TITLE}"
    sv_Destruct sTitle
    return
endif
sv_Destruct sTitle
{action}''', label='clicking report' if click else 'highlighting report'):
            raise RuntimeError('The Notes row refused the input')

    def selected(self):
        return self.ready() and self.ask('GetSelectedItemRef') == self.form

    def displayed(self):
        # Check identity, text and native read status in one UI frame. The
        # first-party report text itself need not go into any wire reply.
        return self.checked(f'''SetFunctionValue 0
if GetActiveMenuMode != 1023 || GetUIFloat "{TABS}/_CurrentTab" != 3
    return
endif
if GetUIFloat "{MAIN}/visible" != 1 || GetUIFloat "{NOTES}/visible" != 1
    return
endif
if GetUIFloat "{MAIN}/MM_DataRect/visible" != 1 || GetUIFloat "{MAIN}/MM_DataRect/MM_DataTextRect/visible" != 1
    return
endif
let rSelected := GetSelectedItemRef
if eval rSelected != rReport || !(GetNoteRead rReport)
    return
endif
let sTitle := GetUIString "{TEXT}/string"
if eval (sv_Find "ACROSS AMERICA DISPATCH" sTitle) == 0 && (sv_Find "PLATE 77" sTitle) > 0
    SetFunctionValue 1
endif
sv_Destruct sTitle''', label='checking report text')


def _children(report, base, limit):
    """By number only. In the game itself a child of a list is not found by the name of its template."""
    for index in range(limit + 1):
        path = f'{base}/*:{index}'
        if not report.loaded(path):
            return
        if index == limit:
            raise RuntimeError('Too many menu rows to establish a unique match')
        yield path


def _wait(test, reason):
    for _ in range(32):
        if test():
            return
        time.sleep(.12)
    raise RuntimeError(reason)


def probe(profile):
    """Only observe. Call even if the private profile uses a different UI."""
    report = _Report(profile)
    result = dict(form=report.form, menu=report.menu(), read=report.read())
    if result['menu'] == '1023':
        result.update(tab=report.ui(TABS + '/_CurrentTab'), main=report.ui(MAIN + '/visible'),
                      notes=report.ui(NOTES + '/visible'), selected=report.ask('GetSelectedItemRef'))
        result['tabs'] = [report.ui(p + '/listindex') for p in _children(report, TABS, 16)]
        if result['notes'] == '1':
            result['matches'] = [p.rsplit(':', 1)[1] for p in report.rows()]
            result['displayed'] = report.displayed()
    return result


def read_report(profile):
    """Require a fresh unread-to-read transition on the exact active NOTE."""
    report = _Report(profile)
    if report.read():
        raise RuntimeError('Report was already read')
    report.open()
    if not report.read():
        matches = report.rows()
        if len(matches) != 1:
            raise RuntimeError(f'Expected one report row, found {len(matches)}')
        row, = matches
        if not report.selected():
            report.point_or_read(row, click=False)
            _wait(report.selected, 'The game did not highlight the expected NOTE')
        if not report.read():
            report.point_or_read(row, click=True)
    _wait(report.displayed, 'Expected selected dispatch text and the native read flag')
    return report.form
