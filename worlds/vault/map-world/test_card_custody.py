"""Synthetic inventory checks for the issued license, including Enter's aid-item restore.

Read the actual UDF branches with no game inputs. Event delivery, the feed
animation and the script compiler still require a live test.
"""
import ast
from pathlib import Path
import re
import unittest

from test_dial_step import press
from test_truck_inspection import number

ROOT = Path(__file__).with_name("begin")
CARD, BAG, KIOSK, TRAY = 0xA50, 0xB19, 0xA60, 0xA51
VAULT, LEVER, HANDLE, SLOT = 0x800, 0xA6B, 0xA6C, 0xA52


def script(name):
    return [line.partition(";")[0].strip() for line in (ROOT / (name + ".txt")).read_text("ascii").splitlines()]


MACHINE = script("LicenseMachine")
KEYS = script("LicenseDesk")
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
        self.angles = {}
        self.cell = VAULT
        self.transfers = 0
        self.added = 0
        self.flashes = 0

    def tick(self):
        self.run(RECOVER)
        self.run(ENTER)

    def run(self, lines=MACHINE, control=KIOSK, placed=0xA61):
        names = {"rWho": 20, "player": 20, "MenuMode": 0, "GetSecondsPassed": 0.016, "rMachine": placed}

        def step(match):
            if names["rCall"] != 'CompileScript "FCVault/DialStep.txt"':
                raise AssertionError(names["rCall"])
            data = {k: [self.state.get("*FCL" + k, 0)] for k in ("Points", "Mode", "Tested", "Reassign")}
            data["Draft"] = self.state["*FCLDraft"]
            result, writes = press(data, value(match[1]))
            for k, _ in writes:
                if k != "Draft":
                    self.state["*FCL" + k] = data[k][0]
            return str(result)

        def cards(match):
            if names[match[2]] != CARD or (match[1] == "rBag" and names["rBag"] != BAG):
                raise AssertionError(match[0])
            return str(self.inventory[match[1]])

        def value(expr):
            if expr.startswith("CompileScript "):
                return expr
            expr = expr.removeprefix("eval ")
            expr = expr.replace("rMachine.GetBaseForm", str(control))
            expr = expr.replace("player.GetParentCell", str(self.cell))
            expr = expr.replace("GetStage rQuest", "20")  # The driver's kit was collected before the reload.
            expr = expr.replace('BuildRef (GetModIndex "OpenNV.esp") ', '').replace("player.GetRace", "12")
            expr = re.sub(r'GetFormFromMod "OpenNV\.esp" "(\w+)"', lambda m: str(int(m[1], 16)), expr)
            expr = re.sub(r'player\.AuxVarGet(?:Flt|Ref) "([^"]+)"', lambda m: str(self.state.get(m[1], 0)), expr)
            expr = re.sub(r'player\.AuxVarSize "([^"]+)"', lambda m: str(int(m[1] in self.state)), expr)
            expr = re.sub(r'Call rCall (\w+)', step, expr)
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
            elif op in ("player.AuxVarSetFlt", "player.AuxVarSetRef"):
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
                    self.added += 1
            elif line == "rBag.RemoveItemTarget rCard player 1 1":
                if names["rBag"] != BAG or names["rCard"] != CARD or self.inventory != {"player": 0, "rBag": 1}:
                    raise AssertionError(self.inventory)
                self.transfers += 1
                if self.allow_pickup:
                    self.inventory["rBag"] -= 1
                    self.inventory["player"] += 1
            elif op == "rFlash.Enable":
                self.flashes += 1
            elif op == "rFlash.Disable":
                continue
            elif op == "rPiece.SetPos":
                continue
            elif op == "rMachine.Disable":
                self.collected = True
            elif op == "rPiece.SetAngle":
                self.angles[names["rPiece"]] = value(rest.removeprefix("X "))
            elif line == "Call rThing 4":
                self.state["*FCLMode"] = 4
            elif op == "MessageEx":
                self.hint = rest
            elif line not in ("Call rCases 0 0", "Call rCases 1 rBag", "Call rCases 4 rBag"):
                raise AssertionError(line)
        if len(active) != 1:
            raise AssertionError("Incomplete script block")


