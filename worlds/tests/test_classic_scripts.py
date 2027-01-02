"""Script conversion regressions, with no game installation required."""
from itertools import product
import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from worlds.classic import by_number, speech, sums, telling, timers


class BranchNumbers(unittest.TestCase):
    def test_resolved_roll_uses_the_original_success_codes_on_both_branches(self):
        talk = speech.Speech.__new__(speech.Speech)
        for roll in (-1, 0, 1, 2, 3, 4):
            for yes in (True, False):
                with self.subTest(roll=roll, yes=yes):
                    self.assertIs(talk.clauses(('is_success', roll), yes), (roll in (2, 3)) == yes)

    def test_subquestion_is_only_evaluated_on_the_relevant_path(self):
        rows = [(a, b, c) for a, b in product((False, True), repeat=2)
                for c in ((False, True) if b else (None,))]
        wanted = tuple(7 + 5 * a + (14 - 2 * c if b else 0) for a, b, c in rows)
        groups = sums.partitions(tuple(zip(*rows)), wanted)
        self.assertEqual(sorted(i for group, _, _ in groups for i in group), list(range(len(rows))))
        for group, base, weights in groups:
            for i in group:
                self.assertTrue(all(rows[i][j] is not None for j, _ in weights))
                self.assertEqual(base + sum(rows[i][j] * add for j, add in weights), wanted[i])

    def test_contradictory_results_stay_separate(self):
        self.assertEqual(sums.partitions(((True, True, False, False),), (3, 4, 5, 6)), ())

    def test_fold_shared_slots_only_before_a_dependent_write(self):
        test = ('>', ('global_var', 17), 0)
        for changed in (False, True):
            actions = [('set_global_var', 17, 0)] if changed else []
            paths = [SimpleNamespace(when=[(test, answer)], known={test: answer}, then=list(actions),
                                     globals={19: ('+', ('local_var', 4), 9 + 2 * answer)})
                     for answer in (True, False)]
            original = [p.globals[19] for p in paths]
            sums.even_out(paths, lambda e: e, (19,))
            self.assertEqual([p.then for p in paths], [actions, actions])
            if changed:
                self.assertEqual([p.globals[19] for p in paths], original)
            else:
                expected = ('+', ('+', ('local_var', 4), ('*', 2, test)), 9)
                self.assertEqual([p.globals[19] for p in paths], [expected, expected])


def replaced_in_order(ways):
    """Small reference for ordered replacement, before indexing the row positions."""
    order = list(dict.fromkeys(e for w in ways for e in w))

    def known(w):
        return sorted(w, key=lambda row: order.index(row[0]))

    rows = dict.fromkeys(frozenset(w.items()) for w in ways)
    todo = list(rows)
    while todo:
        w = todo.pop()
        if w not in rows:
            continue
        for e, yes in known(w):
            rest = w - {(e, yes)}
            other = rest | {(e, not yes)}
            if other in rows:
                rows = dict.fromkeys(rest if x in (w, other) else x for x in rows)
                todo.append(rest)
                break
    return [known(w) for w in rows]


class Responses(unittest.TestCase):
    def test_first_matching_row_has_priority(self):
        rng = random.Random(882)
        # Missing, true and false answers, repeated branches, already shorter rows.
        pool = [{(n,): v for n, v in enumerate(options) if v is not None}
                for options in product([False, True, None], repeat=4)]
        for _ in range(300):
            ways = rng.choices(pool, k=rng.randrange(0, 100))
            self.assertEqual(speech.joined(ways), replaced_in_order(ways))

    def test_large_complete_family(self):
        ways = (dict(enumerate(bits)) for bits in product([False, True], repeat=13))
        self.assertEqual(speech.joined(ways), [[]])


