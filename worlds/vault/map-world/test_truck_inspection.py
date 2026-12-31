"""Exercise the two Fleet 77 scripts with synthetic references and a quest stub.

No game inputs. These checks cover the UDF branches, not NVSE compilation,
the in-game interaction ray, the road controller or the physical handoff.
"""
import ast
import operator
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).with_name("begin")
PLAYER, DOOR, GRILLE, REAR, HOME, BAG = 0x14, 0x1961, 0x1962, 0x1963, 0x2101, 0xB19
PARTS = {DOOR: 0x1941, GRILLE: 0x1942, REAR: 0x1943}
SKILL = (0, 20, 45, 25, 30)
SCRIPTS = {name: (ROOT / (name + ".txt")).read_text("ascii").splitlines()
           for name in ("TruckInspect", "TruckPick")}


def number(node, local):
    """Evaluate only the arithmetic and comparisons used by the two UDFs."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        return local[node.id]
    if isinstance(node, ast.BoolOp):
        test = all if isinstance(node.op, ast.And) else any
        return test(number(x, local) for x in node.values)
    if isinstance(node, ast.UnaryOp):
        return {ast.Not: operator.not_, ast.USub: operator.neg}[type(node.op)](number(node.operand, local))
    if isinstance(node, ast.BinOp):
        fn = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.LShift: lambda a, b: int(a) << int(b), ast.BitAnd: lambda a, b: int(a) & int(b)}[type(node.op)]
        return fn(number(node.left, local), number(node.right, local))
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        fn = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
              ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}[type(node.ops[0])]
        return fn(number(node.left, local), number(node.comparators[0], local))
    raise AssertionError(ast.dump(node))


class Truck:
    def __init__(self, fault):
        self.aux = {"_FCTruckState": fault, "_FCTruckHome": HOME, "_FCDGoal": DOOR}
        self.base = PARTS.copy()
        self.events, self.reject, self.hidden = [], set(), set()
        self.stage, self.key, self.bag, self.repair = 20, 1, 0, 0
        self.cell, self.world, self.interior = 11, 12, 0
        self.distance, self.front, self.back, self.length = 120, 178, 302, 452
        self.dialog = []
        self.hint = ""

    def event(self, action, target):
        required, goal, after = {6: (20, DOOR, 30), 7: (30, HOME, 40), 8: (30, HOME, 45)}[action]
        if (self.stage, target, self.aux["_FCDGoal"], self.key, self.bag) != (required, goal, DOOR, 1, 0):
            raise AssertionError((action, target, self.stage, self.aux))
        self.events.append((action, target))
        if action in self.reject:
            return 0
        self.stage = after
        self.aux["_FCDGoal"] = target
        return after

    def use(self, part, who=PLAYER):
        self.dialog, self.hint = [], ""
        return self.run("TruckInspect", part, who)

    def choose(self, index):
        self.dialog, self.hint = [], ""
        self.run("TruckPick", index)
        for name in ("*FCTruckTicket", "*FCTruckPart", "*FCTruckCheck"):
            if name in self.aux:
                raise AssertionError(name)

    def reload(self):
        self.aux = {k: v for k, v in self.aux.items() if k.startswith("_")}

    def run(self, name, *args):
        local = {"player": PLAYER}
        result = 0

        def value(expr):
            expr = expr.removeprefix("eval ")
            if expr.startswith("Call "):
                _, script, *params = expr.split()
                inputs = [value(arg) for arg in params]
                if local[script] == "DriverQuests":
                    return self.event(*inputs)
                return self.run(local[script], *inputs)
            if expr.startswith("CompileScript "):
                return re.fullmatch(r'CompileScript "FCVault/(DriverQuests|TruckPick|TruckInspect)\.txt"', expr)[1]
            if expr.startswith("GetFormFromMod "):
                return int(re.fullmatch(r'GetFormFromMod "OpenNV\.esp" "(\w+)"', expr)[1], 16)
            expr = re.sub(r'player\.AuxVarGet(?:Ref|Flt) "([^"]+)"', lambda m: str(self.aux.get(m[1], 0)), expr)
            expr = re.sub(r'player\.AuxVarSize "([^"]+)"', lambda m: str(int(m[1] in self.aux)), expr)
            expr = re.sub(r'IsReference (\w+)', lambda m: str(int(local[m[1]] in (*PARTS, HOME, BAG))), expr)
            expr = re.sub(r'IsFormValid (\w+)', lambda m: str(int(bool(local[m[1]]))), expr)
            if "rKey" in expr and local["rKey"] != 0x1902:
                raise AssertionError("Wrong ignition key")
            if "rQuest" in expr and local["rQuest"] != 0x1901:
                raise AssertionError("Wrong recovery quest")
            for cmd, v in {
                "rPart.GetBaseForm": self.base.get(local.get("rPart"), 0),
                "player.GetParentCell": self.cell, "rPart.GetParentCell": 11,
                "player.GetParentWorldspace": self.world, "rPart.GetParentWorldspace": 12,
                "player.IsInInterior": self.interior, "player.GetDistance rPart": self.distance,
                "rDoor.GetDistance rEngine": self.front, "rDoor.GetDistance rRear": self.back,
                "rEngine.GetDistance rRear": self.length, "GetQuestCompleted rQuest": self.stage == 50,
                "GetStage rQuest": self.stage, "player.GetItemCount rKey": self.key,
                "rBag.GetItemCount rKey": self.bag, "player.GetAV Repair": self.repair,
                "rDoor.GetDisabled": DOOR in self.hidden, "rEngine.GetDisabled": GRILLE in self.hidden,
                "rRear.GetDisabled": REAR in self.hidden,
            }.items():
                expr = expr.replace(cmd, str(int(v)))
            expr = re.sub(r"!(?!=)", " not ", expr).replace("&&", " and ").replace("||", " or ")
            return number(ast.parse(expr.strip(), mode="eval").body, local)

        active, taken = [True], []
        for raw in SCRIPTS[name]:
            line = raw.strip()
            if not line or line.startswith(";"):
                continue
            op, _, rest = line.partition(" ")
            if op in ("int", "ref"):
                local[rest] = 0
            elif op == "begin":
                params = re.findall(r"\w+", rest.partition("{")[2])
                local.update(zip(params, args, strict=True))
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
            elif op in ("return", "end"):
                return result
            elif op == "let":
                var, rhs = rest.split(" := ")
                local[var] = value(rhs)
                if var.startswith("i"):
                    local[var] = int(local[var])
            elif op == "SetFunctionValue":
                result = value(rest)
            elif op == "player.AuxVarErase":
                self.aux.pop(rest.strip('"'), None)
            elif op in ("player.AuxVarSetFlt", "player.AuxVarSetRef"):
                key, rhs = rest.split(" ", 1)
                self.aux[key.strip('"')] = value(rhs)
            elif op == "MessageBoxExAlt" and local.get("rPick") == "TruckPick":
                self.dialog = re.fullmatch(r'rPick "([^"]+)"', rest)[1].split("|")
            elif op in ("MessageEx", "MessageBoxEx"):
                self.hint = rest.split('"')[1]
            else:
                raise AssertionError(line)
        raise AssertionError("Missing end")


class Inspection(unittest.TestCase):
    def prepare(self, fault):
        t = Truck(fault)
        self.assertEqual(t.use(DOOR), 0)
        self.assertEqual((t.stage, t.events), (30, [(6, DOOR)]))
        if fault in (1, 2):
            self.assertEqual(t.use(REAR), 0)
            self.assertEqual(t.use(GRILLE), 0)
            self.assertEqual(t.aux["_FCTruckWork"], fault * 10 + 1)
            self.assertIn("rear panel", t.hint)
            t.reload()
        if fault:
            self.assertEqual(t.use(GRILLE), 0)
            self.assertEqual(t.use(REAR), (fault + 1) * 10 + 1)
            self.assertEqual(t.dialog[-1], "Leave")
            t.choose(1)
            self.assertNotEqual(t.aux.get("_FCTruckWork"), fault * 10 + 2)
            t.use(REAR)
            t.choose(0)
            self.assertEqual(t.aux["_FCTruckWork"], fault * 10 + 2)
            t.reload()
            self.assertEqual(t.use(REAR), 0)
        self.assertEqual(t.use(DOOR), 0)
        self.assertEqual(t.use(GRILLE), (fault + 1) * 10 + 2)
        self.assertEqual(t.dialog[-1], "Leave")
        if fault:
            self.assertIn(f"[Repair {SKILL[fault]}]", t.dialog[1])
        return t

    def test_all_self_repairs_and_dispatch_routes(self):
        for fault in range(5):
            for crew in range(2 if fault else 1):
                with self.subTest(fault=fault, crew=crew):
                    t = self.prepare(fault)
                    t.choose(2 if fault else 1)
                    self.assertEqual(t.stage, 30)
                    self.assertNotIn("*FCTruckFixed", t.aux)
                    t.use(GRILLE)
                    if fault:
                        t.repair = SKILL[fault] - 1
                        t.choose(0)
                        self.assertIn("Repair", t.hint)
                        self.assertEqual(t.stage, 30)
                        self.assertEqual(t.aux["_FCTruckState"], fault)
                        t.use(GRILLE)
                    t.repair = 0 if crew else SKILL[fault]
                    t.choose(crew)
                    self.assertEqual(t.events, [(6, DOOR), (7 + crew, HOME)])
                    self.assertEqual(t.stage, 45 if crew else 40)
                    self.assertEqual(t.aux["_FCTruckState"], 0)
                    self.assertEqual(t.aux["*FCTruckFixed"], 1)
                    self.assertNotIn("_FCTruckWork", t.aux)
                    self.assertNotIn("*FCTruckGo", t.aux)
                    t.reload()
                    self.assertEqual(t.use(GRILLE), 0)
                    self.assertEqual(t.use(REAR), 0)
                    self.assertEqual(t.use(DOOR), 13 + crew)
                    self.assertEqual("owe" in t.dialog[0], bool(crew))
                    t.choose(1)
                    self.assertNotIn("*FCTruckGo", t.aux)
                    t.use(DOOR)
                    t.choose(0)
                    self.assertEqual(t.aux["*FCTruckGo"], 1)
                    self.assertEqual(t.use(DOOR), 0)
                    self.assertEqual(len(t.events), 2)

    def test_only_physical_controls_with_key_and_current_objective(self):
        for attrs in ({"key": 0}, {"key": 2}, {"bag": 1}, {"distance": 226},
                      {"front": 0}, {"front": 200}, {"back": 250}, {"back": 350}, {"length": 0}, {"length": 500},
                      {"cell": 13, "interior": 1}, {"cell": 13, "world": 15}, {"cell": 13, "world": 0},
                      {"stage": 10}, {"stage": 50}, {"base": {GRILLE: PARTS[DOOR]}},
                      *({"hidden": {p}} for p in PARTS)):
            t = Truck(0)
            vars(t).update(attrs)
            self.assertEqual(t.use(GRILLE), 0, attrs)
            self.assertFalse(t.events, attrs)
        for key, bad in (("_FCDGoal", HOME), ("_FCTruckHome", 0), ("_FCTruckState", None),
                         ("_FCTruckState", -1), ("_FCTruckState", 5), ("_FCTruckState", 0.5)):
            t = Truck(0)
            if bad is None:
                del t.aux[key]
            else:
                t.aux[key] = bad
            self.assertEqual(t.use(GRILLE), 0)
            self.assertFalse(t.events)
        t = Truck(0)
        self.assertEqual(t.use(GRILLE, HOME), 0)
        self.assertEqual(t.use(PARTS[GRILLE]), 0)
        self.assertEqual(t.use(HOME), 0)
        self.assertFalse(t.events)
        t.cell = 13  # Adjacent exterior cell in the same worldspace.
        self.assertEqual(t.use(GRILLE), 12)

    def test_invalid_or_delayed_buttons_fail_closed(self):
        for change in ("key", "bag", "distance", "hidden", "reload", "fault", "step", "goal", "part", "stage"):
            with self.subTest(change=change):
                t = self.prepare(1)
                t.repair = 100
                if change == "reload":
                    t.reload()
                elif change in ("key", "bag", "distance", "hidden", "stage"):
                    setattr(t, change, {"key": 0, "bag": 1, "distance": 226, "hidden": {DOOR}, "stage": 20}[change])
                else:
                    t.aux.update({"fault": {"_FCTruckState": 0}, "step": {"_FCTruckWork": 22},
                                  "goal": {"_FCDGoal": HOME}, "part": {"*FCTruckPart": DOOR}}[change])
                before = t.aux.copy()
                t.choose(0)
                self.assertEqual(t.events, [(6, DOOR)])
                self.assertEqual(t.aux, {k: v for k, v in before.items() if k.startswith("_")})
        for bad in (-1, 2, 255):
            t = self.prepare(0)
            t.choose(bad)
            t.choose(0)
            self.assertEqual(t.stage, 30)

    def test_rejected_events_do_not_repair_the_truck(self):
        t = Truck(0)
        t.reject.add(6)
        self.assertEqual(t.use(GRILLE), 0)
        self.assertEqual(t.stage, 20)
        for choice in (0, 1):
            t = self.prepare(2)
            t.reject.add(7 + choice)
            t.repair = 100
            t.choose(choice)
            self.assertEqual(t.aux["_FCTruckState"], 2)
            self.assertEqual(t.aux["_FCTruckWork"], 22)
            self.assertNotIn("*FCTruckFixed", t.aux)
            self.assertEqual(t.use(DOOR), 0)

    def test_departure_rechecks_key_and_destination(self):
        for change in ("key", "home", "stage"):
            t = self.prepare(0)
            t.choose(0)
            t.use(DOOR)
            if change == "key":
                t.key = 0
            if change == "home":
                t.aux["_FCTruckHome"] = BAG
            if change == "stage":
                t.stage = 45
            t.choose(0)
            self.assertNotIn("*FCTruckGo", t.aux)

    def test_dialog_limits(self):
        for script in SCRIPTS.values():
            for line in script:
                self.assertLess(len(line), 255)
                if "MessageBoxExAlt" in line:
                    self.assertIn(line.count("|"), (2, 3))


if __name__ == "__main__":
    unittest.main()
