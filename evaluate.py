"""Generate the trial plan, audit and independent policy comparisons."""

import argparse
import json
from pathlib import Path

from bricksplit.audit import write_audit
from bricksplit.inventory import compare
from bricksplit.model import Model
from bricksplit.output import catalog, clock, report
from bricksplit.schedule import schedule, stats
from bricksplit.validate import validate
from enterprise import ALIASES, COLORS, DATA, trial

NOTICE = """<aside><b>Enterprise 10356 · Trial edits · Physically untested</b>
<p>For numbered bags, start with the booklet split. One builder follows
<a href="https://assets.prod.dbix.i.lego.com/pdf/10356/6678354.pdf#page=13">Book 1 through p. 231</a>.
The other takes <a href="https://assets.prod.dbix.i.lego.com/pdf/10356/6650777.pdf#page=2">Book 2 pp. 2–105</a> from bag 16. Set Data and Picard aside for the crew display. Join together on pp. 106–107. Then one builds pp. 108–110, the other pp. 112–115. Attach in order on pp. 111 and 116.</p>
<p>The schedule below is a separate loose-parts experiment. Confirm Saucer20 at Book 2 p. 81 step 146. Check hull5 and panels L2a/R2a where duplicate placements were removed. Keep torsos and legs assembled. Pair hinge halves 2429 and 2430. Sticker sheet, crew and colors need review.</p>
<small>Derived from <a href="https://forums.ldraw.org/t/lego-icons-2025/5874">Philippe Hurbain (Philo)</a> · CC BY 2.0 · Embedded credits in MPDs · <a href="../inventory.csv">Inventory comparison</a></small></aside>"""


def group_notice(n):
    panel = (
        """<li>Builder 4 · Book 2, bag 24 onward. Prepare panels on pp. 108–110, 112–115, 117–119 and 121–124. Label by attachment page (111, 116, 120, 125). Continue with bags 25 and 26. Stop before each picture of the ship and set that panel aside.</li>"""
        if n == 4
        else ""
    )
    route = f"""<p>Numbered bags · Separate booklet route for {n} people</p>
    <ol><li>Builder 1 · <a href="https://assets.prod.dbix.i.lego.com/pdf/10356/6678354.pdf#page=13">Book 1 pp. 13–161</a>, hull and crew display.</li>
    <li>Builder 2 · Book 1 pp. 162–195, stand from bag 10. Skip p. 196 until the hull arrives. Build both nacelles on pp. 198–230 from bag 12, setting Geordi aside from p. 197.</li>
    <li>Builder 3 · <a href="https://assets.prod.dbix.i.lego.com/pdf/10356/6650777.pdf#page=2">Book 2 pp. 2–105</a>, saucer and lock from bag 16. Set crew aside.</li>{panel}</ol>
    <p>One person handles the ship. Join in order on Book 1 pp. 196 and 231, then Book 2 pp. 106–107. Install panels in booklet order. Keep stickers accessible and spare pieces with each bag.</p>"""
    return (
        NOTICE[: NOTICE.index("<p>")]
        + route
        + NOTICE[NOTICE.index("<p>The schedule") :]
    )


def groups(viewer=None):
    lib = DATA / "complete.zip"
    m = Model.load(trial(DATA / "10356.mpd"), lib)
    for n, folder in [(3, "three"), (4, "four")]:
        speeds = [1] * n
        for policy in ("few", "best"):
            plan = schedule(m, speeds, policy=policy)
            validate(m, plan, speeds)
            target = Path("plans") / (folder if policy == "few" else folder + "-fast")
            print(
                target,
                report(m, plan, speeds, set(), target, lib, group_notice(n), viewer),
                flush=True,
            )


def run(viewer=None):
    out = Path("plans")
    out.mkdir(exist_ok=True)
    lib = DATA / "complete.zip"
    original = DATA / "10356.mpd"
    results = {}
    for edition, path in [("source", original), ("trial", trial(original))]:
        m = Model.load(path, lib)
        catalog(m, lib)
        write_audit(m, out / f"{edition}.json")
        results[edition] = {}
        for n in range(1, 6):
            speeds = [1] * n
            row = {}
            for policy in ("fifo", "critical", "best", "table"):
                plan = schedule(m, speeds, policy=policy)
                validate(m, plan, speeds)
                row[policy] = stats(m, plan, speeds, set())
                if edition == "trial" and policy == "table" and n == 2:
                    report(m, plan, speeds, set(), out / "pair", lib, NOTICE, viewer)
                if edition == "trial" and policy == "best" and n == 2:
                    report(m, plan, speeds, set(), out / "fast", lib, NOTICE)
            results[edition][n] = row
            best = row["best"]
            best["speedup"] = round(
                results[edition][1]["best"]["duration"] / best["duration"], 3
            )
            print(
                edition,
                n,
                *(clock(r["duration"]) for r in row.values()),
                best,
                flush=True,
            )
    results["inventory"] = compare(
        m, DATA / "parts.csv", out / "inventory.csv", ALIASES, COLORS, "10356 - "
    )
    print(results["inventory"])
    (out / "benchmarks.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--viewer")
    parser.add_argument("--groups", action="store_true")
    args = parser.parse_args()
    if not args.groups:
        run(args.viewer)
    groups(args.viewer)
