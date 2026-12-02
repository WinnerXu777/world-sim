"""The work queue: which assets to make, in which batch, with which template, size and pivot.

Sources: the worldgen gap list (``systems/worldgen/assets.py`` ``GAPS``; each gap is expanded into concrete items below) and the
owner's requests in ``_queue/requests.json`` (a list of items of the same shape). Item status comes from the records.

    python -m tools.assets queue build
    python -m tools.assets queue next [--batch B1]
    python -m tools.assets queue claim --batch B1 --session my-session
    python -m tools.assets queue status
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from .common import Paths, PipelineError, add_common_args, get_record, parse_id, save_json, today

# Batch B1 order (art assets design, section 11)
GAP_ORDER = ("G-WATER-SAND-48", "G-GROUND-TYPES", "G-TERRAIN-TRANSITIONS", "G-DECOR-TILES", "G-TREES", "G-ORE-STONE",
             "G-ANIMALS", "G-RESOURCE-MARKERS", "G-POI-ART", "G-CROPS")
SKIPPED_GAPS = {"G-BRIDGES": "not missing: the art exists, placing it needs path-aware generator logic"}


def _tile(asset_id, obj, template="ground_tiles", **slots):
    return {"id": asset_id, "kind": "tile", "template": template, "size": [48, 48], "pivot": None,
            "slots": {"object": obj, **slots}}


def _sprite(asset_id, obj, size, pivot, materials="", notes="", **slots):
    item = {"id": asset_id, "kind": "sprite", "template": "sprite_prop", "size": list(size), "pivot": list(pivot),
            "slots": {"object": obj, "materials": materials, **slots}}
    if notes:
        item["notes"] = notes
    return item


def _tileset(asset_id, a, b):
    return {"id": asset_id, "kind": "tileset", "template": "autotile", "size": [48, 48], "pivot": None, "grid": [8, 6],
            "slots": {"object": f"{a} to {b} transition", "surface_a": a, "surface_b": b}}


OAK = ((224, 208), (112, 193))
ORE = ((96, 96), (48, 86))
ANIMAL = ((128, 128), (64, 112))
SMALL = ((64, 64), (32, 56))
ASSUMED = "size not given in the gap list; assumed, confirm in review"

GAP_ITEMS = {
    "G-WATER-SAND-48": [
        _tile("any/terrain/water/a", "calm water"),
        _tile("any/terrain/sand-shore/a", "shore sand"),
        _tile("any/terrain/water-shallow/a", "shallow water over sand, a fordable river crossing"),
        _tile("any/terrain/water-deep/a", "deep dark water"),
    ],
    "G-GROUND-TYPES": [
        _tile("any/terrain/forest-floor/a", "forest floor with leaf litter"),
        _tile("any/terrain/mud/a", "wet mud and marsh ground"),
        _tile("any/terrain/sand-desert/a", "hot desert sand, distinct from shore sand"),
        _tile("any/terrain/snow/a", "snow and tundra ground"),
        _tile("any/terrain/rock-ground/a", "mountain rock ground"),
        _tile("any/terrain/cliff-face/a", "cliff face edge"),
        _tile("any/terrain/path-worn/a", "worn dirt footpath"),
    ],
    "G-TERRAIN-TRANSITIONS": [
        _tileset("any/terrain/grass-sand-transition/blob47", "grass", "sand"),
        _tileset("any/terrain/sand-water-transition/blob47", "sand", "water"),
        _tileset("any/terrain/grass-rock-transition/blob47", "grass", "rock"),
        _tileset("any/terrain/grass-forest-floor-transition/blob47", "grass", "forest floor"),
    ],
    "G-DECOR-TILES": [
        _tile(f"any/decoration/{fam}/a", obj, template="decor_overlay") for fam, obj in (
            ("grass-tufts", "grass tufts"), ("pebbles", "scattered pebbles"), ("shore-foam", "shore foam"),
            ("wet-sand-edge", "wet sand edge"), ("flower-patch", "small flower patch"), ("footpath-stones", "footpath stones"))
    ],
    "G-TREES": [
        _sprite("any/nature/tree-birch/a", "birch tree", *OAK, "white bark, light green leaves"),
        _sprite("any/nature/tree-dead/a", "dead bare tree", *OAK, "grey weathered wood"),
        _sprite("any/nature/tree-palm/a", "desert palm tree", *OAK, "palm fronds, ringed trunk"),
        _sprite("any/nature/tree-sapling/a", "young sapling", *OAK, "thin trunk, few leaves"),
        _sprite("any/nature/tree-stump/a", "cut tree stump", (64, 64), (32, 56), "fresh cut wood rings"),
        _sprite("any/nature/thicket/a", "dense thicket of shrubs", *OAK, "tangled branches and leaves"),
    ],
    "G-ORE-STONE": [
        item for fam, obj, mat in (
            ("stone-node", "stone node", "grey stone"), ("ore-iron", "iron ore outcrop", "rock with rusty iron veins"),
            ("ore-copper", "copper ore outcrop", "rock with green-blue copper veins"),
            ("coal-seam", "coal seam", "black coal in rock"), ("clay-bank", "clay bank", "wet red-brown clay"))
        for item in (_sprite(f"any/resource/{fam}/a", obj, *ORE, mat),
                     _sprite(f"any/resource/{fam}/depleted", f"{obj}, mined out and depleted", *ORE, mat))
    ],
    "G-ANIMALS": [
        _sprite("any/creature/wolf/a", "wolf", *ANIMAL, "grey fur", notes="ideally 4-direction walk strips like characters/"),
        _sprite("any/creature/boar/a", "wild boar", *ANIMAL, "dark bristly fur"),
        _sprite("any/creature/fox/a", "fox", *ANIMAL, "red fur", notes="size not given for fox; uses the animal size"),
        _sprite("any/creature/rabbit/a", "rabbit", *SMALL, "brown fur"),
        _sprite("any/creature/bird/a", "small bird", *SMALL, "brown feathers"),
        _sprite("any/creature/fish/a", "fish silhouette seen through water", *SMALL, "dark shape in water", notes=ASSUMED),
    ],
    "G-RESOURCE-MARKERS": [
        _tile("any/marker/fish-spot/a", "ripples marking a fishing spot", template="decor_overlay"),
        _sprite("any/nature/berry-bush/bare", "berry bush with all berries picked", (80, 96), (40, 87), "green leaves"),
        _sprite("any/nature/mushrooms/picked", "patch where mushrooms were picked", (64, 64), (32, 56), "soil and stems"),
        _sprite("any/nature/reeds/cut", "cut reed bed", (80, 112), (40, 100), "cut reed stalks"),
    ],
    "G-POI-ART": [
        _sprite("medieval/structure/ruined-wall/segment", "ruined stone wall segment", (96, 96), (48, 86), "old stone, moss"),
        _sprite("medieval/structure/ruined-wall/corner", "ruined stone wall corner", (96, 96), (48, 86), "old stone, moss"),
        _sprite("medieval/structure/pillar-broken/a", "broken stone pillar", (64, 96), (32, 88), "old stone", notes=ASSUMED + " (pivot)"),
        _sprite("medieval/religious_site/wayside-shrine/a", "small wayside shrine", (96, 128), (48, 118), "stone and wood"),
        _sprite("any/structure/cave-entrance/a", "cave entrance in a rock face", (144, 112), (72, 104), "rock"),
        _sprite("medieval/dwelling/tent/ruined-camp", "worn canvas tent of an abandoned camp", (128, 112), (64, 104),
                "patched canvas, wooden poles", notes=ASSUMED),
        _sprite("medieval/furniture/bedroll/a", "rolled-out bedroll", (64, 48), (32, 42), "wool blanket", notes=ASSUMED),
    ],
    "G-CROPS": [
        *(_tile(f"any/crop/wheat/{stage}", f"wheat, {stage} growth stage", template="decor_overlay")
          for stage in ("sprout", "half", "ripe", "harvested")),
        *(_tile(f"any/crop/turnip/{stage}", f"turnip root crop, {stage} growth stage", template="decor_overlay")
          for stage in ("sprout", "half", "ripe", "harvested")),
        _tile("any/terrain/tilled-plot/a", "tilled farm plot soil"),
    ],
}


def gap_items() -> list[dict]:
    items = []
    for gap in GAP_ORDER:
        for item in GAP_ITEMS[gap]:
            items.append({**item, "batch": "B1", "gap": gap})
    return items


def load_requests(paths: Paths) -> list[dict]:
    path = paths.sub("_queue") / "requests.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        reqs = json.load(f)
    out = []
    for r in reqs:
        if "id" not in r or "kind" not in r:
            raise PipelineError(f"request without id or kind: {r}")
        parse_id(r["id"])
        out.append({"template": "sprite_prop", "size": None, "pivot": None, "slots": {}, "batch": "REQ", **r})
    return out


def queue_path(paths: Paths) -> Path:
    return paths.sub("_queue") / "asset_queue.json"


def load_queue(paths: Paths) -> dict:
    path = queue_path(paths)
    if not path.exists():
        raise PipelineError(f"no queue at {path}; run: python -m tools.assets queue build")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build(paths: Paths) -> dict:
    claims = {}
    if queue_path(paths).exists():
        for it in load_queue(paths)["items"]:
            if it.get("claimed_by"):
                claims[it["id"]] = it["claimed_by"]
    items, seen = [], set()
    for it in gap_items() + load_requests(paths):
        if it["id"] in seen:
            raise PipelineError(f"duplicate queue id {it['id']}")
        seen.add(it["id"])
        try:
            it["status"] = get_record(paths, it["id"])["status"]
        except PipelineError:
            it["status"] = "missing"
        if it["id"] in claims:
            it["claimed_by"] = claims[it["id"]]
        items.append(it)
    q = {"generated": today(), "items": items}
    save_json(queue_path(paths), q)
    return q


def batch_items(q: dict, batch: str) -> list[dict]:
    return [it for it in q["items"] if it["batch"] == batch]


def next_batch(q: dict) -> str | None:
    for it in q["items"]:
        if it["status"] != "approved":
            return it["batch"]
    return None


def open_items(q: dict, batch: str, gap: str | None = None) -> list[dict]:
    return [it for it in batch_items(q, batch) if it["status"] != "approved" and (gap is None or it.get("gap") == gap)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="queue", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    n = sub.add_parser("next")
    n.add_argument("--batch")
    c = sub.add_parser("claim")
    c.add_argument("--batch", required=True)
    c.add_argument("--gap")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.cmd == "build":
        q = build(paths)
        print(f"queue: {len(q['items'])} items -> {queue_path(paths)}")
        return 0
    q = load_queue(paths)
    if a.cmd == "next":
        batch = a.batch or next_batch(q)
        if batch is None:
            print("everything in the queue is approved")
            return 0
        items = open_items(q, batch)
        gap = items[0].get("gap") if items else None
        print(f"batch {batch}" + (f", next gap {gap}" if gap else "") + f": {len(items)} open items")
        for it in items:
            print(f"  {it['status']:<10} {it['id']}  ({it['kind']}, {it['template']}" + (f", {it['size'][0]}x{it['size'][1]}" if it.get("size") else "") + ")")
        return 0
    if a.cmd == "claim":
        n_claimed = 0
        for it in open_items(q, a.batch, a.gap):
            it["claimed_by"] = a.session
            n_claimed += 1
        save_json(queue_path(paths), q)
        print(f"{a.session} claimed {n_claimed} items of batch {a.batch}" + (f" ({a.gap})" if a.gap else ""))
        return 0
    if a.cmd == "status":
        counts: dict = {}
        for it in q["items"]:
            counts.setdefault(it["batch"], {}).setdefault(it["status"], 0)
            counts[it["batch"]][it["status"]] += 1
        for batch, c in counts.items():
            print(batch, ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
