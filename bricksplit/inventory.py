"""Compare a model to Rebrickable CSV rows without changing source identities."""

import csv
import re
from collections import Counter

from .model import key


def load_inventory(file):
    regular, spares = Counter(), Counter()
    with open(file, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            target = spares if r["is_spare"].lower() in ("true", "1") else regular
            target[r["part_num"], r["color_id"]] += int(r["quantity"])
    return regular, spares


def compare(m, file, out, aliases=None, colors=None, prefix=""):
    aliases = aliases or {}
    colors = colors or {}
    stock, spares = load_inventory(file)
    demand = Counter()
    sticker_count = 0
    for t in m.tasks.values():
        for p in t.parts:
            d = m.defs.get(key(p.name))
            name = p.name.removeprefix(prefix).removesuffix(".dat")
            if d:
                if any("Sticker Shortcut" in l for l in d.lines):
                    sticker_count += 1
                    name = d.refs[0].name.removesuffix(".dat")
                else:
                    for l in d.lines:
                        match = re.search(r"!KEYWORDS Rebrickable (\w+)", l)
                        if match:
                            name = match[1]
                            break
            demand[aliases.get(name, name), colors.get(p.color, p.color)] += 1
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "candidate_part",
                "candidate_color",
                "model",
                "regular",
                "spares",
                "model_minus_regular",
            ]
        )
        for k in sorted(stock.keys() | demand.keys() | spares.keys()):
            w.writerow([*k, demand[k], stock[k], spares[k], demand[k] - stock[k]])
    return {
        "regular": stock.total(),
        "spares": spares.total(),
        "candidate_matches": (stock & demand).total(),
        "stock_only": (stock - demand).total(),
        "model_only": (demand - stock).total(),
        "sticker_placements": sticker_count,
    }
