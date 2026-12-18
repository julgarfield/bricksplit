import csv
import json
import tempfile
import unittest
from dataclasses import replace
from graphlib import CycleError
from pathlib import Path

from bricksplit.audit import audit
from bricksplit.inventory import compare
from bricksplit.model import IDENTITY, Model
from bricksplit.output import report
from bricksplit.schedule import available, progress, schedule, stats
from bricksplit.validate import validate
from enterprise import ALIASES, COLORS

DOC = """0 FILE Root.ldr
0 Author: Test
1 4 100 0 0 0 -1 0 1 0 0 0 0 1 Wing L.ldr
1 1 200 0 0 1 0 0 0 1 0 0 0 1 wing l.LDR
0 STEP
1 2 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat
0 FILE Wing L.ldr
1 16 3 4 5 1 0 0 0 1 0 0 0 1 Detail.ldr
0 ROTSTEP 0 90 0 REL
1 7 0 0 0 1 0 0 0 1 0 0 0 1 3020.dat
0 FILE Detail.ldr
1 16 2 0 0 -1 0 0 0 1 0 0 0 1 custom.dat
0 FILE custom.dat
0 !LDRAW_ORG Unofficial_Part
1 16 0 0 0 1 0 0 0 1 0 0 0 1 s/detail.dat
0 FILE s/detail.dat
0 !LDRAW_ORG Unofficial_Subpart
2 24 0 0 0 0 1 0
0 NOFILE
"""


