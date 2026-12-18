"""Parse LDraw documents, then expand model occurrences into a construction graph."""

from dataclasses import dataclass, field
from graphlib import TopologicalSorter
from hashlib import sha256
from math import isfinite
from pathlib import Path

IDENTITY = (0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1)


def compose(a, b):
    """LDraw translation followed by the row-major 3x3 linear map."""

    def dot(i, v):
        return sum(a[3 + 3 * i + k] * v[k] for k in range(3))

    return tuple(a[i] + dot(i, b) for i in range(3)) + tuple(
        dot(i, b[3 + j :: 3]) for i in range(3) for j in range(3)
    )


def key(name):
    return name.replace(chr(92), "/").casefold()


@dataclass
class Reference:
    name: str
    color: str
    pose: tuple
    step: int
    line: int


@dataclass
class Definition:
    name: str
    kind: str
    lines: list = field(default_factory=list)
    refs: list = field(default_factory=list)
    meta: list = field(default_factory=list)


def parse(source, filename="main.ldr"):
    defs = {}
    current = None
    mpd = False
    for n, line in enumerate(source.splitlines(), 1):
        w = line.split()
        tag = w[1].upper() if len(w) > 1 and w[0] == "0" else ""
        if tag == "NOFILE":
            current = None
            continue
        if tag == "FILE" or (current is None and not mpd):
            if tag == "FILE":
                if not mpd:
                    defs.clear()
                mpd = True
                filename = line.split(None, 2)[2].strip()
            k = key(filename)
            if k in defs:
                raise ValueError(f"Duplicate FILE {filename}")
            current = defs[k] = Definition(
                filename, "part" if k.endswith(".dat") else "model"
            )
            step = 1
            if mpd:
                continue
        if current is None:
            continue
        current.lines.append(line)
        if not w:
            continue
        if w[0] == "0":
            if tag in ("STEP", "ROTSTEP"):
                step += 1
            if tag == "!LDRAW_ORG":
                kind = w[2].lower().removeprefix("unofficial_")
                if "primitive" in kind or kind == "subpart":
                    current.kind = "geometry"
                elif kind in ("part", "shortcut", "model"):
                    current.kind = kind
            if tag == "!LDCAD" and "[type=path]" in line:
                current.kind = "flex"
            if tag:
                current.meta.append((n, step, line))
        elif w[0] == "1":
            cols = line.split(None, 14)
            if len(cols) != 15:
                raise ValueError(f"Malformed type 1 on line {n}")
            pose = tuple(map(float, cols[2:14]))
            if not all(map(isfinite, pose)):
                raise ValueError(f"Invalid transform on line {n}")
            current.refs.append(Reference(cols[-1].strip(), cols[1], pose, step, n))
        elif w[0] not in ("2", "3", "4", "5"):
            raise ValueError(f"Unknown line type at {n}")
    if not defs:
        raise ValueError("Empty model")
    return defs


@dataclass(frozen=True)
class Part:
    id: str
    name: str
    color: str
    pose: tuple
    line: int


@dataclass
class Task:
    id: str
    assembly: str
    step: int
    previous: str | None
    children: dict = field(default_factory=dict)  # final child task -> local transform
    parts: list = field(default_factory=list)

    @property
    def deps(self):
        return ([self.previous] if self.previous else []) + list(self.children)

    @property
    def seconds(self):
        kinds = {(key(p.name), p.color) for p in self.parts}
        return 8 + 10 * len(self.parts) + 4 * len(kinds) + 20 * len(self.children)


@dataclass
class Assembly:
    name: str
    color: str
    world: tuple
    tasks: list = field(default_factory=list)


class Model:
    @classmethod
    def load(cls, path, library=None):
        path = Path(path)
        primitives = set()
        if library:
            from zipfile import ZipFile

            with ZipFile(library) as z:
                paths = {key(p) for p in z.namelist()}
                primitives = {
                    p[8:]
                    for p in paths
                    if p.startswith("ldraw/p/") and "ldraw/parts/" + p[8:] not in paths
                }
        return cls(path.read_text(encoding="utf-8-sig"), path.name, primitives)

    def __init__(self, source, filename="main.ldr", primitives=(), limit=None):
        self.limit = limit
        self.primitives = primitives
        self.digest = sha256(source.encode()).hexdigest()
        self.defs = parse(source, filename)
        self.tasks = {}
        self.assemblies = {}
        self.world = {}
        self.warnings = []
        self.root = self.expand(next(iter(self.defs)), "A", "16", IDENTITY, ())
        self.order = list(
            TopologicalSorter({k: t.deps for k, t in self.tasks.items()}).static_order()
        )

    def expand(self, k, aid, color, world, stack):
        if k in stack:
            raise ValueError(f"Recursive submodel {k}")
        d = self.defs[k]
        a = self.assemblies[aid] = Assembly(d.name, color, world)
        last = None
        child = 0
        for i, r in enumerate(d.refs, 1):
            if self.limit and len(self.assemblies) + len(self.world) > self.limit:
                raise ValueError("Expanded model exceeds the web limit")
            name = key(r.name)
            target = self.defs.get(name)
            if (
                (not target and name in self.primitives)
                or name.startswith(("s/", "p/", "48/", "8/"))
                or (target and target.kind == "geometry")
            ):
                self.warnings.append(f"Skipped geometry at {r.line}")
                continue
            if not target and name.endswith((".ldr", ".mpd")):
                raise ValueError(f"Missing submodel {name} at {r.line}")
            c = color if r.color == "16" else r.color
            if c in ("16", "24"):
                self.warnings.append(f"Unresolved color at {r.line}")
            tid = f"{aid}:{r.step}"
            if tid != last:
                t = self.tasks[tid] = Task(tid, aid, r.step, last)
                a.tasks.append(tid)
                last = tid
            pose = compose(world, r.pose)
            if target and target.kind == "model":
                child += 1
                end = self.expand(name, f"{aid}.{child}", c, pose, stack + (k,))
                t.children[end] = r.pose
            else:
                pid = f"{aid}/p{i}"
                t.parts.append(Part(pid, r.name, c, r.pose, r.line))
                self.world[pid] = pose
        if not last:
            raise ValueError(f"No buildable references in {k}")
        return last
