"""Resolve sources, check support, cache immutable model editions and browser data."""

import hashlib
import json
import re
import subprocess
from collections import Counter
from functools import lru_cache
from threading import Lock
from zipfile import ZipFile

from bs4 import BeautifulSoup

from bricksplit.model import Model, key
from bricksplit.output import catalog
from bricksplit.viewer import geometry
from enterprise import URL, trial

from .catalog import sets
from .prepare import BASE, DATA, LIB, WEB, get, save

FORUM = "https://forums.ldraw.org/t/lego-icons-2025/5874"
CACHE = WEB / "models"
CACHE.mkdir(exist_ok=True)
lock = Lock()


def omr(sid):
    index = WEB / "omr.json"
    page = json.loads(index.read_text()).get(sid) if index.exists() else None
    if not page or not re.fullmatch(BASE + r"/\d+", page):
        return
    doc = BeautifulSoup(get(page), "html.parser")
    for img in doc.select('img[src*="/media/omr_models/"]'):
        src = img["src"].split("?")[0]
        if re.fullmatch(
            r"https://library\.ldraw\.org/media/omr_models/\d+/"
            + re.escape(sid)
            + r"\.png",
            src,
        ):
            return get(src[:-4] + ".mpd"), page, "LDraw OMR"


def community(sid):
    if sid == "10356-1":
        source = DATA / "10356.mpd"
        if not source.exists():
            save(source, get(URL))
        return trial(source).read_bytes(), FORUM, "Philo · BrickSplit trial edits"
    if sid not in ("10362-1", "10366-1"):
        return
    page = DATA / "forum.html"
    if not page.exists():
        save(page, get(FORUM))
    for a in BeautifulSoup(page.read_bytes(), "html.parser").select("a[href]"):
        href = a["href"]
        if href.startswith(
            "https://bricksafe.com/files/Philo/set-ldraw-models/"
            + sid.split("-")[0]
            + "-"
        ) and href.endswith(".mpd"):
            return get(href), FORUM, "Philo · LDraw forum"


@lru_cache
def primitives():
    with ZipFile(LIB) as z:
        paths = {key(p) for p in z.namelist()}
        return {
            p[8:]
            for p in paths
            if p.startswith("ldraw/p/") and "ldraw/parts/" + p[8:] not in paths
        }


def parse(raw):
    if len(raw) > 14000000:
        raise ValueError("Model exceeds 14 MB.")
    try:
        m = Model(raw.decode("utf-8-sig"), primitives=primitives(), limit=20000)
        if len(m.tasks) > 3000 or len(m.assemblies) > 900:
            raise ValueError("Too many steps or submodels for this server.")
        return m
    except (RecursionError, IndexError, UnicodeError) as e:
        raise ValueError("Invalid or deeply nested LDraw document.") from e


@lru_cache(8)
def load(mid):
    folder = folder_for(mid)
    return parse((folder / "model.mpd").read_bytes())


def folder_for(mid):
    if (
        not re.fullmatch("[a-f0-9]{40}", mid)
        or not (CACHE / mid / "info.json").exists()
    ):
        raise ValueError("Unknown model")
    return CACHE / mid


def info(mid):
    return json.loads((folder_for(mid) / "info.json").read_text())


