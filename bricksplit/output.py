import csv
import json
import re
from collections import Counter, defaultdict
from html import escape as esc
from pathlib import Path
from zipfile import ZipFile

from .model import key
from .schedule import stats
from .validate import check


def catalog(m, library):
    names = {}
    colors = {}
    if library:
        with ZipFile(library) as z:
            paths = {key(p): p for p in z.namelist()}
            for name, num in re.findall(
                r"!COLOUR\s+(\S+)\s+CODE\s+(\d+)",
                z.read(paths["ldraw/ldconfig.ldr"]).decode(),
            ):
                colors[num] = name.replace("_", " ")
            for k in {
                key(p.name) for t in m.tasks.values() for p in t.parts
            } - m.defs.keys():
                file = paths.get("ldraw/parts/" + k)
                if file:
                    with z.open(file) as f:
                        names[k] = f.readline().decode(errors="replace")[2:].strip()
                else:
                    m.warnings.append("Unknown library part " + k)
    for k, d in m.defs.items():
        if d.kind == "model":
            continue
        if d.kind == "flex":
            names[k] = "Flexible element • check booklet"
        elif any("Sticker Shortcut" in line for line in d.lines):
            names[k] = "Sticker on " + d.refs[0].name + " • check booklet"
        else:
            names[k] = next((s[2:] for s in d.lines if s.startswith("0 ")), k)
    return names, colors


def export(m, aid, path):
    a = m.assemblies[aid]
    seen = set()
    with path.open("w", encoding="utf8") as f:
        print(
            "0 FILE BrickSplit-view.ldr",
            "0 Instance " + aid,
            f"1 {a.color} 0 0 0 1 0 0 0 1 0 0 0 1 {a.name}",
            sep="\n",
            file=f,
        )

        def write(k):
            if k in seen or k not in m.defs:
                return
            seen.add(k)
            d = m.defs[k]
            print("0 FILE " + d.name, *d.lines, sep="\n", file=f)
            for r in d.refs:
                write(key(r.name))

        write(key(a.name))


def clock(s):
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}"


def report(m, plan, speeds, done, out, library=None, notice="", viewer=None):
    out = Path(out)
    (out / "models").mkdir(parents=True, exist_ok=True)
    names, colors = catalog(m, library)
    metrics = stats(m, plan, speeds, done)
    owners = {s.task: s.builder + 1 for s in plan}
    give = defaultdict(list)
    for s in plan:
        for d in s.transfers:
            give[d].append(f"Pass to builder {s.builder + 1} for {s.task}")
    if viewer:
        from .viewer import build_viewer

        build_viewer(m, library, out, viewer)
    cards = []
    bars = []
    ledger = Counter()
    total = metrics["duration"]
    with (out / "pieces.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "builder",
                "task",
                "part",
                "color",
                "quantity",
                "bag",
                "description",
                "color_name",
                "instance_ids",
            ]
        )
        for s in plan:
            t = m.tasks[s.task]
            b = s.builder + 1
            a = m.assemblies[t.assembly]
            grouped = defaultdict(list)
            for p in t.parts:
                grouped[p.name, p.color].append(p.id)
            pieces = []
            for (name, c), ids in grouped.items():
                desc = names.get(key(name), "")
                color = colors.get(c, "")
                writer.writerow(
                    [b, t.id, name, c, len(ids), "", desc, color, " ".join(ids)]
                )
                ledger.update(ids)
                pieces.append(
                    f"<li><b>{len(ids)} × {esc(color)} ({esc(c)})</b> {esc(desc)} <small>{esc(name)}</small></li>"
                )
            action = [
                f"Join {m.assemblies[m.tasks[d].assembly].name} ({d})"
                for d in t.children
            ]
            if t.children:
                action.append(
                    "Check independent fit and insertion with booklet before joining."
                )
            action.extend(f"Receive {d} from builder {owners[d]}" for d in s.transfers)
            action.extend(f"Use completed {d}" for d in t.deps if d in done)
            action.extend(give[t.id])
            label = f"{a.name} · {t.id}"
            preview = (
                f'<a href="viewer.html#{t.id}" target="_blank">3D step ↗</a>'
                if viewer
                else ""
            )
            cards.append(f'''<article id="{t.id}" data-b="{b}" data-deps="{" ".join(t.deps)}">
            <label><input type=checkbox> B{b} · {clock(s.start)} · {s.end - s.start}s</label>
            <h3><a href="models/{t.assembly}.mpd">{esc(label)}</a> · local step {t.step} {preview}</h3>
            <strong>{"<br>".join(map(esc, action))}</strong><ul>{"".join(pieces)}</ul><small class=status></small></article>''')
            bars.append(
                f'<a href="#{t.id}" style="left:{100 * s.start / total}%;width:{100 * (s.end - s.start) / total}%;top:{(b - 1) * 23}px;background:hsl({(int(t.assembly.split(".")[-1]) if t.assembly != "A" else 0) * 49 % 360} 48% 42%)" title="B{b} {esc(label)} {clock(s.start)}"></a>'
            )
    check(
        ledger == Counter(p.id for s in plan for p in m.tasks[s.task].parts),
        "Bill of materials",
    )
    for b in range(1, len(speeds) + 1):
        with (
            (out / "pieces.csv").open(newline="") as f,
            (out / f"builder-{b}.csv").open("w", newline="") as dest,
        ):
            rows = csv.reader(f)
            writer = csv.writer(dest)
            writer.writerow(next(rows))
            writer.writerows(row for row in rows if row[0] == str(b))
    for aid in {m.tasks[k].assembly for k in owners}:
        export(m, aid, out / "models" / f"{aid}.mpd")
    data = {
        "model": m.digest,
        "done": sorted(done),
        "metrics": metrics,
        "speeds": speeds,
        "slots": [vars(s) for s in plan],
        "warnings": m.warnings,
    }
    (out / "plan.json").write_text(json.dumps(data, indent=2))
    buttons = "".join(
        f'<button onclick="show({i + 1})">Builder {i + 1} · {count} picks</button>'
        for i, count in enumerate(metrics["pieces"])
    )
    buttons += "<br>" + " · ".join(
        f'<a href="builder-{b}.csv">B{b} parts</a>' for b in range(1, len(speeds) + 1)
    )
    html = Path(__file__).with_name("template.html").read_text()
    options = "".join(
        f'<option value="{k}">{esc(a.name)} · {k}</option>'
        for a in m.assemblies.values()
        for k in a.tasks
        if k in owners
    )
    for tag, value in {
        "OPTIONS": options,
        "NOTICE": notice,
        "MODEL": m.digest,
        "DONE": json.dumps(sorted(done)),
        "BUTTONS": buttons,
        "HEIGHT": str(len(speeds) * 23),
        "BARS": "".join(bars),
        "DURATION": clock(total),
        "COUNT": str(len(m.tasks)),
        "MOVES": str(metrics["handoffs"]),
        "CARDS": "".join(cards),
    }.items():
        html = html.replace("@" + tag + "@", value)
    (out / "index.html").write_text(html)
    from .audit import write_audit

    write_audit(m, out / "audit.json")
    return metrics
