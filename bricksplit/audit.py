"""Machine-readable audit of the imported hierarchy and construction DAG."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .model import key


def audit(m):
    definitions = Counter(key(a.name) for a in m.assemblies.values())
    locations = defaultdict(list)
    tasks = {}
    for k, t in m.tasks.items():
        parts = []
        for p in t.parts:
            locations[key(p.name), m.world[p.id]].append(p.id)
            parts.append(dict(**vars(p), world=m.world[p.id]))
        tasks[k] = {
            "requires": t.deps,
            "joins": t.children,
            "seconds": t.seconds,
            "parts": parts,
            "confidence": "Review independent build and fit"
            if t.children
            else "Source order only",
        }
    return {
        "model": m.digest,
        "counts": dict(Counter(d.kind for d in m.defs.values())),
        "unused_models": [
            k for k, d in m.defs.items() if d.kind == "model" and k not in definitions
        ],
        "repeated": {k: n for k, n in definitions.items() if n > 1},
        "coincident": [v for v in locations.values() if len(v) > 1],
        "assemblies": {k: vars(a) for k, a in m.assemblies.items()},
        "tasks": tasks,
        "local_steps": sum(len({r.step for r in m.defs[k].refs}) for k in definitions),
        "meta": {k: d.meta for k, d in m.defs.items() if d.kind == "model"},
        "warnings": m.warnings,
    }


def write_audit(m, path):
    Path(path).write_text(json.dumps(audit(m), indent=2))
