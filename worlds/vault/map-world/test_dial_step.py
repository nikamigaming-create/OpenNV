"""Run the arithmetic in DialStep against synthetic player variables.

This checks the authored instructions, without compiling a game script or
changing a character. The only supported side effect is an AuxVar write.
"""
import ast
from copy import deepcopy
from functools import lru_cache
import operator
from pathlib import Path
import re
import unittest

SOURCE = (Path(__file__).parent / 'begin' / 'DialStep.txt').read_text(encoding='ascii')
LINES = [s for row in SOURCE.splitlines() if (s := row.partition(';')[0].strip())]
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Eq: operator.eq,
       ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.Gt: operator.gt}


@lru_cache(maxsize=64)
def expression(line):
    text = line.replace('||', ' or ').replace('&&', ' and ')
    text = re.sub(r'player.AuxVarSize "\*FCL(\w+)"', r'size_\1', text)
    text = re.sub(r'player.AuxVarGetFlt "\*FCL(\w+)"( iIndex)?', r'read_\1', text)
    return ast.parse(text, mode='eval').body


def press(draft, key):
    """Interpret just the UDF's validation, loop, assignments and return."""
    state = {'iKey': key}
    writes = []

    def value(node):
        if isinstance(node, ast.Name):
            if node.id.startswith('size_'):
                return len(draft.get(node.id[5:], []))
            if node.id.startswith('read_'):
                name = node.id[5:]
                return draft.get(name, [0])[state['iIndex'] if name == 'Draft' else 0]
            return state[node.id]
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BinOp):
            return OPS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.Compare):
            return OPS[type(node.ops[0])](value(node.left), value(node.comparators[0]))
        if isinstance(node, ast.BoolOp):
            reduce = all if isinstance(node.op, ast.And) else any
            return reduce(value(term) for term in node.values)
        raise ValueError(ast.dump(node))

    pc = LINES.index('begin function {iKey}') + 1
    stack, active = [], True
    result = None
    for _ in range(300):
        command, _, arg = LINES[pc].partition(' ')
        pc += 1
        if command in ('if', 'while'):
            stack.append((active, pc - 1))
            active = active and value(expression(arg))
        elif command == 'else':
            active = stack[-1][0] and not active
        elif command in ('endif', 'loop'):
            parent, start = stack.pop()
            if command == 'loop' and active:
                pc = start
            active = parent
        elif active:
            if command == 'let':
                name, op, text = arg.split(' ', 2)
                number = value(expression(text))
                if op == '+=':
                    number += state[name]
                elif op != ':=':
                    raise ValueError(op)
                state[name] = int(number) if name.startswith('i') else number
            elif command == 'player.AuxVarSetFlt':
                write = re.fullmatch(r'"\*FCL(Draft|Points|Tested)" (.+?)(?: (iSlot|iIndex))?', arg)
                name, text, indexed = write.groups()
                slot = state[indexed] if indexed else 0
                draft.setdefault(name, [0])[slot] = int(value(expression(text)))
                writes.append((name, slot))
            elif command == 'SetFunctionValue':
                result = int(arg)
            elif command in ('return', 'end'):
                return result, writes
            else:
                raise ValueError(command)
    raise ValueError('Unbounded loop')


def request(scores, balance, mode=1):
    return dict(Mode=[mode], Draft=list(scores), Points=[balance], Tested=[0])


