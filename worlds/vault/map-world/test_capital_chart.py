"""Play the CapitalChart UDF against two generated menu definitions in memory.

This checks script decisions and writes, not engine compilation, fonts or input.
"""
from copy import deepcopy
import operator
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree as ET

import birth_record


SOURCE = Path(__file__).with_name('begin').joinpath('CapitalChart.txt').read_text(encoding='ascii')
LINES = [s for line in SOURCE.splitlines() if (s := line.partition(';')[0].strip())]
START = LINES.index('begin function {}')
PAGE = 'MessageMenu/FCVaultRecord/'
BOX = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/'
TEXT = BOX + 'MM_MessageText/alpha'
BUTTON = BOX + 'MM_ButtonList/y'
INK = PAGE + 'Ink/alpha'
OPS = [{'||': operator.or_, '&&': operator.and_},
       {'==': operator.eq, '!=': operator.ne, '<': operator.lt, '>': operator.gt, '<=': operator.le},
       {'+': operator.add, '-': operator.sub}, {'*': operator.mul, '/': operator.truediv}]


class Prompt:
    def __init__(self, kind=1, screen=(1280, 720)):
        self.aux = {'*FCChart': kind, '_FCLIssued': 1, '_FCLName': "A. West 50%",
                    '_FCLScores': [1, 10, 9, 7, 6, 4, 3], '*FCLDraft': [5] * 7}
        self.screen = screen
        self.menu = 1001
        self.ready = True
        self.ui = {BOX + 'width': 440, BOX + 'height': 140, BOX + 'x': 0, BOX + 'y': 0, BUTTON: 75, TEXT: 255}
        self.injections = []
        self.writes = []

    def inject(self, path):
        if not self.ready:
            return 0
        kind = re.fullmatch(r'menus\\prefabs\\FCVault\\(birth_record|rewarming)\.xml', path)[1]
        self.injections.append(kind)
        xml = ET.fromstring(birth_record.panel(kind).replace('&true;', '1'))
        root = 'MessageMenu/' + xml.get('name') + '/'
        w, h = self.screen
        wide = w * float(xml.findtext('width/mult'))
        high = wide * float(xml.findtext('height/mult'))
        self.ui.update({root + 'width': wide, root + 'height': high, root + 'y': (h - high) / 2,
                        root + 'depth': int(xml.findtext('depth')), root + 'visible': 1,
                        root + 'x': w * float(xml.findtext('x/mult'))})
        for tile in xml.findall('image'):
            self.ui[root + tile.get('name') + '/alpha'] = int(tile.findtext('alpha'))
        for tile in xml.findall('text'):
            self.ui[root + tile.get('name') + '/string'] = tile.findtext('string')
        return 1

    def tick(self):
        local = {s.split()[1]: 0 for s in LINES[:START]}
        result = None

        def read(expr):
            expr = expr.removeprefix('eval ')
            words = expr.split()
            for operators in OPS:
                depth = 0
                for i in reversed(range(len(words))):
                    word = words[i]
                    if not depth and word in operators:
                        return operators[word](read(' '.join(words[:i])), read(' '.join(words[i+1:])))
                    depth += word.count(')') - word.count('(')
            if expr.startswith('(') and expr.endswith(')'):
                return read(expr[1:-1])
            if expr in local:
                return local[expr]
            if expr == 'MenuMode 1001':
                return self.menu == 1001
            if expr == 'sv_Length sDriver':
                return len(local['sDriver'])
            if expr.startswith('"'):
                return expr.strip('"')
            if match := re.fullmatch(r'GetUIFloat "([^"]+)"', expr):
                return self.ui.get(match[1], -999)
            if match := re.fullmatch(r'InjectUIXML "MessageMenu" "([^"]+)"', expr):
                return self.inject(match[1])
            if match := re.fullmatch(r'player\.AuxVar(GetFlt|Size|GetStr) "([^"]+)"(?: (\w+))?', expr):
                op, key, index = match.groups()
                value = self.aux.get(key, {'Size': [], 'GetStr': '', 'GetFlt': 0}[op])
                if op == 'Size':
                    return len(value)
                return value if index is None else value[int(read(index))]
            return float(expr)

        pc, stack, active = START + 1, [], True
        for _ in range(300):
            cmd, _, arg = LINES[pc].partition(' ')
            pc += 1
            if cmd in ('while', 'if'):
                stack.append((active, pc - 1))
                active = active and read(arg)
            elif cmd == 'else':
                active = stack[-1][0] and not active
            elif cmd in ('loop', 'endif'):
                parent, start = stack.pop()
                if cmd == 'loop' and active:
                    pc = start
                active = parent
            elif active:
                if cmd == 'let':
                    name, op, expr = arg.split(' ', 2)
                    value = read(expr)
                    if op == '+=':
                        value += local[name]
                    local[name] = int(value) if name.startswith('i') else value
                elif cmd == 'sv_Destruct':
                    local[arg] = 0
                elif cmd == 'SetFunctionValue':
                    result = int(arg)
                elif cmd in ('SetUIFloat', 'SetUIStringEx'):
                    path, expr = arg.split(' ', 1)
                    path = path.strip('"')
                    if path not in self.ui:
                        raise AssertionError(path)
                    if cmd == 'SetUIStringEx':
                        fmt, var = expr.split(' ')
                        value = {'"%z"': str, '"%.0f"': lambda n: f'{n:.0f}'}[fmt](local[var])
                    else:
                        value = read(expr)
                    self.ui[path] = value
                    self.writes.append(path)
                elif cmd in ('return', 'end'):
                    if local['sDriver'] != 0:
                        raise AssertionError('String retained after return')
                    return result
                else:
                    raise AssertionError(cmd)
        raise AssertionError('Unexpected loop')


