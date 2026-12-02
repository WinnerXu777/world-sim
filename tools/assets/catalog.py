"""S8 catalog: rebuild ``catalog.json``, the coverage report and the queue statuses.

Coverage levels follow the renderer's fallback chain (1201 open-world design, OW-P8):
  1 exact     an approved asset with exactly this id
  2 family    another approved variant of the same function and family (a palette swap or variant can stand in)
  3 generic   nothing approved in the family; the client falls back to a generic icon for the kind

    python -m tools.assets catalog build
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from . import asset_queue
from .common import Paths, PipelineError, add_common_args, iter_records, save_json, today

LEVELS = {1: "exact", 2: "family", 3: "generic"}


def coverage(records: list[dict], items: list[dict]) -> list[dict]:
    approved = {r["id"] for r in records if r["status"] == "approved"}
    fams = {(r["function"], r["family"]) for r in records if r["status"] == "approved"}
    rows = []
    for it in items:
        _era, function, family, _variant = it["id"].split("/")
        level = 1 if it["id"] in approved else 2 if (function, family) in fams else 3
        rows.append({"id": it["id"], "batch": it["batch"], "gap": it.get("gap", ""), "level": level, "level_name": LEVELS[level],
                     "status": it.get("status", "missing")})
    return rows


def build(paths: Paths) -> dict:
    records = list(iter_records(paths))
    try:
        q = asset_queue.build(paths)
        items = q["items"]
    except PipelineError:
        items = []
    assets = []
    for r in records:
        assets.append({
            "id": r["id"], "kind": r["kind"], "status": r["status"], "era": r["era"], "function": r["function"],
            "family": r["family"], "variant": r["id"].rsplit("/", 1)[1], "region": r.get("region", "any"), "tags": r["tags"],
            "outputs": [{**o, "resolved": paths.resolve_output(r["id"], o).relative_to(paths.myassets).as_posix()} for o in r["outputs"]],
            "license_status": r["license"]["status"], "restrictions": r.get("restrictions", []),
        })
    cov = coverage(records, items)
    by_status: dict = {}
    for r in records:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    unverified = sorted(r["id"] for r in records if r["license"]["status"] != "verified")
    cat = {"generated": today(), "count": len(records), "by_status": by_status, "assets": assets, "coverage": cov,
           "license_unverified": unverified}
    save_json(paths.catalog / "catalog.json", cat)
    write_report(paths, cat)
    return cat


def write_report(paths: Paths, cat: dict) -> Path:
    cov = cat["coverage"]
    counts = {n: sum(1 for c in cov if c["level"] == n) for n in LEVELS}
    lines = [f"# Asset coverage ({cat['generated']})", "",
             f"Records: {cat['count']} (" + ", ".join(f"{k} {v}" for k, v in sorted(cat["by_status"].items())) + ")", "",
             f"Queue items: {len(cov)}; exact {counts[1]}, family stand-in {counts[2]}, generic icon {counts[3]}", ""]
    if cov:
        lines += ["| Item | Batch | Gap | Level | Status |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| `{c['id']}` | {c['batch']} | {c['gap']} | {c['level']} {c['level_name']} | {c['status']} |" for c in cov]
    if cat["license_unverified"]:
        lines += ["", f"## License not verified ({len(cat['license_unverified'])})", ""]
        lines += [f"- `{i}`" for i in cat["license_unverified"]]
    path = paths.sub("_reports") / "coverage.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="catalog", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    cat = build(paths)
    counts = {n: sum(1 for c in cat["coverage"] if c["level"] == n) for n in LEVELS}
    print(f"catalog: {cat['count']} records -> {paths.catalog / 'catalog.json'}")
    print(f"coverage: exact {counts[1]}, family {counts[2]}, generic {counts[3]} -> {paths.sub('_reports') / 'coverage.md'}")
    if cat["license_unverified"]:
        print(f"license not verified: {len(cat['license_unverified'])} records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
