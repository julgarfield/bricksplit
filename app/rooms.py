"""Persist a room in one SQLite row. All transitions recheck ownership under a write lock."""

import json
import secrets
import sqlite3
from contextlib import contextmanager

from bricksplit.schedule import progress, schedule
from bricksplit.validate import validate

from .models import WEB, info, load

DB = WEB / "rooms.sqlite3"


class Conflict(ValueError):
    pass


@contextmanager
def db(write=False):
    c = sqlite3.connect(DB, timeout=30)
    try:
        with c:
            if write:
                c.execute("BEGIN IMMEDIATE")
            yield c
    finally:
        c.close()


def init():
    with db() as c:
        c.execute("pragma journal_mode=WAL")
        c.execute(
            "create table if not exists rooms (code text primary key, payload text not null)"
        )


def read(c, code):
    row = c.execute("select payload from rooms where code=?", (code,)).fetchone()
    if not row:
        raise ValueError("Room not found. Check the six digits.")
    return json.loads(row[0])


def seat(name, speed=1):
    if not name.strip() or len(name) > 24 or speed not in (0.8, 1, 1.2):
        raise ValueError("Check builder name and pace")
    return {
        "name": name.strip(),
        "speed": speed,
        "active": True,
        "token": None,
        "current": None,
    }


def checkpoint(m, through):
    done = set()
    pending = list(through)
    while pending:
        k = pending.pop()
        if k not in m.tasks:
            raise ValueError("Unknown checkpoint")
        if k not in done:
            done.add(k)
            pending.extend(m.tasks[k].deps)
    return progress(m, done)


def replan(r, m):
    team = [i for i, b in enumerate(r["team"]) if b["active"]]
    if not team:
        raise ValueError("Keep at least one builder active")
    speeds = [r["team"][i]["speed"] for i in team]
    frozen = {b["current"]: i for i, b in enumerate(r["team"]) if b["current"]}
    done = set(r["done"]) | frozen.keys()
    policy = "balanced" if r["mode"] == "balanced" else "best"
    plan = schedule(m, speeds, done, policy)
    validate(m, plan, speeds, done)
    r["jobs"] = {**frozen, **{s.task: team[s.builder] for s in plan}}
    r["estimate"] = max((s.end for s in plan), default=0) + max(
        (m.tasks[k].seconds / r["team"][i]["speed"] for k, i in frozen.items()),
        default=0,
    )
    r["base"] = sum(m.tasks[k].seconds for k in r["jobs"])


def create(mid, team, mode, through):
    m = load(mid)
    if not 1 <= len(team) <= 12 or mode not in ("balanced", "speed"):
        raise ValueError("Invalid team")
    if len({b["name"].strip().lower() for b in team}) != len(team):
        raise ValueError("Use distinct names")
    done = checkpoint(m, through)
    r = {
        "model": mid,
        "team": [seat(**b) for b in team],
        "mode": mode,
        "done": {k: -1 for k in done},
        "paused": False,
        "rev": 1,
        "checks": {},
        "history": [],
    }
    replan(r, m)
    token = secrets.token_urlsafe(24)
    r["team"][0]["token"] = token
    with db(True) as c:
        while True:
            code = str(100000 + secrets.randbelow(900000))
            if not c.execute("select 1 from rooms where code=?", (code,)).fetchone():
                break
        r["code"] = code
        c.execute("insert into rooms values (?,?)", (code, json.dumps(r)))
    return code, token


def who(r, token):
    if token:
        for i, b in enumerate(r["team"]):
            if b["token"] == token:
                return i
    raise Conflict("Seat reset. Rejoin with the room code.")


def ready(r, m, k):
    return all(d in r["done"] for d in m.tasks[k].deps)


def change(code, token, op, index=-1, task="", name="", checked=False):
    with db(True) as c:
        r = read(c, code)
        m = load(r["model"])
        team = r["team"]
        target = team[index] if 0 <= index < len(team) else None
        if op == "join":
            if not target or not target["active"] or target["token"]:
                raise Conflict("That seat is already reserved or unavailable.")
            token = target["token"] = secrets.token_urlsafe(24)
        else:
            i = who(r, token)
            b = team[i]
            if op in ("start", "finish", "check", "release"):
                if r["paused"] or not b["active"]:
                    raise Conflict("Building paused")
                if r["jobs"].get(task) != i or not ready(r, m, task):
                    raise Conflict("Task no longer available to you")
                if op == "start":
                    if b["current"]:
                        raise Conflict("Already building a step")
                    b["current"] = task
                elif b["current"] != task:
                    raise Conflict("Start this task first")
                elif op == "check":
                    if index < 0 or index >= len(
                        {(p.name.casefold(), p.color) for p in m.tasks[task].parts}
                    ):
                        raise ValueError("Unknown piece group")
                    marks = set(r["checks"].get(task, []))
                    (marks.add if checked else marks.discard)(index)
                    r["checks"][task] = sorted(marks)
                else:
                    b["current"] = None
                    r["checks"].pop(task, None)
                    if op == "finish":
                        r["done"][task] = i
                        del r["jobs"][task]
                        r["history"].append(task)
            else:
                if i != 0:
                    raise Conflict("Host control only")
                if op == "pause":
                    r["paused"] = checked
                elif op == "reset" and target and index > 0:
                    target["token"] = None
                elif op in ("active", "add", "replan"):
                    if op == "add":
                        if len(team) >= 12 or any(
                            x["name"].lower() == name.strip().lower() for x in team
                        ):
                            raise ValueError("Use a unique name, up to 12 seats")
                        team.append(seat(name))
                    if op == "active":
                        if not target:
                            raise ValueError("Unknown builder")
                        if target["current"]:
                            raise Conflict(
                                "Finish or release the current task first. Reset the seat to recover it."
                            )
                        target["active"] = checked
                    replan(r, m)
                else:
                    raise ValueError("Unknown action")
        r["rev"] += 1
        c.execute("update rooms set payload=? where code=?", (json.dumps(r), code))
    return token


def snapshot(code, token, online=()):
    with db() as c:
        r = read(c, code)
    i = who(r, token)
    m = load(r["model"])
    r["me"] = i
    r["ready"] = [k for k in r["jobs"] if ready(r, m, k)]
    remaining = sum(m.tasks[k].seconds for k in r["jobs"])
    r["left"] = round(r["estimate"] * remaining / max(1, r["base"]))
    for b in r["team"]:
        secret = b.pop("token")
        b["joined"] = bool(secret)
        b["online"] = secret in online
    return r


def lobby(code):
    with db() as c:
        r = read(c, code)
    return {
        "name": info(r["model"])["set"]["name"],
        "seats": [
            {"name": b["name"], "open": b["active"] and not b["token"]}
            for b in r["team"]
        ],
    }
