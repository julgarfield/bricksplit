import argparse
import json
from pathlib import Path

from .model import Model
from .output import report
from .schedule import progress, schedule
from .validate import validate


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("-n", type=int, default=2)
    p.add_argument("--speeds", type=float, nargs="+")
    p.add_argument("--progress", type=Path)
    p.add_argument("--done", nargs="+", default=[])
    p.add_argument("--built", nargs="+", default=[])
    p.add_argument(
        "--policy",
        default="best",
        choices=["table", "few", "best", "fifo", "critical", "sticky", "branches"],
    )
    p.add_argument("--library", type=Path)
    p.add_argument("--viewer", type=Path)
    p.add_argument("-o", default="plans/current")
    args = p.parse_args()
    m = Model.load(args.model, args.library)
    if args.progress:
        state = json.loads(args.progress.read_text())
        if state["model"] != m.digest:
            raise ValueError("Different model revision")
        args.done.extend(state["done"])
    if args.viewer and not args.library:
        p.error("Viewer requires --library")
    done = progress(m, args.done, args.built)
    speeds = args.speeds or [1] * args.n
    plan = schedule(m, speeds, done, args.policy)
    validate(m, plan, speeds, done)
    print(report(m, plan, speeds, done, args.o, args.library, viewer=args.viewer))
    for s in plan:
        if s.start == 0:
            print(
                "Builder",
                s.builder + 1,
                s.task,
                m.assemblies[m.tasks[s.task].assembly].name,
            )


if __name__ == "__main__":
    main()
