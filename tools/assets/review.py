"""S3 select and S7 review.

    python -m tools.assets review select --id ID --candidate 2      pick ref/cand-2.* as the source for cleanup
    python -m tools.assets review list [--status review]
    python -m tools.assets review approve --id ID --by NAME [--notes TEXT]
    python -m tools.assets review reject --id ID --by NAME --reason TEXT

Approve needs status ``review`` (the automatic checks passed). A rejection reason is also appended to the notes file of the
item's prompt template (``_prompts/<template>.notes.md``) so the next batch learns from it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from . import asset_queue
from .common import Paths, PipelineError, add_common_args, get_record, iter_records, save_record, set_status, today


def select(paths: Paths, asset_id: str, candidate: int) -> dict:
    rec = get_record(paths, asset_id)
    ref = paths.record_dir(asset_id) / "ref"
    matches = sorted(ref.glob(f"cand-{candidate}.*"))
    if not matches:
        raise PipelineError(f"{asset_id}: no candidate {candidate} in {ref}")
    rec["selected"] = f"ref/{matches[0].name}"
    if rec["status"] == "requested":
        set_status(rec, "reference")
    save_record(paths, rec)
    return rec


def approve(paths: Paths, asset_id: str, by: str, notes: str = "") -> dict:
    rec = get_record(paths, asset_id)
    if rec["status"] != "review":
        raise PipelineError(f"{asset_id}: status {rec['status']}; only assets in review (checks passed) can be approved")
    checks = paths.record_dir(asset_id) / rec.get("checks", "checks.json")
    if not checks.exists() or not json.loads(checks.read_text(encoding="utf-8")).get("passed"):
        raise PipelineError(f"{asset_id}: checks missing or failed; run python -m tools.assets check --id {asset_id}")
    set_status(rec, "approved")
    rec["review"] = {"by": by, "date": today(), "notes": notes}
    save_record(paths, rec)
    return rec


def reject(paths: Paths, asset_id: str, by: str, reason: str) -> dict:
    if not reason.strip():
        raise PipelineError("a rejection needs a reason")
    rec = get_record(paths, asset_id)
    set_status(rec, "rejected")
    rec["review"] = {"by": by, "date": today(), "notes": reason}
    save_record(paths, rec)
    template = None
    try:
        template = next((it["template"] for it in asset_queue.load_queue(paths)["items"] if it["id"] == asset_id), None)
    except PipelineError:
        pass
    if template:
        notes = paths.sub("_prompts") / f"{template}.notes.md"
        notes.parent.mkdir(parents=True, exist_ok=True)
        with open(notes, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"- {today()} {asset_id}: {reason}\n")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="review", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--id", required=True)
    s.add_argument("--candidate", type=int, required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--status", default="review")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("--id", required=True)
        p.add_argument("--by", required=True)
        p.add_argument("--notes" if name == "approve" else "--reason", default="", required=name == "reject")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.cmd == "select":
        print(f"{a.id}: selected {select(paths, a.id, a.candidate)['selected']}")
    elif a.cmd == "list":
        for rec in iter_records(paths):
            if rec["status"] == a.status:
                print(rec["id"])
    elif a.cmd == "approve":
        approve(paths, a.id, a.by, a.notes)
        print(f"{a.id}: approved")
    elif a.cmd == "reject":
        reject(paths, a.id, a.by, a.reason)
        print(f"{a.id}: rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