class CapitalChartTests(unittest.TestCase):
    def test_original_signature_and_stamp_once_per_menu(self):
        for kind, xml in [(1, 'birth_record'), (2, 'rewarming')]:
            prompt = Prompt(kind)
            original = deepcopy(prompt.aux)
            self.assertEqual(prompt.tick(), 1)
            self.assertEqual(prompt.ui[PAGE + 'Driver/string'], original['_FCLName'])
            self.assertEqual([int(prompt.ui[PAGE + f'Score{i}/string']) for i in range(7)],
                             original['_FCLScores'])
            self.assertEqual(prompt.ui[INK], 255)
            self.assertEqual(prompt.writes[-1], INK)
            writes = list(prompt.writes)
            for _ in range(12):
                self.assertEqual(prompt.tick(), 1)
            self.assertEqual(prompt.writes, writes)
            self.assertEqual(prompt.injections, [xml])
            self.assertEqual(prompt.aux, original)
            prompt.aux.pop('*FCChart')
            self.assertEqual(prompt.tick(), 0)

    def test_no_claim_on_another_menu_or_unissued_card(self):
        for kind in [0, -1, 1.5, 3]:
            prompt = Prompt(kind)
            self.assertEqual(prompt.tick(), 0)
            self.assertEqual(prompt.injections, [])
        for menu in [0, 1002, 1060]:
            prompt = Prompt()
            prompt.menu = menu
            self.assertEqual(prompt.tick(), 0)
            self.assertEqual(prompt.writes, [])
        for key, value in [('_FCLIssued', 0), ('_FCLName', ''), ('_FCLName', '<no name>'),
                           ('_FCLScores', [5] * 7), ('_FCLScores', [5] * 8),
                           ('_FCLScores', [0, 10, 10, 5, 5, 5, 5]), ('_FCLScores', [11, 4, 5, 5, 5, 5, 5]),
                           ('_FCLScores', [2.5, 7.5, 6, 6, 6, 6, 6])]:
            prompt = Prompt()
            prompt.aux[key] = value
            self.assertEqual(prompt.tick(), 0)
            self.assertEqual(prompt.injections, [])
            self.assertEqual(prompt.writes, [])

    def test_native_answer_and_visible_stamp_fit_same_panel(self):
        for w, h in [(1024, 768), (1280, 720), (1920, 1080), (3440, 1440), (920, 920)]:
            prompt = Prompt(screen=(w, h))
            self.assertEqual(prompt.tick(), 1)
            ui = prompt.ui
            self.assertEqual(ui[TEXT], 0)
            self.assertGreater(ui[BOX + 'x'], 0)
            self.assertGreater(ui[BOX + 'y'], 0)
            self.assertLess(ui[BOX + 'x'] + ui[BOX + 'width'], w)
            self.assertLess(ui[BOX + 'y'] + ui[BOX + 'height'], h)
            self.assertAlmostEqual(2 * ui[PAGE + 'x'] + ui[PAGE + 'width'], w)
            self.assertEqual(ui[PAGE + 'y'], ui[BOX + 'y'])
            self.assertGreater(ui[BUTTON], ui[PAGE + 'width'] / 2)
            self.assertGreaterEqual(ui[BOX + 'height'] - ui[BUTTON], 90)

    def test_tiny_or_unready_panels_leave_native_answer_alone(self):
        prompt = Prompt(2, (400, 300))
        for _ in range(3):
            self.assertEqual(prompt.tick(), 0)
        self.assertEqual(prompt.injections, ['rewarming'])
        self.assertEqual(prompt.ui[PAGE + 'visible'], 0)
        self.assertEqual(prompt.ui[TEXT], 255)
        self.assertEqual(prompt.ui[BUTTON], 75)
        self.assertEqual(prompt.ui[INK], 0)
        prompt = Prompt()
        prompt.ui[BOX + 'width'] = 0
        self.assertEqual(prompt.tick(), 0)
        self.assertEqual(prompt.injections, [])
        prompt.ui[BOX + 'width'] = 450
        prompt.ready = False
        self.assertEqual(prompt.tick(), 0)
        self.assertEqual(prompt.writes, [])
        prompt.ready = True
        self.assertEqual(prompt.tick(), 1)

    def test_only_ui_writes_are_allowed(self):
        for line in LINES[START + 1:]:
            self.assertIn(line.split()[0], {'let', 'if', 'else', 'endif', 'return', 'while', 'loop',
                                            'SetFunctionValue', 'SetUIStringEx', 'SetUIFloat', 'sv_Destruct', 'end'})
        self.assertEqual(set(re.findall(r'player\.(\w+)', SOURCE)), {'AuxVarGetFlt', 'AuxVarGetStr', 'AuxVarSize'})
        self.assertNotRegex(SOURCE, r'(?i)\b(?:Call|MessageBoxExAlt|ClickMenuButton|SetStage)\b\s+\w+\s+"')


if __name__ == '__main__':
    unittest.main()