def ingest(sid, raw, url, source, filename=""):
    m = parse(raw)
    root = next(iter(m.defs.values()))
    number = sid.split("-")[0]
    headers = [root.name] + [
        line[2:]
        for line in root.lines[:12]
        if line.startswith("0 ") and not line.startswith(("0 !", "0 Author"))
    ]
    ids = [
        x[1]
        for s in headers
        if (x := re.match(r"^(?:Name:\s*)?(\d{3,7})(?=\D|$)", s, re.IGNORECASE))
    ]
    if (ids and set(ids) != {number}) or (
        not ids and not re.match(re.escape(number) + r"(?=\D|$)", filename)
    ):
        raise ValueError(
            "Set number mismatch. The root title or filename must start with "
            + number
            + "."
        )
    if len(m.tasks) < 2:
        return {
            "status": "partial",
            "reason": "This is a display model with no usable step sequence. Upload a stepped edition.",
            "url": url,
        }
    mid = hashlib.sha256(sid.encode() + raw).hexdigest()[:40]
    folder = CACHE / mid
    if (folder / "info.json").exists():
        return info(mid)
    folder.mkdir(exist_ok=True)
    files, instances, missing = geometry(m, LIB, folder)
    names, colors = catalog(m, LIB)
    if missing or any(w.startswith("Unknown library") for w in m.warnings):
        return {
            "status": "partial",
            "reason": "Incomplete geometry. Missing "
            + ", ".join(sorted(missing)[:5] or m.warnings[:3]),
            "url": url,
        }
    hexes = dict(
        re.findall(r"CODE\s+(\d+)\s+VALUE\s+(#[0-9A-Fa-f]{6})", files["ldconfig.ldr"])
    )
    tasks = {}
    for k, t in m.tasks.items():
        a = m.assemblies[t.assembly]
        parts = Counter((key(p.name), p.color) for p in t.parts)
        tasks[k] = {
            "a": t.assembly,
            "name": re.sub(
                r"^\d+\s*-\s*|\.(ldr|mpd)$", "", a.name, flags=re.IGNORECASE
            ),
            "step": t.step,
            "parts": [
                {
                    "id": p,
                    "name": names.get(p, p),
                    "color": colors.get(c, c),
                    "code": c,
                    "hex": hexes.get(c, "#858995"),
                    "qty": q,
                }
                for (p, c), q in parts.items()
            ],
            "deps": t.deps,
            "join": list(t.children),
            "seconds": t.seconds,
        }
    warnings = []
    if sid == "10356-1" and url == FORUM:
        warnings.append(
            "Trial model. 25 overlapping picks removed and Saucer20 raised to Y=54. Verify Book 2 step 146."
        )
    count = sets()[sid]["pieces"]
    if count != len(m.world):
        warnings.append(
            f"{len(m.world):,} model picks vs {count:,} catalog pieces. Check stickers, figures and combined elements."
        )
    if len(m.assemblies) == 1:
        warnings.append("One serial assembly. Only one builder can work at a time.")
    if m.warnings:
        warnings.append(m.warnings[0])
    if filename:
        warnings.append(
            "Uploaded model. Check that it matches this edition before building."
        )
    meta = {
        "id": mid,
        "set": sets()[sid],
        "source": source,
        "url": url,
        "author": next(
            (s[9:].strip() for s in root.lines if s.startswith("0 Author:")),
            "Uncredited",
        ),
        "license": next(
            (s[11:] for s in root.lines if s.startswith("0 !LICENSE")),
            "No license declared",
        ),
        "status": "partial" if warnings else "supported",
        "warnings": warnings,
        "steps": len(tasks),
        "assemblies": len(instances),
        "picks": len(m.world),
    }
    save(folder / "model.mpd", raw)
    save(folder / "geometry.json", json.dumps([files, instances]).encode())
    save(folder / "tasks.json", json.dumps(tasks).encode())
    save(folder / "info.json", json.dumps(meta).encode())
    return meta


def resolve(sid):
    if sid not in sets():
        raise ValueError("Unknown catalog entry")
    with lock:
        pointer = WEB / (sid + ".id")
        if pointer.exists():
            return info(pointer.read_text())
        failure = None
        for provider in (omr, community):
            try:
                result = provider(sid)
                if not result:
                    continue
                meta = ingest(sid, *result)
                if meta.get("id"):
                    save(pointer, meta["id"].encode())
                    return meta
                failure = meta
            except (subprocess.SubprocessError, OSError, ValueError):
                failure = {
                    "status": "unavailable",
                    "reason": "Source unavailable or incompatible. Try a local stepped file.",
                    "url": BASE,
                }
        return failure or {
            "status": "unavailable",
            "reason": "No matching model in the local OMR index or supported community sources.",
            "url": BASE,
        }
