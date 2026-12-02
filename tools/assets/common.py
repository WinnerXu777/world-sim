"""Shared pieces of the asset pipeline: paths, asset ids, the ``asset.json`` record, status transitions.

Layout (design_docs/designs/1201_art_assets_design.md section 4):

    myassets/catalog/_style/ _queue/ _prompts/ _outbox/ _inbox/ _reports/
    myassets/catalog/<era>/<function>/<family>/<variant>/asset.json, ref/, src/, out/2d/, checks.json
    myassets/3D/<era>/<function>/<family>/<variant>/src/, out/      (3D files only)

Output paths in a record are relative to a base: ``record`` (the record folder), ``myassets`` (assets the game already loads)
or ``3d`` (the asset's folder under myassets/3D).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
from pathlib import Path
from typing import Iterator, Optional

ROOT = Path(__file__).resolve().parents[2]
PROMPTS_SHIPPED = Path(__file__).resolve().parent / "prompts"

ERAS = ("any", "medieval", "early_modern", "modern", "cyberpunk")
KINDS = ("sprite", "tile", "tileset", "character_sheet", "texture", "prop3d", "character3d", "reference")
STATUSES = ("requested", "reference", "draft", "review", "approved", "rejected")
BASES = ("record", "myassets", "3d")
LICENSE_SOURCES = ("generated", "kit", "cc0", "original", "unknown")
LICENSE_STATUSES = ("verified", "unverified")
TRANSITIONS = {
    "requested": {"reference", "rejected"},
    "reference": {"draft", "requested", "rejected"},
    "draft": {"draft", "review", "rejected"},
    "review": {"approved", "rejected", "draft"},
    "approved": {"draft"},
    "rejected": {"requested"},
}
_PART = r"[a-z0-9]+(?:[-_][a-z0-9]+)*"
ID_RE = re.compile(rf"^({_PART})/({_PART})/({_PART})/({_PART})$")
RESERVED_DIRS = ("_style", "_queue", "_prompts", "_outbox", "_inbox", "_reports")


class PipelineError(RuntimeError):
    pass


# ---------------------------------------------------------------------------------------------------------------- paths

def default_myassets() -> Path:
    return Path(os.environ.get("EDEN_MYASSETS", ROOT / "myassets"))


class Paths:
    def __init__(self, myassets: Optional[Path] = None):
        self.myassets = Path(myassets) if myassets else default_myassets()
        self.catalog = self.myassets / "catalog"
        self.three_d = self.myassets / "3D"

    def sub(self, name: str) -> Path:
        assert name in RESERVED_DIRS
        return self.catalog / name

    def record_dir(self, asset_id: str) -> Path:
        parse_id(asset_id)
        return self.catalog.joinpath(*asset_id.split("/"))

    def record_path(self, asset_id: str) -> Path:
        return self.record_dir(asset_id) / "asset.json"

    def three_d_dir(self, asset_id: str) -> Path:
        parse_id(asset_id)
        return self.three_d.joinpath(*asset_id.split("/"))

    def resolve_output(self, asset_id: str, out: dict) -> Path:
        base = out.get("base", "record")
        if base == "record":
            return self.record_dir(asset_id) / out["path"]
        if base == "myassets":
            return self.myassets / out["path"]
        if base == "3d":
            return self.three_d_dir(asset_id) / out["path"]
        raise PipelineError(f"unknown output base {base!r}")


def add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--myassets", type=Path, default=None, help="myassets root (default: $EDEN_MYASSETS or <repo>/myassets)")
    p.add_argument("--session", default=os.environ.get("EDEN_ASSET_SESSION", "unnamed"), help="session name for provenance")


# ------------------------------------------------------------------------------------------------------------------- ids

def parse_id(asset_id: str) -> dict:
    m = ID_RE.match(asset_id or "")
    if not m:
        raise PipelineError(f"bad asset id {asset_id!r}: expected <era>/<function>/<family>/<variant>, lowercase")
    era, function, family, variant = m.groups()
    if era not in ERAS:
        raise PipelineError(f"bad asset id {asset_id!r}: era {era!r} not in {ERAS}")
    return {"era": era, "function": function, "family": family, "variant": variant}


def slug(asset_id: str) -> str:
    """File-name-safe form of an id (``medieval/work_site/forge/a`` -> ``medieval__work_site__forge__a``)."""
    parse_id(asset_id)
    return asset_id.replace("/", "__")


def unslug(name: str) -> str:
    return name.replace("__", "/")


def today() -> str:
    return _dt.date.today().isoformat()


# --------------------------------------------------------------------------------------------------------------- records

def new_record(asset_id: str, kind: str, **fields) -> dict:
    parts = parse_id(asset_id)
    rec = {
        "id": asset_id,
        "function": parts["function"],
        "family": parts["family"],
        "era": parts["era"],
        "region": "any",
        "tags": [],
        "kind": kind,
        "status": "requested",
        "style_version": "",
        "outputs": [],
        "provenance": [],
        "derived_from": [],
        "license": {"source": "generated", "terms_url": "", "status": "unverified", "notes": ""},
        "checks": "checks.json",
        "review": {"by": "", "date": "", "notes": ""},
    }
    rec.update(fields)
    return rec


def validate_record(rec: dict) -> list[str]:
    """Return a list of problems (empty when the record is well formed)."""
    errs: list[str] = []
    required = ("id", "function", "family", "era", "region", "tags", "kind", "status", "style_version", "outputs",
                "provenance", "derived_from", "license", "checks", "review")
    for k in required:
        if k not in rec:
            errs.append(f"missing field {k}")
    if errs:
        return errs
    try:
        parts = parse_id(rec["id"])
        for k in ("era", "function", "family"):
            if rec[k] != parts[k]:
                errs.append(f"{k} {rec[k]!r} does not match the id ({parts[k]!r})")
    except PipelineError as e:
        errs.append(str(e))
    if rec["kind"] not in KINDS:
        errs.append(f"kind {rec['kind']!r} not in {KINDS}")
    if rec["status"] not in STATUSES:
        errs.append(f"status {rec['status']!r} not in {STATUSES}")
    if not isinstance(rec["tags"], list):
        errs.append("tags must be a list")
    for i, out in enumerate(rec["outputs"] if isinstance(rec["outputs"], list) else []):
        if not isinstance(out, dict) or "path" not in out:
            errs.append(f"outputs[{i}] needs a path")
            continue
        if out.get("base", "record") not in BASES:
            errs.append(f"outputs[{i}].base {out.get('base')!r} not in {BASES}")
        if "size" in out and (not isinstance(out["size"], list) or len(out["size"]) != 2):
            errs.append(f"outputs[{i}].size must be [w, h]")
        if "pivot" in out and (not isinstance(out["pivot"], list) or len(out["pivot"]) != 2):
            errs.append(f"outputs[{i}].pivot must be [x, y]")
    if not isinstance(rec["outputs"], list):
        errs.append("outputs must be a list")
    for i, p in enumerate(rec["provenance"] if isinstance(rec["provenance"], list) else []):
        for k in ("step", "tool", "date"):
            if not isinstance(p, dict) or not p.get(k):
                errs.append(f"provenance[{i}] needs {k}")
    lic = rec["license"]
    if not isinstance(lic, dict):
        errs.append("license must be an object")
    else:
        if lic.get("source") not in LICENSE_SOURCES:
            errs.append(f"license.source {lic.get('source')!r} not in {LICENSE_SOURCES}")
        if lic.get("status") not in LICENSE_STATUSES:
            errs.append(f"license.status {lic.get('status')!r} not in {LICENSE_STATUSES}")
    return errs


def load_record(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def save_record(paths: Paths, rec: dict) -> Path:
    errs = validate_record(rec)
    if errs:
        raise PipelineError(f"{rec.get('id')}: invalid record: " + "; ".join(errs))
    path = paths.record_path(rec["id"])
    save_json(path, rec)
    return path


def get_record(paths: Paths, asset_id: str) -> dict:
    path = paths.record_path(asset_id)
    if not path.exists():
        raise PipelineError(f"no record for {asset_id} ({path})")
    return load_record(path)


def iter_records(paths: Paths) -> Iterator[dict]:
    if not paths.catalog.exists():
        return
    for path in sorted(paths.catalog.rglob("asset.json")):
        rel = path.relative_to(paths.catalog)
        if rel.parts and rel.parts[0].startswith("_"):
            continue
        yield load_record(path)


def set_status(rec: dict, status: str) -> None:
    cur = rec["status"]
    if status not in STATUSES:
        raise PipelineError(f"unknown status {status!r}")
    if status != cur and status not in TRANSITIONS[cur]:
        raise PipelineError(f"{rec['id']}: cannot go from {cur} to {status}")
    rec["status"] = status


def add_provenance(rec: dict, step: str, tool: str, session: str, **fields) -> None:
    entry = {"step": step, "tool": tool, "model_or_version": "", "date": today(), "session": session}
    entry.update(fields)
    rec["provenance"].append(entry)


def restricted_outputs(paths: Paths) -> set[Path]:
    """Files whose license forbids use as AI references or training data (``restrictions`` contains ``no_ai_reference``)."""
    out: set[Path] = set()
    for rec in iter_records(paths):
        if "no_ai_reference" in rec.get("restrictions", []):
            for o in rec["outputs"]:
                out.add(paths.resolve_output(rec["id"], o).resolve())
    return out
