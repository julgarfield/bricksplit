"""Reproducible, opt-in trial corrections for one pinned edition."""

import csv
import gzip
from hashlib import sha256
from pathlib import Path
from urllib.request import urlretrieve

from bricksplit.model import Model

DATA = Path("data")
URL = "https://bricksafe.com/files/Philo/set-ldraw-models/10356---star-trek-u.s.s.-enterprise-ncc-1701-d/10356%20-%20Star%20Trek%20U.S.S.%20Enterprise%20NCC-1701-D.mpd"
SHA = "95c8a4ea9a18397c1592de1650c93a53d6992949f0992dd57ba896d98d0ee2ac"


def fetch(name, url):
    p = DATA / name
    if not p.exists():
        tmp = p.with_suffix(".download")
        urlretrieve(url, tmp)
        tmp.replace(p)
    return p


def trial(p):
    if sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("Source changed. Review corrections first.")
    lines = p.read_text().splitlines()
    assert lines[579:593] == lines[594:608]
    assert lines[3440] == lines[3443] and lines[3578] == lines[3581]
    for i in [*range(595, 609), 3444, 3582]:
        lines[i - 1] = (
            "0 // BrickSplit removed coincident repeat at original line " + str(i)
        )
    lines[2588] = lines[2588].replace("-336 46 -452", "-336 54 -452")
    lines[1] += " (BrickSplit trial edit, see comments and source)"
    lines.insert(
        2589, "0 // BrickSplit changed Saucer20 Y from 46 to 54 at original line 2589"
    )
    out = p.with_name("trial.mpd")
    out.write_text("\n".join(lines) + "\n")
    return out


def prepare():
    DATA.mkdir(exist_ok=True)
    src = fetch("10356.mpd", URL)
    out = trial(src)
    print(out, len(Model.load(out).world))
    fetch("complete.zip", "https://library.ldraw.org/library/updates/complete.zip")
    for name in (
        "inventories",
        "inventory_parts",
        "inventory_minifigs",
        "colors",
        "parts",
    ):
        fetch(
            name + ".csv.gz",
            f"https://cdn.rebrickable.com/media/downloads/{name}.csv.gz",
        )
    with gzip.open(DATA / "inventories.csv.gz", "rt") as f:
        inv = next(
            r["id"]
            for r in csv.DictReader(f)
            if r["set_num"] == "10356-1" and r["version"] == "1"
        )
    with gzip.open(DATA / "inventory_minifigs.csv.gz", "rt") as f:
        figs = {
            r["fig_num"]: int(r["quantity"])
            for r in csv.DictReader(f)
            if r["inventory_id"] == inv
        }
    with gzip.open(DATA / "inventories.csv.gz", "rt") as f:
        fig_ids = {
            r["id"]: figs[r["set_num"]]
            for r in csv.DictReader(f)
            if r["set_num"] in figs and r["version"] == "1"
        }
    for name in ("parts", "minifigs"):
        with (
            gzip.open(DATA / f"inventory_{name}.csv.gz", "rt") as f,
            (DATA / f"{name}.csv").open("w") as dest,
        ):
            dest.write(next(f))
            for row in f:
                if row.startswith(inv + ","):
                    dest.write(row)
                elif name == "parts":
                    for _ in range(fig_ids.get(row.split(",", 1)[0], 0)):
                        dest.write(row)


if __name__ == "__main__":
    prepare()

ALIASES = {
    "3023b": "3023",
    "2654a": "2654",
    "4045b": "4045",
    "60481a": "60481",
    "63965a": "63965",
    "3665a": "3665",
    "96910": "99563",
    "3384p01": "3384pr0010",
    "6178p02": "6178pr0020",
    "topbar1.ldr": "75c10",
    "topbar2.ldr": "75c10",
    "topbar3.ldr": "75c43",
    "topbar4.ldr": "75c43",
}
COLORS = {"43": "41", "57": "182", "402": "1136", "87": "1103"}
