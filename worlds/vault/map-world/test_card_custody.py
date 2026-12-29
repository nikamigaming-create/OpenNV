"""Synthetic inventory checks for the issued license, including Enter's aid-item restore.

Read the actual UDF branches with no game inputs. Event delivery, the feed
animation and the script compiler still require a live test.
"""
import ast
from pathlib import Path
import re
import unittest

from test_truck_inspection import number

ROOT = Path(__file__).with_name("begin")
CARD, BAG, KIOSK, TRAY = 0xA50, 0xB19, 0xA60, 0xA51


def script(name):
    return [line.partition(";")[0].strip() for line in (ROOT / (name + ".txt")).read_text("ascii").splitlines()]


MACHINE = script("LicenseMachine")
RECOVER = script("Recover")
RECOVER = RECOVER[:RECOVER.index("Call rCases 3 0")]
ENTER = script("Enter")
ENTER = ENTER[ENTER.index('if player.AuxVarGetFlt "*FCLInspect" && MenuMode == 0'):ENTER.index("Call rThing 4") + 2]


class Desk:
    def __init__(self, held=0, stored=0, tray=0):
        self.inventory = {"player": held, "rBag": stored}
        self.state = {"_FCLIssued": 1, "_FCLTray": tray, "_FCTripOrigin": 1, "_FCDPacked": 1, "*FCKit": 4}
        self.hint = ""
        self.collected = False
        self.allow_pickup = True

    def tick(self):
        self.run(RECOVER)
        self.run(ENTER)

    def run(self, lines=MACHINE, control=KIOSK):
        names = {"rWho": 20, "player": 20, "MenuMode": 0, "GetSecondsPassed": 0.016}

        def cards(match):
            if names[match[2]] != CARD or (match[1] == "rBag" and names["rBag"] != BAG):
                raise AssertionError(match[0])
            return str(self.inventory[match[1]])

        def value(expr):
            if expr.startswith("CompileScript "):
                return expr
            expr = expr.removeprefix("eval ")
            expr = expr.replace("rMachine.GetBaseForm", str(control))
            expr = re.sub(r'GetFormFromMod "OpenNV\.esp" "(\w+)"', lambda m: str(int(m[1], 16)), expr)
            expr = re.sub(r'player\.AuxVarGetFlt "([^"]+)"', lambda m: str(self.state.get(m[1], 0)), expr)
            expr = re.sub(r"IsReference rBag", lambda m: str(int(names["rBag"] == BAG)), expr)
            expr = re.sub(r"IsFormValid rCard", lambda m: str(int(names["rCard"] == CARD)), expr)
            expr = re.sub(r"(rBag|player)\.GetItemCount (\w+)", cards, expr)
            expr = re.sub(r"!(?!=)", " not ", expr).replace("&&", " and ").replace("||", " or ")
            return number(ast.parse(expr.strip(), mode="eval").body, names)

        active, taken = [True], []
        for line in lines:
            op, _, rest = line.partition(" ")
            if op in ("", "begin", "int", "ref", "float"):
                continue
            if op == "if":
                active.append(bool(active[-1] and value(rest)))
                taken.append(active[-1])
            elif op in ("elseif", "else"):
                active[-1] = bool(active[-2] and not taken[-1] and (op == "else" or value(rest)))
                taken[-1] |= active[-1]
            elif op == "endif":
                active.pop()
                taken.pop()
            elif not active[-1]:
                continue
            elif op in ("return", "end"):
                return
            elif op == "let":
                key, rhs = rest.split(" := ")
                names[key] = value(rhs)
            elif op == "player.AuxVarSetFlt":
                key, rhs = rest.split(" ", 1)
                self.state[key.strip('"')] = value(rhs)
            elif op == "player.AuxVarErase":
                self.state.pop(rest.strip('"'), None)
            elif op in ("rBag.AddItem", "player.AddItem"):
                owner = op.partition(".")[0]
                item, count, silent = rest.split()
                if names[item] != CARD or (count, silent) != ("1", "1"):
                    raise AssertionError(line)
                if owner == "rBag" or self.allow_pickup:
                    self.inventory[owner] += 1
            elif op == "rMachine.Disable":
                self.collected = True
            elif line == "Call rThing 4":
                self.state["*FCLMode"] = 4
            elif op == "MessageEx":
                self.hint = rest
            elif line not in ("Call rCases 0 0", "Call rCases 1 rBag", "Call rCases 4 rBag"):
                raise AssertionError(line)
        if len(active) != 1:
            raise AssertionError("Incomplete script block")


