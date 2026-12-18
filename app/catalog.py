"""Local catalog search, on-device host OCR and public set image cache."""

import csv
import gzip
import io
import re
import unicodedata
from functools import lru_cache
from threading import Lock

from PIL import Image, ImageOps

from .prepare import DATA, WEB, get, save


def normalize(text):
    return " ".join(
        re.findall(
            "[a-z0-9]+",
            unicodedata.normalize("NFKD", text.lower())
            .encode("ascii", "ignore")
            .decode(),
        )
    )


@lru_cache
def sets():
    with gzip.open(DATA / "sets.csv.gz", "rt") as f:
        return {
            r["set_num"]: {
                "id": r["set_num"],
                "name": r["name"],
                "pieces": int(r["num_parts"]),
                "year": r["year"],
                "url": r["img_url"],
                "terms": normalize(r["name"]),
            }
            for r in csv.DictReader(f)
            if re.fullmatch(r"\d+-\d+", r["set_num"])
        }


def search(q):
    q = normalize(q)
    if not q:
        return []
    terms = q.split()

    def score(r):
        n = r["id"].split("-")[0]
        if q == n or q == normalize(r["id"]):
            return 100
        if n.startswith(q):
            return 80
        if all(t in r["terms"] for t in terms):
            return 70 if q == r["terms"] else 50
        return 0

    return ranked(score)


def ranked(score):
    rows = [(s, r) for r in sets().values() if (s := score(r)) > 0]
    rows.sort(key=lambda item: (-item[0], -int(item[1]["year"]), item[1]["id"]))
    return [r for _, r in rows[:12]]


def identify(lines):
    text = " ".join(lines).lower()
    counts = set(
        re.findall(r"(\d{2,6})\s*(?:pcs|pieces|pzs|teile)", text.replace(",", ""))
    )
    numbers = set(re.findall(r"(?<!\d)\d{3,7}(?!\d)", text))
    for token in re.findall(r"\d{7,11}(?=\s*(?:pcs|pieces|pzs|teile))", text):
        for cut in range(3, 7):
            for rev in ("-1", "-2"):
                row = sets().get(token[:cut] + rev)
                if row and str(row["pieces"]) == token[cut:]:
                    numbers.add(token[:cut])
                    counts.add(token[cut:])
    numbers -= set(re.findall(r"[a-z]-([0-9]+)-[a-z]", text))
    words = set(normalize(text).split()) - {
        "lego",
        "icons",
        "ages",
        "pieces",
        "pcs",
        "the",
        "set",
    }

    def score(r):
        n = r["id"].split("-")[0]
        exact = n in numbers and n not in counts
        hits = {
            t
            for t in r["terms"].split()
            if len(t) > 3 and not t.isdigit() and t in words
        }
        size = str(r["pieces"]) in counts
        return (
            100 * exact
            + 40 * size
            + min(48, 16 * len(hits))
            + (5 if exact and len(n) >= 5 else 0)
        )

    return ranked(score)


ocr_lock = Lock()


@lru_cache
def engine():
    from rapidocr import RapidOCR

    return RapidOCR(
        params={
            "Global.max_side_len": 1800,
            "EngineConfig.onnxruntime.intra_op_num_threads": 3,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
    )


def scan(data):
    import numpy as np

    with ocr_lock, Image.open(io.BytesIO(data)) as photo:
        if photo.width * photo.height > 50000000:
            raise ValueError("Choose a smaller photo.")
        photo = ImageOps.exif_transpose(photo).convert("RGB")
        photo.thumbnail((2000, 2000))
        result = engine()(np.asarray(photo)[:, :, ::-1].copy())
        return identify(result.txts or [])


def image(sid):
    url = sets()[sid]["url"]
    p = WEB / (sid + ".png")
    if not p.exists():
        if not url.startswith("https://cdn.rebrickable.com/media/sets/"):
            raise ValueError("No image")
        img = Image.open(io.BytesIO(get(url))).convert("RGBA")
        img.thumbnail((800, 600))
        out = io.BytesIO()
        img.save(out, "PNG")
        save(p, out.getvalue())
    return p