class Conversation(unittest.TestCase):
    def test_consecutive_speech_uses_one_counter(self):
        counter = ('script_var', 30)
        lines = [('msg', 1, ('+', n, counter)) for n in (109, 110)]
        messages = {e: [([n], str(n), (1, n)) for n in range(e[2][1], 114)] for e in lines}
        actual = list(speech.several(lines, messages))
        self.assertEqual([tests for tests, _ in actual], [[n, n + 1] for n in range(109, 113)])
        self.assertEqual(actual[0][1], [('109', (1, 109)), ('110', (1, 110))])

    def test_separate_rolls_keep_all_pairs(self):
        messages = {('msg', 1, ('random', 1, 2)): [([], 'one', (1, 1)), ([], 'two', (1, 2))]}
        rows = speech.several(list(messages) * 2, messages)
        self.assertEqual([tuple(word for word, _ in parts) for _, parts in rows],
                         list(product(('one', 'two'), repeat=2)))

    def test_runtime_intelligence_threshold(self):
        source = speech.Speech.__new__(speech.Speech)
        source.vars, source.own, source.key = {}, 0x5000000, 'TEST'
        source.var_names, source.indexed_bits = {}, set()
        source.script = 'computer'
        source.program = SimpleNamespace(globals=[6])
        source.test = lambda fn, arg, op, value, who, shared=False, either=False: (fn, arg, op, value, who, shared, either)
        actual = source.intelligence(('script_var', 0))
        limit, start = source.vars['TESTS_computer_0']
        self.assertEqual(start, 6)
        negative = source.vars['TESTNegativeIntelligence'][0]
        self.assertEqual(actual, [(speech.GLOBAL, limit, '<=', 0, 0, False, True),
                                  (speech.VALUE, 9, '>=', limit, 1, True, False),
                                  (speech.GLOBAL, limit, '>=', 0, 0, False, True),
                                  (speech.GLOBAL, negative, '>=', limit, 0, True, False)])
        self.assertEqual(source.intelligence(0), [])
        self.assertEqual(source.intelligence(-3), [(speech.VALUE, 9, '<=', 3, 1, False, False)])


class Timers(unittest.TestCase):
    def test_sparse_indices_are_preserved_across_pages(self):
        output = {}
        handlers = {i * 7: f'FCF2On_test{i}_timed_event' for i in range(1, 312)}
        timers.write(SimpleNamespace(key='FCF2', var=lambda n: None), output.__setitem__, handlers)
        self.assertTrue(all(len(script) < 24000 for script in output.values()))
        pages = [code for key, code in output.items() if key.startswith('FCF2Timed_')]
        self.assertEqual(len(pages), 4)
        for number, name in handlers.items():
            self.assertEqual(sum(code.count(f'if iScript == {number}\n') for code in pages), 1)
            self.assertEqual(sum(code.count(f'/{name}.txt') for code in pages), 1)

    def test_event_reuses_original_index_and_context(self):
        source = SimpleNamespace(files=['first', 'second'], script='second', key='TEST')
        writer = telling.Writer(SimpleNamespace(s=source, later=lambda: 'TESTOn_second_timed_event'), {}, 0)
        writer.value = str
        added = writer.tell_do('add_timer_event', telling.SELF, 15, 3)
        self.assertEqual(added[-1], 'Call (CompileScript "FCWorlds/TESTAlarm.txt") rSelf rWho iThing iSkill iNext 2 fWait')
        self.assertEqual(writer.tell_do('rm_timer_event', telling.SELF),
                         ['Call (CompileScript "FCWorlds/TESTCancel.txt") rSelf'])
        self.assertIn('if iScript == 2', timers.dispatch({2: 'TESTOn_second_timed_event'}))

    def test_do_not_read_an_unloaded_actor_or_consume_the_next_alarm(self):
        output = {}
        timers.write(SimpleNamespace(key='TEST', var=lambda n: None), output.__setitem__, {})
        due = output['TESTDue']
        self.assertLess(due.index('"_TESTPlace"'), due.index('"_TESTOwner"'))
        self.assertLess(due.index('IsReference rSelf'), due.index('"_TESTAlarm" 0 iSlot'))
        self.assertLess(due.index('"_TESTAlarm" 0 iSlot'), due.index('TESTTimed.txt'))
        self.assertNotIn('CallAfterSeconds', ''.join(output.values()))


