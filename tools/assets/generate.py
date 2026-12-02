"""S2 generate: get candidate images into each record's ``ref/``.

Three ways in:

* ``outbox``: for chat tools (ChatGPT image, Antigravity / Nano Banana Pro) writes ``_outbox/<batch>/`` with one paste-ready
  prompt file per item and a README listing the style references to attach.
* ``import``: images saved into ``_inbox/`` as ``<slug>__<anything>.<png|jpg|webp>`` (slug = id with ``/`` -> ``__``) are moved
  into the record's ``ref/`` as candidates, with provenance; the record goes to ``reference``.
* ``comfyui``: local batch generation through the ComfyUI HTTP API with a saved workflow JSON whose strings may contain
  ``{{PROMPT}}``, ``{{NEGATIVE}}``, ``{{SEED}}``, ``{{WIDTH}}``, ``{{HEIGHT}}``.

    python -m tools.assets generate outbox --batch B1 [--gap G-TREES]
    python -m tools.assets generate import --tool chatgpt-image [--model gpt-image-1] [--inbox DIR]
    python -m tools.assets generate comfyui --batch B1 --workflow wf.json [--server http://127.0.0.1:8188] [--count 4]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from . import asset_queue, brief
from .common import (Paths, PipelineError, add_common_args, add_provenance, get_record, parse_id, save_record, set_status, slug,
                     unslug)

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
TOOLS = ("chatgpt-image", "antigravity-nano-banana-pro", "gemini-app", "comfyui", "manual", "other")
NEGATIVE = "text, watermark, signature, logo, frame, border, multiple objects, cropped"


def _prompt_of(paths: Paths, asset_id: str) -> str:
    req = paths.record_dir(asset_id) / "ref" / "request.md"
    if not req.exists():
        return ""
    text = req.read_text(encoding="utf-8")
    m = re.search(r"## Prompt\n\n(.*?)\n\n## ", text, re.S)
    return m.group(1).strip() if m else ""


def outbox(paths: Paths, batch: str, gap: str | None = None, session: str = "unnamed") -> Path:
    briefs = brief.run(paths, batch, gap, session=session)
    out = paths.sub("_outbox") / (batch + (f"-{gap}" if gap else ""))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    paths.sub("_inbox").mkdir(parents=True, exist_ok=True)
    refs = sorted({p for b in briefs for p in b["refs"]})
    readme = [f"# Prompt pack: batch {batch}" + (f", {gap}" if gap else ""), "",
              "1. Attach the style references below to every request (Nano Banana Pro accepts up to 14).",
              "2. Paste each numbered prompt; generate 2 to 4 candidates.",
              f"3. Save each image into `{paths.sub('_inbox').relative_to(paths.myassets).as_posix()}/` named as the prompt file says.",
              "4. Run `python -m tools.assets generate import --tool <chatgpt-image|antigravity-nano-banana-pro|...>`.", "",
              "## Style references", ""]
    readme += [f"- {p.relative_to(paths.myassets).as_posix()}" for p in refs] or ["- none approved yet (batch S0)"]
    (out / "00_README.md").write_text("\n".join(readme) + "\n", encoding="utf-8", newline="\n")
    for i, b in enumerate(briefs, 1):
        name = f"{i:02d}_{slug(b['id'])}.txt"
        body = b["prompt"] + f"\n\n[save as: {slug(b['id'])}__1.png, {slug(b['id'])}__2.png, ...]\n"
        (out / name).write_text(body, encoding="utf-8", newline="\n")
    return out


def _add_candidate(paths: Paths, rec: dict, src: Path, tool: str, session: str, move: bool = True, **prov) -> Path:
    ref = paths.record_dir(rec["id"]) / "ref"
    ref.mkdir(parents=True, exist_ok=True)
    n = 1 + max([int(m.group(1)) for p in ref.glob("cand-*") if (m := re.match(r"cand-(\d+)", p.stem))] or [0])
    dst = ref / f"cand-{n}{src.suffix.lower()}"
    (shutil.move if move else shutil.copyfile)(str(src), str(dst))
    rec.setdefault("candidates", []).append(f"ref/{dst.name}")
    add_provenance(rec, "generate", tool, session, prompt=prov.pop("prompt", "") or _prompt_of(paths, rec["id"]),
                   candidate=f"ref/{dst.name}", **prov)
    if rec["status"] == "requested":
        set_status(rec, "reference")
    return dst


def import_inbox(paths: Paths, tool: str, model: str = "", inbox: Path | None = None, session: str = "unnamed") -> dict:
    if tool not in TOOLS:
        raise PipelineError(f"tool {tool!r} not in {TOOLS}")
    inbox = Path(inbox) if inbox else paths.sub("_inbox")
    done: dict = {"imported": [], "unmatched": []}
    if not inbox.exists():
        return done
    for f in sorted(inbox.iterdir()):
        if f.suffix.lower() not in IMAGE_EXT:
            continue
        stem = f.stem.split("__")
        asset_id = unslug("__".join(stem[:4])) if len(stem) >= 4 else ""
        try:
            parse_id(asset_id)
            rec = get_record(paths, asset_id)
        except PipelineError:
            done["unmatched"].append(f.name)
            continue
        dst = _add_candidate(paths, rec, f, tool, session, model_or_version=model)
        save_record(paths, rec)
        done["imported"].append((asset_id, dst.name))
    return done


# ------------------------------------------------------------------------------------------------------------- ComfyUI

class ComfyClient:
    """Minimal ComfyUI HTTP client: queue a workflow, wait for it, download its images."""

    def __init__(self, server: str = "http://127.0.0.1:8188", timeout: float = 600.0, poll: float = 1.0):
        self.server, self.timeout, self.poll, self.client_id = server.rstrip("/"), timeout, poll, uuid.uuid4().hex

    def _req(self, path: str, data: dict | None = None) -> bytes:
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.server + path, data=body, headers={"Content-Type": "application/json"} if body else {})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    def queue(self, workflow: dict) -> str:
        return json.loads(self._req("/prompt", {"prompt": workflow, "client_id": self.client_id}))["prompt_id"]

    def wait(self, prompt_id: str) -> dict:
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            hist = json.loads(self._req(f"/history/{prompt_id}"))
            if prompt_id in hist and hist[prompt_id].get("outputs"):
                return hist[prompt_id]["outputs"]
            time.sleep(self.poll)
        raise PipelineError(f"ComfyUI job {prompt_id} did not finish in {self.timeout:.0f} s")

    def image(self, filename: str, subfolder: str, kind: str) -> bytes:
        q = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": kind})
        return self._req(f"/view?{q}")


def fill_workflow(node, values: dict):
    if isinstance(node, dict):
        return {k: fill_workflow(v, values) for k, v in node.items()}
    if isinstance(node, list):
        return [fill_workflow(v, values) for v in node]
    if isinstance(node, str):
        whole = re.fullmatch(r"\{\{([A-Z]+)\}\}", node)
        if whole and whole.group(1) in values:
            return values[whole.group(1)]       # keeps ints as ints (seed, width, height)
        for k, v in values.items():
            node = node.replace("{{%s}}" % k, str(v))
    return node


def comfyui(paths: Paths, batch: str, workflow_path: Path, client: ComfyClient | None = None, count: int = 4,
            gap: str | None = None, seed: int | None = None, session: str = "unnamed") -> list:
    client = client or ComfyClient()
    workflow = json.loads(Path(workflow_path).read_text(encoding="utf-8"))
    rng = random.Random(seed)
    made = []
    for b in brief.run(paths, batch, gap, session=session):
        item = next(it for it in asset_queue.batch_items(asset_queue.load_queue(paths), batch) if it["id"] == b["id"])
        w, h = (item.get("size") or [1024, 1024])
        scale = max(1, 1024 // max(w, h))
        for _ in range(count):
            s = rng.randrange(2 ** 31)
            values = {"PROMPT": b["prompt"], "NEGATIVE": NEGATIVE, "SEED": s, "WIDTH": w * scale, "HEIGHT": h * scale}
            pid = client.queue(fill_workflow(workflow, values))
            for node_out in client.wait(pid).values():
                for img in node_out.get("images", []):
                    data = client.image(img["filename"], img.get("subfolder", ""), img.get("type", "output"))
                    rec = get_record(paths, b["id"])
                    tmp = paths.sub("_inbox") / f"_comfy_{uuid.uuid4().hex}{Path(img['filename']).suffix or '.png'}"
                    tmp.parent.mkdir(parents=True, exist_ok=True)
                    tmp.write_bytes(data)
                    dst = _add_candidate(paths, rec, tmp, "comfyui", session, prompt=b["prompt"], seed=s,
                                         workflow=Path(workflow_path).name)
                    save_record(paths, rec)
                    made.append((b["id"], dst.name))
    return made


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="generate", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("outbox")
    o.add_argument("--batch", required=True)
    o.add_argument("--gap")
    i = sub.add_parser("import")
    i.add_argument("--tool", required=True, choices=TOOLS)
    i.add_argument("--model", default="")
    i.add_argument("--inbox", type=Path)
    c = sub.add_parser("comfyui")
    c.add_argument("--batch", required=True)
    c.add_argument("--gap")
    c.add_argument("--workflow", required=True, type=Path)
    c.add_argument("--server", default="http://127.0.0.1:8188")
    c.add_argument("--count", type=int, default=4)
    c.add_argument("--seed", type=int)
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.cmd == "outbox":
        print(f"prompt pack: {outbox(paths, a.batch, a.gap, a.session)}")
    elif a.cmd == "import":
        r = import_inbox(paths, a.tool, a.model, a.inbox, a.session)
        for asset_id, name in r["imported"]:
            print(f"imported {asset_id}: ref/{name}")
        for name in r["unmatched"]:
            print(f"left in inbox (name does not match a record): {name}")
    elif a.cmd == "comfyui":
        for asset_id, name in comfyui(paths, a.batch, a.workflow, ComfyClient(a.server), a.count, a.gap, a.seed, a.session):
            print(f"generated {asset_id}: ref/{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
