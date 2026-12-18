"""Run after launch.sh has prepared the catalog. Uses disposable room databases."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

WEB_READY = (
    Path("data/sets.csv.gz").exists()
    and Path("data/complete.zip").exists()
    and find_spec("fastapi") is not None
)
if WEB_READY:
    from fastapi.testclient import TestClient

    from app import catalog, models, rooms
    from app.server import app

DOC = b"""0 FILE 31157 - demo.ldr
0 Author: Test
1 4 0 0 0 1 0 0 0 1 0 0 0 1 unit.ldr
1 1 0 0 80 1 0 0 0 1 0 0 0 1 unit.ldr
0 STEP
1 14 0 -8 0 1 0 0 0 1 0 0 0 1 3020.dat
0 FILE unit.ldr
1 16 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat
"""


@unittest.skipUnless(WEB_READY, "Run ./launch.sh and use .venv/bin/python")
class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.enterClassContext(patch.object(models, "CACHE", Path(cls.tmp.name)))
        cls.model = models.ingest("31157-1", DOC, "", "Upload", "31157.mpd")["id"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.enterContext(
            patch.object(rooms, "DB", Path(self.tmp.name) / self._testMethodName)
        )
        rooms.init()
        self.client = self.enterContext(TestClient(app))
        self.team = [{"name": "Pat"}, {"name": "Kim"}]
        self.c, self.host = rooms.create(self.model, self.team, "balanced", [])

    def act(self, token, action, **kwargs):
        return self.client.post(
            "/api/rooms/" + self.c,
            json=dict(op=action, **kwargs),
            headers={"authorization": token},
        )

    def test_ocr_candidates_and_correction(self):
        for s in [
            "18+103563600 pcs",
            "10356 | 3600 pcs",
            "Enterprise STAR TREK 3600 pieces",
        ]:
            self.assertEqual(catalog.identify([s])[0]["id"], "10356-1")
        self.assertEqual(catalog.identify(["unreadablezwo"]), [])
        self.assertEqual(
            self.client.get("/api/search?q=31157").json()[0]["name"], "Exotic Peacock"
        )
        self.assertEqual(
            self.client.post(
                "/api/scan", files={"file": ("bad.jpg", b"broken")}
            ).status_code,
            400,
        )

    def test_resolution_fails_closed(self):
        with (
            patch.object(models, "omr", return_value=None),
            patch.object(models, "community", return_value=None),
            patch.object(models, "WEB", Path(self.tmp.name)),
        ):
            self.assertEqual(models.resolve("31157-1")["status"], "unavailable")

        def upload(name, data):
            return self.client.post("/api/upload/31157-1", files={"file": (name, data)})

        self.assertEqual(
            upload("31157.mpd", DOC.replace(b"31157", b"10356")).status_code, 400
        )
        self.assertEqual(
            upload("31157.mpd", DOC.replace(b"3020.dat", b"nosuchpart.dat")).json()[
                "status"
            ],
            "partial",
        )
        self.assertEqual(
            upload("31157.ldr", DOC.split(b"0 FILE unit.ldr")[1]).json()["status"],
            "partial",
        )
        self.assertEqual(upload("31157.mpd", DOC).json()["id"], self.model)

    def test_races_and_permissions(self):
        def join(_):
            try:
                return rooms.change(self.c, "", "join", index=1)
            except rooms.Conflict:
                return None

        with ThreadPoolExecutor(4) as pool:
            guests = [x for x in pool.map(join, range(4)) if x]
            self.assertEqual(len(guests), 1)
            state = rooms.snapshot(self.c, self.host)
            first = next(k for k in state["ready"] if state["jobs"][k] == 0)
            self.assertEqual(self.act(guests[0], "start", task=first).status_code, 409)
            self.assertEqual(
                self.act(guests[0], "pause", checked=True).status_code, 409
            )
            statuses = list(
                pool.map(
                    lambda _: self.act(self.host, "start", task=first).status_code,
                    range(3),
                )
            )
            self.assertEqual(sorted(statuses), [200, 409, 409])
            self.assertEqual(self.act(self.host, "finish", task=first).status_code, 200)
            self.assertEqual(self.act(self.host, "finish", task=first).status_code, 409)

    def test_pinned_recovery_and_break(self):
        u = rooms.change(self.c, "", "join", index=1)
        s = rooms.snapshot(self.c, u)
        k = next(k for k in s["ready"] if s["jobs"][k] == 1)
        self.act(u, "start", task=k)
        self.act(u, "check", task=k, index=0, checked=True)
        self.assertEqual(
            self.act(self.host, "active", index=1, checked=False).status_code, 409
        )
        self.act(self.host, "add", name="Jo")
        self.act(self.host, "reset", index=1)
        with self.assertRaises(rooms.Conflict):
            rooms.snapshot(self.c, u)
        new = rooms.change(self.c, "", "join", index=1)
        rooms.init()
        s = rooms.snapshot(self.c, new)
        self.assertEqual(s["jobs"][k], 1)
        self.assertEqual(s["team"][1]["current"], k)
        self.assertEqual(s["checks"][k], [0])
        self.act(new, "release", task=k)
        self.act(self.host, "active", index=1, checked=False)
        self.assertNotIn(1, rooms.snapshot(self.c, new)["jobs"].values())

    def test_partial_and_websocket_handoff(self):
        c, t = rooms.create(self.model, self.team, "speed", ["A:1"])
        self.assertEqual(list(rooms.snapshot(c, t)["jobs"]), ["A:2"])
        u = rooms.change(self.c, "", "join", index=1)
        with self.client.websocket_connect("/live/" + self.c) as ws:
            ws.send_text(self.host)
            s = ws.receive_json()
            self.assertNotIn("token", s["team"][1])
            self.assertNotIn("A:1", s["ready"])
            self.assertEqual(self.act(self.host, "start", task="A:1").status_code, 409)
            for k in s["ready"]:
                who = [self.host, u][s["jobs"][k]]
                for op in ["start", "finish"]:
                    self.assertEqual(self.act(who, op, task=k).status_code, 200)
            for _ in range(5):
                ws.send_text("sync")
                s = ws.receive_json()
                if len(s["done"]) == 2:
                    break
            self.assertEqual(s["ready"], ["A:1"])
            self.assertEqual(set(s["done"].values()), {0, 1})
            receiver = [self.host, u][s["jobs"]["A:1"]]
            self.act(receiver, "start", task="A:1")
            self.act(receiver, "finish", task="A:1")
            self.assertEqual(rooms.snapshot(self.c, u)["ready"], ["A:2"])


@unittest.skipUnless(
    WEB_READY and Path("data/web/10356-1.id").exists(),
    "Resolve Enterprise in the app first",
)
class EnterpriseRoom(unittest.TestCase):
    def test_all_steps_and_transfers(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(rooms, "DB", Path(tmp) / "sim.db"),
        ):
            rooms.init()
            mid = models.resolve("10356-1")["id"]
            m = models.load(mid)
            c, h = rooms.create(
                mid, [{"name": "Alex"}, {"name": "Sam"}], "balanced", []
            )
            tokens = [h, rooms.change(c, "", "join", index=1)]
            count = 0
            for k, i in rooms.snapshot(c, h)["jobs"].items():
                state = rooms.snapshot(c, tokens[i])
                self.assertIn(k, state["ready"])
                count += sum(state["done"][d] != i for d in m.tasks[k].deps)
                for op in ["start", "finish"]:
                    rooms.change(c, tokens[i], op, task=k)
            result = rooms.snapshot(c, h)
            self.assertEqual(len(result["done"]), 689)
            self.assertFalse(result["jobs"])
            self.assertGreater(count, 0)
            print("Enterprise transfers:", count)