class Scripts(unittest.TestCase):
    def test_local_offset_addresses_only_numeric_global_names(self):
        talk = speech.Speech.__new__(speech.Speech)
        talk.key, talk.own, talk.campaign = 'Test', 0, 'synthetic'
        talk.vars, talk.var_names, talk.indexed_bits = {}, {}, set()
        talk.script, talk.first = 'speaker', {}
        writing = telling.Telling(talk, None)
        writer = telling.Writer(writing, {}, 0)
        index = ('-', ('+', 2, ('local_var', 5)), 1)
        with patch.object(speech.owned, 'beginnings', return_value=[0, 4, 0, 4]):
            lines = writer.do_set_global_var(index, ('|', ('global_var', index), 4))
            undo = writer.do_set_global_var(index, ('&', ('global_var', index), ~4))
        self.assertIn('TestL_speaker_5', lines[0])
        self.assertIn('iGlobal >= 4', lines[1])
        self.assertEqual(lines[-1], 'SetGlobalValue (sv_Construct "TestG%.0f_4" iGlobal) 1')
        self.assertEqual(undo[-1], lines[-1][:-1] + '0')
        self.assertEqual([name for name in talk.vars if name.startswith('TestG')],
                         [f'TestG{n}_4' for n in range(4)])
        self.assertEqual(talk.vars['TestG1_4'][1], 1)
        self.assertEqual(writer.do_set_global_var(3, ('|', ('global_var', 3), 4)), ['let TestG3_4 := 1'])
        for name, (number, _) in talk.vars.items():
            self.assertEqual(writing.name(number), name)

    def test_oversized_predicate_preserves_short_circuit_evaluation(self):
        writer = telling.Writer(SimpleNamespace(s=None), {}, 0)
        question = ('and', ('or', 'a', 'b'), ('not', 'c'))
        writer.asked = lambda e: e
        rows, test = writer.condition(question, 'x' * 450)
        self.assertEqual(test, 'iChecked')
        self.assertEqual(rows, ['let iChecked := (a)', 'if iChecked == 0', '\tlet iChecked := (b)',
                                'endif', 'if iChecked == 1', '\tlet iChecked := (c)',
                                '\tlet iChecked := 1 - iChecked', 'endif'])

    def test_a_loop_that_waits_for_somebody_to_walk_is_over_at_once(self):
        writer = telling.Writer(SimpleNamespace(s=None, newcomer=lambda who: None), {}, 0)
        writer.told = lambda steps: steps
        waits = ('and', ('not', ('anim_busy', telling.SELF)), ('>=', 5, 3))
        self.assertEqual(writer.tell_while(waits, ['walk']), [])

    def test_every_loop_ends(self):
        writer = telling.Writer(SimpleNamespace(s=None), {}, 0)
        writer.asked = lambda e: e
        writer.told = lambda steps: writer.tell_while('b', ['c']) if steps == 'inner' else steps
        self.assertEqual(writer.tell_while('a', 'inner'),
                         ['let iTurns0 := 0', f'while eval iTurns0 < {telling.LONGEST} && a', '\tlet iTurns0 += 1',
                          '\tlet iTurns1 := 0', f'\twhile eval iTurns1 < {telling.LONGEST} && b',
                          '\t\tlet iTurns1 += 1', '\t\tc', '\tloop', 'loop'])
        self.assertEqual([kind for kind in writer.more if 'iTurns' in kind], ['int iTurns0', 'int iTurns1'])

    def test_indexed_flag_is_checked_and_written_in_the_same_function(self):
        writes = []
        for i in range(270):
            writes.extend([f'if eval flag{i}', f'\tlet iGlobal := {i}', '\tif iGlobal < 0 || iGlobal >= 696',
                           '\t\treturn', '\tendif', '\tSetGlobalValue (sv_Construct "TESTG%.0f_1" iGlobal) 1', 'endif'])
        functions = {}
        t = telling.Telling(SimpleNamespace(key='TEST'), functions.__setitem__, None)
        out = t.shortened('indices', writes, {'iGlobal': 'int iGlobal'}, 100)
        self.assertTrue(functions)
        for sub in functions.values():
            self.assertIn('int iGlobal', sub)
            self.assertIn('SetFunctionValue 1', sub)
        bodies = [*functions.values(), '\n'.join(out)]
        self.assertEqual(sum(s.count('let iGlobal :=') for s in bodies), 270)
        for body in bodies:
            self.assertEqual(body.count('let iGlobal :='), body.count('if iGlobal < 0'))
            self.assertEqual(body.count('let iGlobal :='), body.count('SetGlobalValue'))

    def test_shop_transactions_keep_their_counts_and_order(self):
        # Many individually small changes exceed the compiled script limit together.
        lines = []
        for i in range(320):
            lines.extend([f'if eval price{i} > 0', f'\tlet iMuch := price{i}', '\tif eval rSelf.IsActor',
                          f'\t\trSelf.AddItem item{i} iMuch', '\tendif', 'endif'])
        functions = {}
        t = telling.Telling(SimpleNamespace(key='TEST'), functions.__setitem__, None)
        result = t.shortened('stock', lines, {'iMuch': 'int iMuch'}, 100)
        self.assertLess(len('\n'.join(result)), telling.MOST)
        self.assertTrue(functions)
        restored = []
        for line in result:
            if not line.startswith('Call '):
                restored.append(line)
                continue
            key = line.split('/')[1].split('.')[0]
            body = functions[key].splitlines()
            self.assertIn('int iMuch', body)
            restored.extend(row[1:] for row in body[body.index(next(s for s in body if s.startswith('begin ')))+1:-1])
        self.assertEqual(restored, lines)
        self.assertEqual(telling.safe_cuts(['let iMuch := 8', 'if test', 'rSelf.AddItem item iMuch', 'endif'],
                                         {'iMuch'}), {0, 3, 4})

    def test_message_keeps_punctuation_and_argument_order(self):
        words = {1: 'Water "level" 90%; price ', 2: ';\r\nchange '}
        speech_source = SimpleNamespace(words=lambda e: [(0, words[e[1]])])
        writer = telling.Writer(SimpleNamespace(s=speech_source), {}, 0)
        writer.value = str
        self.assertEqual(writer.text(('+', ('+', ('msg', 1), 25), ('+', ('str', 2), 4))),
                         ('Water %qlevel%q 90%%%a price %.0f%a%rchange %.0f', ['59', '25', '59', '4']))

    def test_skill_and_physical_item_in_same_statement(self):
        script = '''begin function {}
if eval (player.GetItemCount Lockpick) < (player.GetActorValue Lockpick)
    player.ModAV lockpick 1
    player.RestoreActorValue LOCKPICK 1
    MessageEx "Lockpick" ; Lockpick
endif
end'''
        made = by_number.numbered(script, {'lockpick': ('Base.esm', 10)})
        self.assertEqual(made.count('atLockpick'), 3)
        self.assertIn('GetItemCount atLockpick', made)
        self.assertIn('GetActorValue Lockpick', made)
        self.assertIn('ModAV lockpick', made)
        self.assertIn('RestoreActorValue LOCKPICK', made)
        self.assertIn('MessageEx "Lockpick" ; Lockpick', made)

    def test_single_false_branch_flattens_without_losing_following_steps(self):
        writer = telling.Writer(SimpleNamespace(s=None), {}, 0)
        writer.asked = str
        writer.told = lambda value: value
        chain = ['return']
        for n in range(40):
            chain = writer.tell_if(n, ['return'], chain)
        self.assertEqual(chain.count('endif'), 1)
        self.assertEqual(sum(s.startswith('elseif eval ') for s in chain), 39)
        later = writer.tell_if('first', ['return'], [*chain, 'after'])
        self.assertEqual(later[-2:], ['\tafter', 'endif'])
        self.assertEqual(later.count('else'), 1)

    def test_arithmetic_calls_have_distinct_numeric_temporaries(self):
        writer = telling.Writer(SimpleNamespace(s=None), {}, 0)
        die = ('random', 1, 6)
        formula = ('+', ('+', die, die), die)
        writer.value = lambda e: '(Call die)' if e == die else '(Call die) + (Call die) + (Call die)'
        text = writer.assign('fValue', formula)
        self.assertEqual(text[:-1], [f'let fOperand{i} := (Call die)' for i in range(3)])
        self.assertEqual(text[-1], 'let fValue := ((fOperand0 + fOperand1) + fOperand2)')
        self.assertEqual(text, writer.assign('fValue', formula))
        self.assertEqual(len(set(writer.more)), len(writer.more))


if __name__ == '__main__':
    unittest.main()