class Step(unittest.TestCase):
    def reject(self, data, key=0):
        before = deepcopy(data)
        self.assertEqual(press(data, key), (0, []))
        self.assertEqual(data, before)

    def test_reject_before_writing_anything(self):
        self.assertIn('float iKey', LINES)
        for key in (-1, .5, 5.99, 7.1, 8.01, 9, 18):
            self.reject(request([5] * 7, 5), key)
        for mode in (0, 2, 3, 4, 1.2):
            self.reject(request([5] * 7, 5, mode))
            self.reject(request([5] * 7, 5, mode), 7)
            self.reject(request([5] * 6 + [10], 0, mode), 8)
        for missing in ('Draft', 'Points', 'Mode'):
            data = request([5] * 7, 5)
            del data[missing]
            self.reject(data)
        for scores, points in (([5] * 6, 10), ([5] * 8, 0), ([5] * 7, 0),
                               ([5] * 7, 6), ([5] * 7, 5.5), ([6] * 7, -2),
                               ([5] * 6 + [0], 10), ([4] * 6 + [11], 5),
                               ([5] * 5 + [4.25, 5.75], 5)):
            for key in (0, 7, 8):
                self.reject(request(scores, points), key)
        self.reject(dict(Mode=[1], Draft=[5] * 7, Points=[5, 0]))

    def test_reset_and_signing_budget_for_both_physical_drafts(self):
        for mode in (1, 3):
            data = request([10, 5, 6, 8, 7, 3, 1], 0, mode)
            if mode == 3:
                data['Reassign'] = [1]
            data['Tested'] = [1]
            self.assertEqual(press(data, 8), (1, []))
            for _ in range(2):
                self.assertEqual(press(data, 7), (1, [('Draft', i) for i in range(7)] +
                                                    [('Points', 0), ('Tested', 0)]))
                self.assertEqual(data['Draft'], [5] * 7)
                self.assertEqual(data['Points'], [5])
                self.assertEqual(data['Tested'], [0])
                self.reject(data, 8)
            for i in range(5):
                self.reject(data, 8)
                self.assertEqual(press(data, 4)[0], 1)
            self.assertEqual(press(data, 8), (1, []))
            self.assertEqual(data['Tested'], [1])
            # Empty bank, lower score. Then ten with points available.
            self.assertEqual(press(data, 1)[0], 1)
            self.assertEqual(data['Draft'][1], 1)
            self.assertEqual(data['Points'], [4])
            self.reject(data, 8)
            self.assertEqual(press(data, 4)[0], 1)
            self.assertEqual(data['Draft'][4], 1)
            self.assertEqual(data['Points'], [13])
            self.reject(data, 8)
            self.assertEqual(sum(data['Draft']) + data['Points'][0], 40)

    def test_all_seven_rockers_at_every_legal_score_and_balance(self):
        for key in range(7):
            for score in range(1, 11):
                for balance in range(35 - score):
                    # Place the remainder on the six untouched counters.
                    scores = [1] * 7
                    scores[key] = score
                    spare = 40 - score - balance - 6
                    for i in range(7):
                        if i != key:
                            grant = min(9, spare)
                            scores[i] += grant
                            spare -= grant
                    self.assertEqual(spare, 0)
                    data = request(scores, balance)
                    data['Tested'] = [1]
                    result, writes = press(data, key)
                    self.assertEqual(result, 1)
                    scores[key] = score + 1 if score < 10 and balance else 1
                    left = 40 - sum(scores)
                    self.assertEqual(data['Draft'], scores)
                    self.assertEqual(data['Points'], [left])
                    self.assertEqual(data['Tested'], [int(left == 0)])
                    expected = [('Tested', 0)]
                    if scores[key] != score:
                        expected = [('Draft', key), ('Points', 0)] + expected
                    self.assertEqual(writes, expected)

    def test_spend_refund_and_respend_on_a_new_application(self):
        data = request([5] * 7, 5)
        for _ in range(5):
            self.assertEqual(press(data, 2)[0], 1)
        self.assertEqual(data['Draft'], [5, 5, 10, 5, 5, 5, 5])
        self.assertEqual(data['Tested'], [1])
        self.assertEqual(press(data, 2)[0], 1)
        self.assertEqual(data['Points'], [9])
        self.assertEqual(data['Tested'], [0])
        for key in (0, 0, 0, 1, 1, 1, 4, 4, 4):
            self.assertEqual(press(data, key)[0], 1)
        self.assertEqual(data['Draft'], [8, 8, 1, 5, 8, 5, 5])
        self.assertEqual(data['Points'], [0])
        self.assertEqual(data['Tested'], [1])
        before = deepcopy(data)
        self.assertEqual(press(data, 2), (1, [('Tested', 0)]))
        self.assertEqual(data, before)


if __name__ == '__main__':
    unittest.main()
