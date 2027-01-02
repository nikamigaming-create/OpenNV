"""Exercise the actual return and placement UDFs against synthetic cells.

No game inputs. The controls, timer, road odometer and cell transfers are
supplied here. Only the running game can prove those or NVSE compilation.
"""
import ast
from math import cos, dist, radians, sin
import re
import unittest

from test_truck_inspection import DOOR, GRILLE, HOME, PLAYER, REAR, ROOT, Truck, number

MARKER, CAB, ROAD, STOP, YARD = 0xB1A, 0xA01, 0xA00, 0xD00, 0x19B0
TRUCK, BODY = 0x1901, 0x1960
PIECES = set(range(BODY, BODY + 11))
SCRIPTS = {
    name: [s.partition(";")[0].strip() for s in (ROOT / (name + ".txt")).read_text("ascii").splitlines()]
    for name in ("Recover", "TruckBody", "TruckReturn")
}


class Journey(Truck):
    def __init__(self, origin=1, fault=0):
        super().__init__(fault)
        self.aux.update(_FCTripOrigin=origin, _FCDPacked=1, _FCLIssued=1, _FCDGoal=HOME)
        self.stage = 40
        self.seconds = 1 / 60
        self.menu = self.locked = self.combat = self.activate = False
        self.moves = []
        self.blocked = set()
        self.ready = True
        self.controls = []
        self.key_events = []
        self.finishes = 0
        self.cells = {PLAYER: 11, MARKER: 11, HOME: STOP, YARD: STOP, CAB: ROAD}
        self.cells.update(dict.fromkeys(PIECES, 17))
        self.hidden = PIECES.copy()
        self.points = dict.fromkeys(self.cells, (0, 0, 0))
        self.points.update({MARKER: (300, 90, -18), HOME: (1500, -300, 20), YARD: (1280, -1300, -4)})
        self.angles = dict.fromkeys(self.cells, 0)

    def tick(self, times=1):
        for _ in range(times):
            self.run("Recover")

    def drive(self):
        self.tick(6)
        self.points[PLAYER] = self.points[DOOR]
        self.use(DOOR)
        self.choose(0)
        self.tick(2)

    def run(self, name, *args):
        if name not in SCRIPTS:
            return super().run(name, *args)
        scope = {"player": PLAYER, "GetSecondsPassed": self.seconds, "MenuMode": self.menu}
        result = 0

        def query(match):
            item = scope[match[1]]
            field = match[2]
            if field == "GetParentWorldspace":
                return int(self.cells[item] in (11, 12))
            if field == "GetParentCell":
                return self.cells[item]
            if field == "GetBaseForm":
                return self.base[item]
            if field == "GetDisabled":
                return int(item in self.hidden)
            if field == "GetAngle Z":
                return self.angles[item]
            return self.points[item]["XYZ".index(field[-1])]

        def value(text):
            text = text.removeprefix("eval ")
            if text.startswith("Call "):
                _, handle, *params = text.split()
                inputs = [value(p) for p in params]
                if scope[handle] != "DriverQuests":
                    return self.run(scope[handle], *inputs)
                if inputs[0] in (0, 11):
                    self.key_events.append(tuple(inputs))
                if inputs[0] != 9:
                    return 0
                if inputs[1] != HOME or self.stage not in (40, 45):
                    raise AssertionError((inputs, self.stage))
                self.finishes += 1
                if 9 in self.reject:
                    return 0
                if self.ready:
                    self.stage = 50
                return 50
            if text.startswith("CompileScript "):
                return re.fullmatch(r'CompileScript "FCVault/(\w+)\.txt"', text)[1]
            if text.startswith("GetFormFromMod "):
                return int(re.fullmatch(r'GetFormFromMod "OpenNV\.esp" "(\w+)"', text)[1], 16)
            if text == 'GetModIndex "OpenNV.esp"':
                return 1
            if text.startswith("BuildRef iPkg "):
                return value(text.removeprefix("BuildRef iPkg "))
            if text in ("cos fYaw", "sin fYaw"):
                return (cos if text.startswith("cos") else sin)(radians(scope["fYaw"]))
            text = re.sub(r'player\.AuxVarGet(?:Ref|Flt) "([^"]+)"', lambda m: str(self.aux.get(m[1], 0)), text)
            text = re.sub(r"IsReference (\w+)", lambda m: str(int(scope[m[1]] in self.cells)), text)
            text = re.sub(r"IsFormValid (\w+)", lambda m: str(int(bool(scope[m[1]]))), text)
            text = re.sub(r"GetStage (\w+)", lambda m: str(self.stage if scope[m[1]] == TRUCK else 20), text)
            text = re.sub(r"GetQuestCompleted (\w+)", lambda m: str(int(self.stage == 50)), text)
            text = re.sub(r"player.GetDistance (\w+)",
                          lambda m: str(dist(self.points[PLAYER], self.points[scope[m[1]]])), text)
            text = re.sub(r"(\w+)\.(GetParentWorldspace|GetParentCell|GetBaseForm|GetDisabled|GetPos [XYZ]|GetAngle Z)",
                          lambda m: str(query(m)), text)
            text = re.sub(r"abs (\w+)", lambda m: str(abs(scope[m[1]])), text)
            text = re.sub(r"cos (\w+)", lambda m: str(cos(radians(scope[m[1]]))), text)
            for command, v in {
                "GetPlayerControlsDisabled 1 0 0 0 0 0 0": self.locked,
                "player.IsInCombat": self.combat, "IsControlPressed 5": self.activate,
                "player.GetItemCount rKey": self.key, "rBag.GetItemCount rKey": self.bag,
                "player.GetItemCount rCard": 1, "player.GetHeadingAngle rYard": 0,
            }.items():
                text = text.replace(command, str(int(v)))
            text = re.sub(r"!(?!=)", " not ", text).replace("&&", " and ").replace("||", " or ")
            return number(ast.parse(text.strip(), mode="eval").body, scope)

        active, taken = [True], []
        lines = SCRIPTS[name]
        cursor = loop = 0
        for _ in range(2000):
            line = lines[cursor]
            cursor += 1
            op, _, rest = line.partition(" ")
            if not op:
                continue
            if op in ("int", "float", "ref"):
                scope[rest] = 0
            elif op == "begin":
                scope.update(zip(re.findall(r"\w+", rest.partition("{")[2]), args, strict=True))
            elif op == "if":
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
            elif op == "while":
                loop = cursor - 1
                if not value(rest):
                    cursor = lines.index("loop", cursor) + 1
            elif op == "loop":
                cursor = loop
            elif op in ("return", "end"):
                return result
            elif op == "let":
                var, assign, expression = rest.split(" ", 2)
                v = value(expression)
                if assign == "+=":
                    v = scope[var] + v
                elif assign == "-=":
                    v = scope[var] - v
                elif assign != ":=":
                    raise AssertionError(line)
                scope[var] = int(v) if var.startswith("i") else v
            elif op == "Call":
                value(line)
            elif op == "SetFunctionValue":
                result = value(rest)
            elif op == "player.AuxVarErase":
                self.aux.pop(rest.strip('"'), None)
            elif op == "player.AuxVarSetFlt":
                key, rhs = rest.split(" ", 1)
                self.aux[key.strip('"')] = value(rhs)
            elif op == "MessageBoxExAlt":
                self.dialog = re.fullmatch(r'rPick "([^"]+)"', rest)[1].split("|")
            elif op == "MessageEx":
                self.hint = rest.split('"')[1]
            elif op in ("DisablePlayerControls", "EnablePlayerControls"):
                if rest != "1 0 0 0 0 0 0":
                    raise AssertionError(line)
                self.locked = op.startswith("Disable")
                self.controls.append(self.locked)
            elif op in ("player.SetAngle", "ToggleFirstPerson"):
                pass
            elif op in ("player.MoveTo", "rThing.MoveTo"):
                item = scope[op.partition(".")[0]]
                anchor, *offset = rest.split()
                target = scope[anchor]
                self.moves.append((item, target))
                if target not in self.blocked:
                    self.cells[item] = self.cells[target]
                    delta = [value(x) for x in offset] if offset else [0, 0, 0]
                    self.points[item] = tuple(a + b for a, b in zip(self.points[target], delta, strict=True))
            elif op == "rThing.SetAngleEx":
                self.angles[scope["rThing"]] = value(rest.split()[-1])
            elif op == "rThing.SetPosEx":
                self.points[scope["rThing"]] = tuple(value(v) for v in re.findall(r"\([^()]*\)", rest))
            elif op == "rThing.Enable":
                self.hidden.remove(scope["rThing"])
            elif op == "rThing.Disable":
                self.hidden.add(scope["rThing"])
            else:
                raise AssertionError(line)
        raise AssertionError("UDF did not return")


