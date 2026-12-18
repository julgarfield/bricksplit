from collections import Counter, defaultdict
from graphlib import TopologicalSorter
from math import ceil, isclose

from .model import compose
from .schedule import progress


def check(ok, message):
    if not ok:
        raise ValueError(message)


def validate(m, plan, speeds, done=()):
    done = progress(m, done)
    order = list(
        TopologicalSorter({k: t.deps for k, t in m.tasks.items()}).static_order()
    )
    check(
        Counter(s.task for s in plan) == Counter(set(m.tasks) - done), "Task coverage"
    )
    end = dict.fromkeys(done, 0)
    owner = {}
    resources = defaultdict(int)
    for s in sorted(plan, key=lambda s: s.start):
        t = m.tasks[s.task]
        check(0 <= s.builder < len(speeds) and s.start >= 0, "Invalid slot")
        for d in t.deps:
            check(d in end and end[d] <= s.start, f"Prerequisite {d} for {t.id}")
        moves = tuple(d for d in t.deps if d in owner and owner[d] != s.builder)
        check(moves == s.transfers, "Handoff mismatch")
        check(
            s.end - s.start == ceil(t.seconds / speeds[s.builder]) + 15 * len(moves),
            "Wrong duration",
        )
        for r in [s.builder, t.assembly] + [m.tasks[d].assembly for d in t.children]:
            check(resources[r] <= s.start, f"Conflict on {r}")
            resources[r] = s.end
        owner[t.id] = s.builder
        end[t.id] = s.end
    ids = [p.id for k in [*done, *(s.task for s in plan)] for p in m.tasks[k].parts]
    check(Counter(ids) == Counter(m.world.keys()), "Part coverage")
    # Reconstruct from local placements bottom-up, consuming children once.
    bins = defaultdict(dict)
    for k in order:
        t = m.tasks[k]
        bin = bins[t.assembly]
        bin.update((p.id, p.pose) for p in t.parts)
        for d, local in t.children.items():
            child = m.tasks[d].assembly
            check(
                m.assemblies[child].tasks[-1] == d and child in bins,
                "Incomplete assembly",
            )
            for pid, pose in bins.pop(child).items():
                bin[pid] = compose(local, pose)
    check(set(bins) == {"A"} and bins["A"].keys() == m.world.keys(), "Final coverage")
    for pid, pose in bins["A"].items():
        check(
            len(pose) == 12
            and all(isclose(x, y, abs_tol=1e-6) for x, y in zip(pose, m.world[pid])),
            f"Pose mismatch {pid}",
        )
