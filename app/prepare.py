"""Fetch public catalog data and prepare the optional searchable OMR index."""

import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

DATA = Path("data")
WEB = DATA / "web"
LIB = DATA / "complete.zip"
BASE = "https://library.ldraw.org/omr/sets"
WEB.mkdir(exist_ok=True, parents=True)


def get(url, limit=14000000, timeout=18):
    return subprocess.run(
        [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--proto",
            "=https",
            "--max-time",
            str(timeout),
            "--max-filesize",
            str(limit),
            url,
        ],
        capture_output=True,
        check=True,
    ).stdout


def save(path, data):
    import tempfile

    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def index():
    pages = WEB / "pages"
    pages.mkdir(exist_ok=True)

    def read(n):
        p = pages / f"{n}.json"
        if p.exists():
            return json.loads(p.read_text())
        try:
            time.sleep(0.4)
            html = get(BASE + f"?page={n}")
            page = BeautifulSoup(html, "html.parser")
            rows = {}
            for row in page.select("tr"):
                link = row.select_one('a[href*="/omr/sets/"]')
                if link and re.fullmatch(BASE + r"/\d+", link["href"]):
                    match = re.search(r"\b(\d+-\d+)\b", row.get_text(" ", strip=True))
                    if match:
                        rows[match[1]] = link["href"]
            if rows:
                save(p, json.dumps(rows).encode())
            return rows
        except (subprocess.SubprocessError, OSError, ValueError) as e:
            print("OMR page unavailable", n, str(e)[:80])
            return {}

    result = {}
    with ThreadPoolExecutor(2) as pool:
        for first in range(1, 401, 4):
            before = len(result)
            batch = list(pool.map(read, range(first, first + 4)))
            for rows in batch:
                result.update(rows)
            if len(result) == before or any(0 < len(rows) < 25 for rows in batch):
                break
    if result:
        save(WEB / "omr.json", json.dumps(result).encode())
    print(len(result), "OMR entries")


if __name__ == "__main__":
    if "--index" in sys.argv:
        index()
    else:
        for p, url in [
            (
                DATA / "sets.csv.gz",
                "https://cdn.rebrickable.com/media/downloads/sets.csv.gz",
            ),
            (LIB, "https://library.ldraw.org/library/updates/complete.zip"),
        ]:
            if not p.exists():
                save(p, get(url, 300000000, 240))
