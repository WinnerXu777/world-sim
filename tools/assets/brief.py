"""S1 brief: turn queue items into filled prompts and record stubs.

For each open item of a batch: creates ``asset.json`` (status ``requested``) if missing and writes ``ref/request.md`` with the
filled prompt, the target size and pivot, and the style references to attach. Templates come from ``_prompts/`` (copied there
from ``tools/assets/prompts/`` on first use, so the owner can edit them per catalog).

    python -m tools.assets brief --batch B1 [--gap G-TREES] [--ids any/nature/tree-birch/a ...] [--style-version 2d_style_v1]
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from . import asset_queue
from .common import (PROMPTS_SHIPPED, Paths, PipelineError, add_common_args, new_record, parse_id, restricted_outputs, save_record,
                     get_record)

TRACK_3D_KINDS = ("prop3d", "character3d", "texture")
DEFAULT_SLOTS = {"region": "", "condition": "in good condition", "background": "light grey", "materials": "natural materials",
                 "build": "average build", "clothing": "plain everyday clothes", "held": "nothing", "size_m": "true to life size",
                 "resolution": "2048x2048", "time_of_day": "midday", "weather": "clear weather"}
_SLOT = re.compile(r"\{([a-z_]+)\}")


def ensure_prompts(paths: Paths) -> Path:
    dst = paths.sub("_prompts")
    dst.mkdir(parents=True, exist_ok=True)
    for src in PROMPTS_SHIPPED.glob("*.md"):
        if not (dst / src.name).exists():
            shutil.copyfile(src, dst / src.name)
    return dst


def read_template(paths: Paths, name: str) -> str:
    path = ensure_prompts(paths) / f"{name}.md"
    if not path.exists():
        raise PipelineError(f"no prompt template {name!r} in {path.parent}")
    return path.read_text(encoding="utf-8").strip()


def fill(template: str, slots: dict) -> tuple[str, list[str]]:
    """Fill ``{slot}``s; unknown slots stay visible and are returned as missing."""
    missing: list[str] = []

    def rep(m):
        key = m.group(1)
        val = slots.get(key)
        if val is None:
            missing.append(key)
            return m.group(0)
        return str(val)

    text = _SLOT.sub(rep, template)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"\s+([,.])", r"\1", text)
    text = re.sub(r",(?:\s*,)+", ",", text)
    text = re.sub(r",\s*\.", ".", text)
    return text, sorted(set(missing))


def slots_for(paths: Paths, item: dict, style_version: str) -> dict:
    parts = parse_id(item["id"])
    era = "" if parts["era"] == "any" else parts["era"].replace("_", " ")
    s = dict(DEFAULT_SLOTS)
    s.update({"era": era, "object": parts["family"].replace("-", " ")})
    s.update({k: v for k, v in (item.get("slots") or {}).items() if v not in (None, "")})
    if item.get("size"):
        s["w"], s["h"] = item["size"]
    if item.get("pivot"):
        s["px"], s["py"] = item["pivot"]
    style_name = "style_3d" if item["kind"] in TRACK_3D_KINDS else "style_2d"
    s["style"] = read_template(paths, style_name)
    return s


def style_references(paths: Paths, era: str) -> tuple[list[Path], list[Path]]:
    """Approved references for the era (and ``any``), minus files whose license forbids AI use."""
    style = paths.sub("_style")
    found = []
    for sub in (era, "any") if era != "any" else ("any",):
        d = style / sub
        if d.is_dir():
            found += sorted(p for p in d.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    banned = restricted_outputs(paths)
    ok = [p for p in found if p.resolve() not in banned]
    return ok, [p for p in found if p.resolve() in banned]


def brief_item(paths: Paths, item: dict, style_version: str, session: str) -> dict:
    asset_id = item["id"]
    try:
        rec = get_record(paths, asset_id)
    except PipelineError:
        rec = new_record(asset_id, item["kind"], style_version=style_version,
                         tags=[t for t in re.split(r"[ ,]+", (item.get("slots") or {}).get("object", "")) if t][:8])
        if item.get("notes"):
            rec["notes"] = item["notes"]
        save_record(paths, rec)
    slots = slots_for(paths, item, style_version)
    prompt, missing = fill(read_template(paths, item["template"]), slots)
    refs, banned = style_references(paths, rec["era"])
    lines = [f"# Request: {asset_id}", "",
             f"- kind: {item['kind']}", f"- template: _prompts/{item['template']}.md", f"- style version: {style_version}"]
    if item.get("size"):
        lines.append(f"- final size: {item['size'][0]}x{item['size'][1]} px" + (f", foot pivot {item['pivot']}" if item.get("pivot") else ""))
    if item.get("grid"):
        lines.append(f"- grid: {item['grid'][0]} x {item['grid'][1]} cells")
    if item.get("notes"):
        lines.append(f"- notes: {item['notes']}")
    lines += ["", "## Prompt", "", prompt, "", "## Attach these style references", ""]
    lines += [f"- {p.relative_to(paths.myassets).as_posix()}" for p in refs] or ["- (none approved yet: run batch S0 first, or attach the closest approved art)"]
    if banned:
        lines += ["", "Not attached (license forbids AI use): " + ", ".join(p.name for p in banned)]
    lines += ["", "## Save results as", "", f"`_inbox/{asset_id.replace('/', '__')}__<anything>.png`, then run `python -m tools.assets generate import`."]
    if missing:
        lines += ["", "Unfilled slots: " + ", ".join(missing)]
    req = paths.record_dir(asset_id) / "ref" / "request.md"
    req.parent.mkdir(parents=True, exist_ok=True)
    req.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return {"id": asset_id, "prompt": prompt, "missing": missing, "request": req, "refs": refs}


def run(paths: Paths, batch: str, gap: str | None = None, ids: list[str] | None = None,
        style_version: str = "2d_style_v1", session: str = "unnamed") -> list[dict]:
    q = asset_queue.load_queue(paths)
    items = asset_queue.open_items(q, batch, gap)
    if ids:
        items = [it for it in items if it["id"] in set(ids)]
    return [brief_item(paths, it, style_version, session) for it in items]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="brief", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--gap")
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--style-version", default="2d_style_v1")
    a = ap.parse_args(argv)
    out = run(Paths(a.myassets), a.batch, a.gap, a.ids, a.style_version, a.session)
    for r in out:
        print(f"{r['id']}: {r['request']}" + (f"  [unfilled: {', '.join(r['missing'])}]" if r["missing"] else ""))
    print(f"{len(out)} briefs written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
