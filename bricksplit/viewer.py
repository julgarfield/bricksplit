"""Pack only the referenced library closure for a local, offline Three.js viewer."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

from .model import key


def build_viewer(m, library, out, modules):
    here = Path(__file__).parent
    modules = Path(modules).resolve()
    files, instances, missing = geometry(m, library, out)
    if missing:
        print("Viewer references unavailable:", sorted(missing))
    (out / "geometry.js").write_text(
        "window.geometry=" + json.dumps([files, instances])
    )
    shutil.copyfile(modules / "three/LICENSE", out / "three-license.txt")
    shutil.copyfile(here / "viewer.html", out / "viewer.html")
    subprocess.run(
        [
            modules / ".bin/esbuild",
            here / "viewer.js",
            "--bundle",
            "--minify",
            f"--outfile={out}/viewer.js",
        ],
        env={**os.environ, "NODE_PATH": str(modules)},
        check=True,
    )


def geometry(m, library, out):
    files = {k: "\n".join(d.lines) for k, d in m.defs.items()}
    pending = [key(r.name) for d in m.defs.values() for r in d.refs]
    missing = set()
    with ZipFile(library) as z:
        index = {key(k): k for k in z.namelist()}
        for name in ["CAreadme.txt", "CAlicense.txt", "CAlicense4.txt"]:
            (out / name).write_bytes(z.read(index["ldraw/" + key(name)]))
        files["ldconfig.ldr"] = z.read("ldraw/LDConfig.ldr").decode()
        while pending:
            k = pending.pop()
            if k in files or k in missing:
                continue
            path = next(
                (
                    index[x + k]
                    for x in ("ldraw/parts/", "ldraw/p/", "ldraw/")
                    if x + k in index
                ),
                None,
            )
            if not path:
                missing.add(k)
                continue
            files[k] = z.read(path).decode("utf-8-sig", errors="replace")
            for line in files[k].splitlines():
                w = line.split(None, 14)
                if len(w) == 15 and w[0] == "1":
                    pending.append(key(w[14].strip()))

    instances = {k: [key(a.name), a.color] for k, a in m.assemblies.items()}
    return files, instances, missing