class Core(unittest.TestCase):
    def setUp(self):
        self.m = Model(DOC)
        self.plan = schedule(self.m, [1, 1])

    def test_world_poses_and_identity(self):
        m = self.m
        self.assertEqual(len(m.world), 5)
        self.assertEqual(len(m.assemblies), 5)
        self.assertEqual(m.world["A.1.1/p1"], (96, 5, 5, 0, -1, 0, -1, 0, 0, 0, 0, 1))
        self.assertEqual(m.world["A.2.1/p1"], (205, 4, 5, -1, 0, 0, 0, 1, 0, 0, 0, 1))
        self.assertEqual(
            [m.tasks[f"A.{i}.1:1"].parts[0].color for i in [1, 2]], ["4", "1"]
        )
        self.assertEqual(m.tasks["A.1:2"].previous, "A.1:1")
        self.assertEqual(len(m.tasks["A:1"].children), 2)

    def test_plain_ldr_and_primitives(self):
        model = Model(
            "0 Title\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 stud.dat\n1 0x2AAFF00 0 0 0 1 0 0 0 1 0 0 0 1 3002.dat",
            primitives={"stud.dat"},
        )
        self.assertEqual(len(model.world), 1)
        self.assertEqual(model.tasks["A:1"].parts[0].color, "0x2AAFF00")
        self.assertTrue(model.warnings)

    def test_invalid(self):
        for s in (
            DOC.replace("Detail.ldr", "Root.ldr", 1),
            DOC.replace("Detail.ldr", "missing.ldr", 1),
            DOC + "0 FILE root.ldr",
            "1 4 x",
            "",
        ):
            with self.assertRaises(ValueError):
                Model(s)
        for speeds in ([], [0], [float("nan")], [-1]):
            with self.assertRaises(ValueError):
                schedule(self.m, speeds)

    def test_counts_and_determinism(self):
        for n in [1, 2, 3, 4, 5, 13]:
            speeds = [1] * n
            plan = schedule(self.m, speeds)
            self.assertEqual(plan, schedule(self.m, speeds))
            validate(self.m, plan, speeds)
            self.assertEqual(sum(s.start == 0 for s in plan), min(n, 2))

    def test_resume_and_change_builders(self):
        m = self.m
        done = progress(m, assemblies=["A.1"])
        self.assertEqual(done, {"A.1:1", "A.1:2", "A.1.1:1"})
        self.assertEqual(available(m, done), ["A.2.1:1"])
        for speeds in [[0.5], [1, 1.5, 2]]:
            plan = schedule(m, speeds, done)
            self.assertFalse(done.intersection(s.task for s in plan))
            validate(m, plan, speeds, done)
            self.assertEqual(plan[0].builder, len(speeds) - 1)
        with self.assertRaises(ValueError):
            progress(m, ["A:1"])
        done = progress(m, assemblies=["A"])
        validate(m, [], [1], done)
        self.assertEqual(stats(m, [], [1], done)["duration"], 0)

    def test_bad_assignments(self):
        for plan in [self.plan[:-1], self.plan + [self.plan[0]]]:
            with self.assertRaisesRegex(ValueError, "coverage"):
                validate(self.m, plan, [1, 1])
        t = self.m.tasks["A:2"]
        t.parts.append(t.parts[0])
        plan = schedule(self.m, [1])
        with self.assertRaisesRegex(ValueError, "Part coverage"):
            validate(self.m, plan, [1])
        t.parts.clear()
        with self.assertRaisesRegex(ValueError, "Part coverage"):
            validate(self.m, schedule(self.m, [1]), [1])

    def test_bad_dependencies_and_slots(self):
        plan = self.plan.copy()
        s = plan[-1]
        plan[-1] = replace(s, start=0, end=s.end - s.start)
        with self.assertRaisesRegex(ValueError, "Prerequisite"):
            validate(self.m, plan, [1, 1])
        plan = self.plan.copy()
        plan[1] = replace(plan[1], builder=plan[0].builder)
        with self.assertRaisesRegex(ValueError, "Conflict"):
            validate(self.m, plan, [1, 1])
        self.m.tasks["A:1"].previous = "A:2"
        with self.assertRaises(CycleError):
            validate(self.m, self.plan, [1, 1])

    def test_exclusive_assembly_guard(self):
        ref = "1 4 0 0 0 1 0 0 0 1 0 0 0 1 3020.dat"
        m = Model(ref + "\n0 STEP\n" + ref)
        # Simulate a graph bug that dropped a serial edge between two steps.
        m.tasks["A:2"].previous = None
        from bricksplit.schedule import Slot

        plan = [Slot(k, i, 0, m.tasks[k].seconds, ()) for i, k in enumerate(m.tasks)]
        with self.assertRaisesRegex(ValueError, "Conflict on A"):
            validate(m, plan, [1] * len(plan))

    def test_pose_corruption(self):
        self.m.tasks["A:1"].children["A.1:2"] = IDENTITY
        with self.assertRaisesRegex(ValueError, "Pose mismatch"):
            validate(self.m, self.plan, [1, 1])

    def test_report_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            report(self.m, self.plan, [1, 1], set(), out)
            self.assertEqual(len(Model.load(out / "models/A.1.mpd").world), 2)
            with (out / "pieces.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(sum(int(r["quantity"]) for r in rows), 5)
            self.assertTrue(all(r["bag"] == "" for r in rows))
            self.assertEqual(
                json.loads((out / "plan.json").read_text())["model"], self.m.digest
            )
            self.assertIn("0 ROTSTEP", (out / "models/A.1.mpd").read_text())


@unittest.skipUnless(
    Path("data/trial.mpd").exists(), "Run enterprise.py to fetch fixtures"
)
class Enterprise(unittest.TestCase):
    def test_source_and_trial(self):
        for file, n, tasks, pairs in [
            ("10356", 3674, 694, 25),
            ("trial", 3649, 689, 0),
        ]:
            m = Model.load("data/" + file + ".mpd")
            self.assertEqual(
                (len(m.world), len(m.tasks), len(audit(m)["coincident"])),
                (n, tasks, pairs),
            )
            self.assertEqual(len(m.tasks["A.5:38"].children), 4)
            refs = m.defs["10356 - saucer.ldr"].refs
            self.assertEqual(
                [r.pose[1] for r in refs if r.name.endswith("Saucer20.ldr")],
                [54, 54, 54, 46 if pairs else 54],
            )
            validate(m, schedule(m, [1, 1], policy="table"), [1, 1])

    def test_inventory_and_partial(self):
        m = Model.load("data/trial.mpd")
        if Path("data/parts.csv").exists():
            with tempfile.TemporaryDirectory() as tmp:
                r = compare(
                    m,
                    "data/parts.csv",
                    Path(tmp) / "out.csv",
                    ALIASES,
                    COLORS,
                    "10356 - ",
                )
                self.assertEqual(r["regular"], 3600)
                self.assertEqual(r["sticker_placements"], 21)
        done = progress(m, assemblies=["A.1", "A.2"])
        for speeds in [[1], [1, 1.25], [0.9, 1, 1, 1], [1] * 5]:
            validate(m, schedule(m, speeds, done, "sticky"), speeds, done)