class CardCustody(unittest.TestCase):
    def test_recall_moves_the_single_card_only_on_pickup_even_across_reload(self):
        for origin in (1, 2):
            desk = Desk()
            desk.state.update(_FCTripOrigin=origin, _FCLPhotoData=["signed"], _FCLName="sample")
            desk.tick()  # Recover found no carried card and put one in the duffel.
            self.assertEqual(desk.inventory, {"player": 0, "rBag": 1})
            desk.run(control=LEVER, placed=HANDLE)
            desk.run(control=LEVER, placed=HANDLE)
            self.assertEqual(desk.state["_FCLTray"], 1)
            desk.run(control=TRAY, placed=SLOT)
            self.assertEqual(desk.transfers, 0)
            desk.state = {k: v for k, v in desk.state.items() if k.startswith("_")}
            desk.tick()
            self.assertEqual(desk.inventory, {"player": 0, "rBag": 1})
            desk.state["_FCLTray"] = 2
            desk.run(control=TRAY, placed=SLOT)
            desk.run(control=TRAY, placed=SLOT)
            desk.tick()
            self.assertEqual((desk.added, desk.transfers), (1, 1))
            self.assertEqual(desk.inventory, {"player": 1, "rBag": 0})
            self.assertEqual(desk.state["_FCLTray"], 0)
            self.assertFalse(desk.state.get("_FCLRecall"))
            self.assertEqual(desk.state["*FCLMode"], 4)
            self.assertEqual(desk.state["_FCLPhotoData"], ["signed"])
            self.assertEqual(desk.state["_FCLName"], "sample")

    def test_failed_recall_rolls_back_to_bag_and_allows_retry(self):
        desk = Desk(stored=1)
        for success in (False, True):
            desk.run(control=LEVER, placed=HANDLE)
            self.assertEqual(desk.state["_FCLTray"], 1)
            desk.state["_FCLTray"] = 2
            desk.allow_pickup = success
            desk.run(control=TRAY, placed=SLOT)
            desk.state.pop("*FCRecoveryReady", None)
            desk.tick()
            self.assertEqual(desk.state["_FCLTray"], 0)
            self.assertFalse(desk.state.get("_FCLRecall"))
            self.assertEqual(desk.added, 0)
            self.assertEqual(desk.inventory, {"player": int(success), "rBag": int(not success)})
            self.assertEqual(desk.state.get("*FCLMode", 0), 4 if success else 0)
        self.assertEqual(desk.transfers, 2)

    def test_no_recall_outside_the_signed_return_or_without_one_card(self):
        for key, value in (("_FCTripOrigin", 0), ("_FCDPacked", 0), ("_FCTripPhase", 7),
                           ("*FCLInspect", 1), ("*FCLMode", 4), ("cell", 0xD00), ("rBag", 2)):
            with self.subTest(key=key):
                desk = Desk(stored=1)
                if key == "cell":
                    desk.cell = value
                elif key == "rBag":
                    desk.inventory[key] = value
                else:
                    desk.state[key] = value
                desk.run(control=LEVER, placed=HANDLE)
                self.assertFalse(desk.state.get("_FCLRecall") or desk.state["_FCLTray"])
                self.assertEqual((desk.added, desk.transfers), (0, 0))

    def test_reset_then_lever_on_first_issue_and_at_arrival(self):
        for mode in (1, 3):
            edit = int(mode == 3)
            desk = Desk(held=edit)
            desk.state.update({"_FCTripPhase": 55 * edit, "_FCLIssued": edit, "*FCLMode": mode,
                               "*FCLPoints": 0, "*FCLDraft": [5] * 6 + [10], "*FCLTested": 1})
            if edit:
                desk.run(control=0xA76, placed=0xA77)
                self.assertNotIn("*FCLBusy", desk.state)
                desk.state["*FCLReassign"] = 1
                for control in (TRAY, KIOSK, 0xA74, 0xA72):
                    desk.run(control=control)
                    self.assertNotIn("*FCLBusy", desk.state)
            else:
                desk.state.update({"*FCLFace": 12, "*FCLPhotoState": 5, "*FCLApplicant": 1})
            desk.run(control=0xA76, placed=0xA77)
            self.assertEqual(desk.state["*FCLKey"], 7)
            desk.run(KEYS)
            self.assertEqual(desk.angles[0xA77], 12)
            self.assertEqual(desk.state["*FCLDraft"], [5] * 7)
            self.assertEqual(desk.state["*FCLPoints"], 5)
            desk.run()
            self.assertEqual(desk.state["*FCLBusy"], 0)
            desk.run(control=0xA6B, placed=0xA6C)
            desk.run(KEYS)
            self.assertEqual(desk.angles[0xA77], 0)
            self.assertEqual(desk.state["*FCLError"], 3)
            self.assertNotIn("*FCLSigning", desk.state)
            self.assertNotIn("*FCLConfirm", desk.state)
            for i in range(5):
                desk.state.update({"*FCLKey": i, "*FCLBusy": 3})
                desk.run(KEYS)
            self.assertEqual(desk.state["*FCLDraft"], [6] * 5 + [5] * 2)
            # A stale "ready" flag and empty bank cannot authorize a short draft.
            desk.state["*FCLDraft"][-1] = 4
            desk.run(control=0xA6B, placed=0xA6C)
            desk.run(KEYS)
            self.assertEqual(desk.state["*FCLError"], 3)
            self.assertNotIn("*FCLSigning", desk.state)
            self.assertNotIn("*FCLConfirm", desk.state)
            desk.state["*FCLDraft"][-1] = 5
            desk.run(control=0xA6B, placed=0xA6C)
            desk.run(KEYS)
            self.assertEqual(desk.state["_FCLTray"], 0)
            self.assertEqual(sum(desk.inventory.values()), edit)
            self.assertEqual(desk.angles[0xA6C], -46)
            if edit:
                self.assertEqual(desk.state["*FCLConfirm"], 1)
                self.assertNotIn("*FCLSigning", desk.state)
                self.assertNotIn("*FCLPhoto", desk.state)
                desk.run(control=0xA76, placed=0xA77)
                desk.run(KEYS)
                self.assertEqual(desk.angles[0xA6C], 0)
                self.assertEqual(desk.state["*FCLPoints"], 0)
            else:
                self.assertEqual(desk.state["*FCLSigning"], 1)
                self.assertEqual(desk.state["*FCLPhoto"], 2)

    def test_no_camera_or_two_bad_pictures_still_print_a_license(self):
        """photo: whether the request is still waiting when the face menu closes. state: what the camera said."""
        for name, tries, signed in (("no camera", [(1, 0)], True), ("bad twice", [(0, -1), (0, -1)], True),
                                    ("bad once", [(0, -1)], False), ("bad, then good", [(0, -1), (0, 1)], True)):
            with self.subTest(name):
                desk = Desk()
                desk.state.update({"_FCTripPhase": 0, "_FCLIssued": 0, "*FCLMode": 1, "*FCLPoints": 0,
                                   "*FCLDraft": [5] * 6 + [10], "*FCLTested": 1, "*FCLApplicant": 1})
                for photo, state in tries:
                    desk.state.update({"*FCLNative": 12, "*FCLPhoto": photo, "*FCLPhotoState": state, "*FCLError": 0})
                    desk.run(KEYS)
                    self.assertEqual(desk.state["*FCLNative"], 0)
                self.assertEqual(desk.state["*FCLError"], 0 if signed else 2)
                self.assertEqual(desk.flashes, int(tries[-1][1] == 1))
                self.assertEqual(bool(desk.state.get("*FCLNoCamera")), signed and tries[-1][1] != 1)
                desk.state["*FCLBusy"] = 4
                desk.run(KEYS)
                self.assertEqual(desk.state.get("*FCLSigning", 0), int(signed))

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