class CardCustody(unittest.TestCase):
    def test_unsigned_driver_cannot_collect_a_stale_print(self):
        desk = Desk(tray=2)
        desk.state["_FCLIssued"] = 0
        desk.run(control=TRAY)
        self.assertFalse(desk.collected)
        desk.state["_FCLTray"] = 0
        desk.tick()
        self.assertEqual(sum(desk.inventory.values()), 0)

    def test_inventory_inspection_and_consumption_on_first_tick(self):
        for held in (0, 1):
            desk = Desk(held)
            desk.state["*FCLInspect"] = 1
            desk.run()
            desk.tick()
            self.assertEqual(desk.inventory, {"player": 1, "rBag": 0})
            self.assertEqual(desk.state["_FCLTray"], 0)
            self.assertEqual(desk.state["*FCLMode"], 4)
            desk.run()
            self.assertNotIn("*FCLInspect", desk.state)

    def test_in_progress_review_never_requests_another_card(self):
        for mode in (2, 3, 4):
            desk = Desk()
            desk.state["*FCLMode"] = mode
            desk.tick()
            desk.run()
            self.assertEqual(sum(desk.inventory.values()), 0)
            self.assertEqual(desk.state["_FCLTray"], 0)
            self.assertEqual(desk.state["*FCLMode"], mode)

    def test_one_recovery_in_the_duffel_and_no_remote_reprint(self):
        desk = Desk()
        desk.tick()
        desk.state.pop("*FCRecoveryReady")
        desk.tick()
        desk.run()
        self.assertEqual(desk.inventory, {"player": 0, "rBag": 1})
        self.assertEqual(desk.state["_FCLTray"], 0)
        self.assertIn("duffel", desk.hint)
        desk.inventory = {"player": 1, "rBag": 0}
        desk.run()
        desk.tick()
        self.assertEqual(desk.state["*FCLMode"], 4)
        self.assertEqual(sum(desk.inventory.values()), 1)

    def test_bag_or_outstanding_print_wins_over_stale_aid_callback(self):
        for ready in (0, 1):
            for stored, tray in ((1, 0), (0, 1), (0, 2)):
                desk = Desk(stored=stored, tray=tray)
                desk.state.update({"*FCLInspect": 1, "*FCRecoveryReady": ready})
                desk.tick()
                self.assertEqual(desk.inventory, {"player": 0, "rBag": stored})
                self.assertEqual(desk.state["_FCLTray"], tray)
                self.assertNotIn("*FCLInspect", desk.state)

    def test_genuine_loss_reprints_only_once_and_requires_pickup(self):
        desk = Desk()
        desk.state["*FCRecoveryReady"] = 1
        desk.run()
        desk.run()
        desk.tick()
        desk.run(control=TRAY)
        self.assertEqual(desk.state["_FCLTray"], 1)
        self.assertEqual(sum(desk.inventory.values()), 0)
        desk.state["_FCLTray"] = 2
        desk.allow_pickup = False
        desk.run(control=TRAY)
        self.assertFalse(desk.collected)
        self.assertEqual(desk.state["_FCLTray"], 2)
        desk.allow_pickup = True
        desk.run(control=TRAY)
        desk.run(control=TRAY)
        desk.tick()
        self.assertTrue(desk.collected)
        self.assertEqual(desk.state["_FCLTray"], 0)
        self.assertEqual(desk.inventory, {"player": 1, "rBag": 0})
        self.assertEqual(desk.state["*FCLMode"], 4)

    def test_original_found_during_print_no_copy_and_no_confiscation(self):
        desk = Desk(stored=1, tray=2)
        desk.run(control=TRAY)
        self.assertFalse(desk.collected)
        self.assertEqual(desk.inventory, {"player": 0, "rBag": 1})
        desk.inventory = {"player": 1, "rBag": 0}
        desk.run(control=TRAY)
        self.assertTrue(desk.collected)
        self.assertEqual(desk.inventory, {"player": 1, "rBag": 0})

    def test_existing_duplicates_block_issue_and_collection_without_removal(self):
        for held, stored in ((2, 0), (1, 1), (0, 2)):
            for tray in (0, 2):
                desk = Desk(held, stored, tray)
                desk.tick()
                desk.run(control=TRAY if tray else KIOSK)
                self.assertEqual(desk.inventory, {"player": held, "rBag": stored})
                self.assertEqual(desk.state["_FCLTray"], tray)
                self.assertNotIn("*FCLInspect", desk.state)
                self.assertFalse(desk.collected)
                self.assertIn("Duplicate", desk.hint)


if __name__ == "__main__":
    unittest.main()
