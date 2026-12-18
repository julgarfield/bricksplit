"""Deterministic event simulation. One assembly occurrence is a serial resource."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class Slot:
    task: str
    builder: int
    start: int
    end: int
    transfers: tuple


def progress(m, finished=(), assemblies=()):
    done = set(finished)

    pending = []
    for a in assemblies:
        if a not in m.assemblies:
            raise ValueError(f"Unknown assembly {a}")
        pending.append(m.assemblies[a].tasks[-1])
    visited = set()
    while pending:
        k = pending.pop()
        if k not in visited:
            visited.add(k)
            done.add(k)
            pending.extend(m.tasks[k].deps)
    for k in done:
        if k not in m.tasks or not done.issuperset(m.tasks[k].deps):
            raise ValueError(f"Unknown task or missing prerequisite for {k}")
    return done


def available(m, done):
    return [k for k in m.order if k not in done and done.issuperset(m.tasks[k].deps)]


def ranks(m, done):
    rank = {}
    for k in reversed(m.order):
        if k in done:
            continue
        rank[k] = rank.get(k, 0) + m.tasks[k].seconds
        for d in m.tasks[k].deps:
            if d not in done:
                rank[d] = max(rank.get(d, 0), rank[k])
    return rank


def schedule(m, speeds, done=(), policy="best", reserve=0):
    done = progress(m, done)
    if not speeds or not all(isfinite(s) and s > 0 for s in speeds):
        raise ValueError("Need positive finite speeds")
    if policy in ("best", "table", "few", "balanced"):

        def score(plan):
            loads = [0] * len(speeds)
            for s in plan:
                loads[s.builder] += s.end - s.start
            return (
                max((s.end for s in plan), default=0),
                sum(len(s.transfers) for s in plan),
                max(loads) - min(loads),
            )

        plans = [schedule(m, speeds, done, p) for p in ("sticky", "critical", "fifo")]
        tail = max(ranks(m, done).values(), default=0)
        plans.extend(
            schedule(m, speeds, done, "branches", tail * i / 16) for i in range(-8, 1)
        )
        fastest = min(plans, key=score)
        if policy == "balanced":
            # A small time budget buys continuity and equal busy time.
            pool = [p for p in plans if score(p)[0] <= 1.05 * score(fastest)[0]]

            def balance(p):
                duration, passes, spread = score(p)
                return duration + spread * 0.5 + passes * 12

            return min(pool, key=balance)
        if policy == "best":
            return fastest
        limit = (1.05 if policy == "few" else 1.03) * score(fastest)[0]
        return min(
            (p for p in plans if score(p)[0] <= limit),
            key=lambda p: (score(p)[1], score(p)[0], score(p)[2]),
        )
    if policy not in ("branches", "sticky", "critical", "fifo"):
        raise ValueError(policy)
    rank = ranks(m, done)
    # Partition a depth-first traversal by capacity. Nearby descendants tend
    # to stay with their parent. Hints only, never bypass readiness.
    preferred = {}
    total = sum(m.tasks[k].seconds for k in rank)
    capacity = sum(speeds)
    load = 0
    worker = 0
    limit = speeds[0] * (total + reserve) / capacity

    def walk(a):
        for k in a.tasks:
            for d in m.tasks[k].children:
                yield from walk(m.assemblies[m.tasks[d].assembly])
            yield k

    for k in walk(m.assemblies["A"]):
        if k not in rank:
            continue
        weight = m.tasks[k].seconds
        while worker + 1 < len(speeds) and load + weight / 2 > limit:
            worker += 1
            limit += speeds[worker] * (total + reserve) / capacity
        preferred[k] = worker
        load += weight
    remaining = {}
    successors = defaultdict(list)
    for k in m.order:
        if k in done:
            continue
        remaining[k] = 0
        for d in m.tasks[k].deps:
            if d not in done:
                remaining[k] += 1
                successors[d].append(k)
    ready = [k for k in remaining if not remaining[k]]
    owner = {}
    running = {}
    loads = [0] * len(speeds)
    plan = []
    now = 0
    while ready or running:
        free = [b for b in range(len(speeds)) if b not in running]
        while ready and free:

            def priority(pair):
                k, b = pair
                t = m.tasks[k]
                keep = owner.get(t.previous) == b
                transfers = sum(d in owner and owner[d] != b for d in t.deps)
                score = rank[k] if policy != "fifo" else 0
                if policy == "branches":
                    score += (
                        (preferred[k] == b) * total
                        + int(keep) * rank[k]
                        + int(keep) * 1000
                        - 15 * transfers
                    )
                if policy == "sticky":
                    score += int(keep) * 600 - 15 * transfers
                return (score, keep, speeds[b], -loads[b], -b)

            choices = ready[:1] if policy == "fifo" else ready
            k, b = max(((k, b) for k in choices for b in free), key=priority)
            ready.remove(k)
            free.remove(b)
            t = m.tasks[k]
            moves = tuple(d for d in t.deps if d in owner and owner[d] != b)
            cost = ceil(t.seconds / speeds[b]) + 15 * len(moves)
            loads[b] += cost
            owner[k] = b
            running[b] = Slot(k, b, now, now + cost, moves)
            plan.append(running[b])
        now = min(s.end for s in running.values())
        for b, s in list(running.items()):
            if s.end != now:
                continue
            del running[b]
            for k in successors[s.task]:
                remaining[k] -= 1
                if not remaining[k]:
                    ready.append(k)
    if len(plan) != len(remaining):
        raise ValueError("Blocked graph")
    return plan


def stats(m, plan, speeds, done):
    duration = max((s.end for s in plan), default=0)
    work = [0] * len(speeds)
    pieces = work.copy()
    overlap = 0
    for i, s in enumerate(plan):
        work[s.builder] += s.end - s.start
        pieces[s.builder] += len(m.tasks[s.task].parts)
        if any(
            q.start < s.end and q.end > s.start and q.builder != s.builder for q in plan
        ):
            overlap += 1
    return {
        "tasks": len(plan),
        "ready": len(available(m, done)),
        "duration": duration,
        "work": work,
        "pieces": pieces,
        "idle": [duration - w for w in work],
        "handoffs": sum(len(s.transfers) for s in plan),
        "critical": max(ranks(m, done).values(), default=0),
        "overlap": round(100 * overlap / max(1, len(plan)), 2),
    }