class Recovery(unittest.TestCase):
    def test_key_changes_reported_once_after_menu_or_load(self):
        j = Journey()
        j.tick(8)
        self.assertEqual(j.key_events, [(0, 0)])
        j.menu = True
        j.key, j.bag = 0, 1
        j.tick(8)
        self.assertEqual(j.key_events, [(0, 0)])
        j.menu = False
        j.tick(8)
        self.assertEqual(j.key_events, [(0, 0), (11, 0xB19)])
        j.reload()
        j.tick(8)
        self.assertEqual(j.key_events, [(0, 0), (11, 0xB19), (0, 0)])
        j.key, j.bag = 1, 0
        j.tick(8)
        self.assertEqual(j.key_events, [(0, 0), (11, 0xB19), (0, 0), (11, 0xB19)])

    def test_repair_then_save_before_the_body_updates(self):
        for fault in range(5):
            with self.subTest(fault=fault):
                j = Journey(origin=1 if fault < 3 else 2, fault=fault)
                j.stage = 30
                j.aux["_FCDGoal"] = DOOR
                j.aux["_FCTruckWork"] = fault * 10 + 2
                j.tick(6)
                self.assertEqual(j.aux["_FCTruckParked"], 6 + (fault >= 3))
                j.use(GRILLE)
                j.repair = 100
                j.choose(fault % 2)
                j.reload()
                self.assertEqual(j.aux["_FCTruckParked"], 0)
                j.tick(6)
                self.assertEqual(j.aux["_FCTruckParked"], 6)
                self.assertEqual(PIECES - j.hidden, {BODY, DOOR, GRILLE, REAR, BODY + 4, BODY + 9})
                self.assertEqual(j.stage, 45 if fault % 2 else 40)
                before = j.moves.copy()
                j.reload()
                j.tick(6)
                self.assertEqual(j.moves, before)

    def test_stale_placement_and_split_exterior_cells(self):
        j = Journey(fault=2)
        j.tick(6)
        for change in ("old damage", "disabled", "wrong world", "offset", "heading"):
            with self.subTest(change=change):
                if change == "old damage":
                    j.aux["_FCTruckState"] = 0
                elif change == "disabled":
                    j.hidden.add(GRILLE)
                elif change == "wrong world":
                    j.cells[DOOR] = 13
                elif change == "offset":
                    j.points[REAR] = j.points[MARKER]
                else:
                    j.angles[DOOR] = 25
                j.moves.clear()
                j.reload()
                j.tick(6)
                # Only the piece that is wrong, and one that stands in its place is only turned and shown.
                self.assertEqual(len(j.moves), change not in ("disabled", "heading"))
                self.assertEqual(j.aux["_FCTruckParked"], 6)
        j.cells[REAR] = 12
        j.angles[DOOR] = -10
        j.moves.clear()
        j.reload()
        j.tick(6)
        self.assertFalse(j.moves)
        j.base[GRILLE] = 0
        j.reload()
        j.tick(6)
        self.assertFalse(j.moves)
        self.assertEqual(j.aux["_FCTruckParked"], 0)

    def test_reject_bad_departures_and_preserve_an_existing_lock(self):
        for invalid in ({"key": 0}, {"key": 2}, {"bag": 1}, {"locked": True}, {"combat": True}, {"stage": 30}):
            j = Journey()
            j.tick(6)
            j.points[PLAYER] = j.points[DOOR]
            j.aux["*FCTruckGo"] = 1
            vars(j).update(invalid)
            j.tick()
            self.assertNotIn("_FCTruckDrive", j.aux)
            self.assertFalse(j.controls)
            self.assertEqual(j.locked, invalid.get("locked", False))

    def test_failed_cab_move_unlocks_only_after_elapsed_game_time(self):
        j = Journey()
        j.blocked.add(CAB)
        j.drive()
        j.menu = True
        j.tick(30)
        j.menu = False
        j.seconds = 0
        j.tick(30)
        self.assertEqual(j.controls, [True])
        j.seconds = 1 / 60
        j.tick(21)
        self.assertEqual(j.controls, [True, False])
        self.assertNotIn("_FCTruckDrive", j.aux)
        self.assertEqual(j.stage, 40)
        self.assertEqual(j.cells[PLAYER], 11)

    def test_stopped_activation_and_dead_throttle_return_to_the_door(self):
        for origin in (1, 2):
            j = Journey(origin)
            j.drive()
            j.activate = True
            j.tick(7)
            self.assertEqual(j.dialog[-1], "Park and get out")
            j.choose(0)
            j.tick()
            self.assertEqual(j.aux["_FCTruckDrive"], 2)
            j.activate = False
            j.tick(73)
            j.choose(1)
            j.tick()
            self.assertEqual(j.aux["_FCTruckDrive"], 5)
            j.reload()
            j.tick()
            self.assertEqual(j.cells[PLAYER], 11)
            self.assertLess(dist(j.points[DOOR], j.points[PLAYER]), 130)
            self.assertFalse(j.locked)
            self.assertEqual(j.stage, 40)
            self.assertNotIn("_FCTruckDrive", j.aux)
            self.assertNotIn("_FCTruckRun", j.aux)
            j.drive()
            self.assertEqual(j.aux["_FCTruckDrive"], 2)

    def test_deferred_park_choice_rechecks_speed(self):
        j = Journey()
        j.drive()
        j.activate = True
        j.tick(7)
        j.choose(1)
        j.aux["*FCRoadSpeed"] = 100
        j.tick(10)
        self.assertNotIn("*FCTruckPark", j.aux)
        self.assertNotIn("*FCTruckOffer", j.aux)
        self.assertEqual(j.cells[PLAYER], ROAD)
        self.assertTrue(j.locked)

    def test_failed_home_transfer_can_park_without_quest_credit(self):
        j = Journey()
        j.drive()
        j.blocked.add(HOME)
        j.aux["_FCTruckRun"] = 8500
        j.tick(20)
        self.assertEqual(j.dialog[-1], "Park and get out")
        self.assertEqual(j.moves.count((PLAYER, HOME)), 1)
        j.choose(1)
        j.tick(2)
        self.assertEqual(j.stage, 40)
        self.assertEqual(j.cells[PLAYER], 11)
        self.assertFalse(j.locked)
        self.assertFalse(j.finishes)

    def test_resume_both_routes_retry_only_the_handoff_and_never_duplicate(self):
        for stage in (40, 45):
            j = Journey()
            j.stage = stage
            j.drive()
            j.aux["_FCTruckRun"] = 8499
            j.reload()
            j.locked = False
            j.tick(4)
            self.assertTrue(j.locked)
            self.assertEqual(j.cells[PLAYER], ROAD)
            self.assertEqual(j.aux["_FCTruckRun"], 8499)
            j.menu = True
            j.aux["_FCTruckRun"] = 8500
            j.tick(3)
            self.assertTrue(j.locked)
            j.menu = False
            j.tick()
            self.assertFalse(j.locked)
            self.assertEqual(j.cells[PLAYER], STOP)
            j.key = 0
            j.tick(8)
            self.assertFalse(j.finishes)
            self.assertEqual(j.cells[DOOR], 11)
            j.key = 1
            j.reject.add(9)
            j.tick(7)
            self.assertEqual(j.aux["_FCTruckDrive"], 4)
            self.assertEqual(j.cells[DOOR], STOP)
            before = j.moves.copy()
            j.reload()
            j.tick(6)
            j.reject.clear()
            j.ready = False
            j.tick(3)
            self.assertEqual(j.aux["_FCTruckDrive"], 4)
            self.assertNotIn("back in the yard", j.hint)
            self.assertGreater(j.finishes, 2)
            j.ready = True
            j.tick()
            self.assertNotIn("_FCTruckDrive", j.aux)
            self.assertEqual(j.stage, 50)
            self.assertIn("back in the yard", j.hint)
            count = j.finishes
            j.reload()
            j.tick(4)
            self.assertEqual(j.finishes, count)
            self.assertEqual(j.moves, before)

    def test_failed_yard_placement_never_credits_attempted_moves(self):
        j = Journey()
        j.drive()
        j.blocked.add(YARD)
        j.aux["_FCTruckRun"] = 8600
        j.tick(14)
        self.assertEqual(j.aux["_FCTruckDrive"], 3)
        self.assertFalse(j.finishes)
        self.assertEqual(j.stage, 40)
        self.assertEqual(j.moves.count((DOOR, YARD)), 1)
        j.blocked.clear()
        j.tick(25)
        self.assertEqual(j.moves.count((DOOR, YARD)), 2)
        self.assertEqual(j.stage, 50)
        self.assertEqual(j.finishes, 1)

    def test_a_driver_who_walks_on_while_arriving_is_home(self):
        for spot in ((1500, -20, 0), (1500, 1500, 0)):
            j = Journey()
            j.drive()
            j.aux["_FCTruckRun"] = 8600
            while j.cells[PLAYER] != STOP:
                j.tick()
            j.points[PLAYER] = spot
            j.tick(5)
            self.assertEqual((j.stage, j.finishes), (50, 1))
            self.assertNotIn("_FCTruckDrive", j.aux)

    def test_the_truck_never_lands_on_the_driver(self):
        j = Journey()
        j.drive()
        j.aux["_FCTruckRun"] = 8600
        while j.cells[PLAYER] != STOP:
            j.tick()
        j.points[PLAYER] = j.points[YARD]
        j.tick(10)
        self.assertNotEqual(j.cells[DOOR], STOP)
        self.assertFalse(j.finishes)
        j.points[PLAYER] = (1280, -700, 0)
        j.tick(5)
        self.assertEqual((j.stage, j.finishes), (50, 1))

    def test_load_after_placement_away_from_home_and_late_quest_completion(self):
        j = Journey()
        j.drive()
        j.aux["_FCTruckRun"] = 8500
        j.tick(4)                                               # out of the picture, down in the yard, and there to be seen, each on its own tick
        self.assertEqual(j.cells[DOOR], STOP)
        before = j.moves.copy()
        j.reload()
        j.points[PLAYER] = j.points[YARD]
        j.tick(5)
        self.assertFalse(j.finishes)
        j.points[PLAYER] = j.points[HOME]
        j.aux["_FCDGoal"] = DOOR
        j.tick(5)
        self.assertFalse(j.finishes)
        j.aux["_FCDGoal"] = HOME
        j.ready = False
        j.tick()
        self.assertEqual(j.aux["_FCTruckDrive"], 4)
        j.stage = 50
        j.tick()
        self.assertNotIn("_FCTruckDrive", j.aux)
        self.assertEqual(j.moves, before)
        self.assertEqual(j.finishes, 1)

    def test_blocked_parking_offers_a_new_exit_and_repairs_missing_controls(self):
        j = Journey()
        j.drive()
        j.blocked.add(MARKER)
        j.hidden.add(DOOR)
        j.activate = True
        j.tick(7)
        j.choose(1)
        j.tick(20)
        self.assertTrue(j.locked)
        self.assertEqual(j.dialog[-1], "Park and get out")
        j.blocked.clear()
        j.choose(1)
        j.tick(5)
        self.assertFalse(j.locked)
        self.assertNotIn(DOOR, j.hidden)
        self.assertEqual(j.aux["_FCTruckParked"], 6)
        self.assertEqual(j.cells[PLAYER], j.cells[DOOR])
        self.assertFalse(j.finishes)


if __name__ == "__main__":
    unittest.main()
