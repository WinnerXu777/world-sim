"""Records for the assets the game already loads, so the catalog covers everything from day one.

The files stay where they are (output ``base: "myassets"``); only ``asset.json`` records are written. The table below covers
exactly the worldgen palette (``systems/worldgen/assets.py`` ``all_palette_paths``; a test keeps the two in sync). License facts
come from ``ASSET_LICENSE_AUDIT.md`` (2026-10-07).

    python -m tools.assets bootstrap existing [--overwrite]
    python -m tools.assets bootstrap unrecorded        image files under myassets/ that no record points to
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

from PIL import Image

from .common import Paths, add_common_args, add_provenance, iter_records, new_record, save_record

AUDIT = "ASSET_LICENSE_AUDIT.md"
HYPNOBIUS = {"source": "kit", "status": "verified", "terms_url": "myassets/licenses/MedievalVillage_LICENSE.txt",
             "notes": "Hypnobius Medieval Village Exterior: credit the artist; no redistribution of the pack; not for AI training datasets"}
ORIGINAL = {"source": "original", "status": "verified", "terms_url": "",
            "notes": "procedural, tools/generate_tileable_terrain.py"}
CLOUD = {"source": "generated", "status": "unverified", "terms_url": "",
         "notes": "cloud-model batch; generated output terms not independently verified (" + AUDIT + ")"}
LOCAL = {"source": "generated", "status": "unverified", "terms_url": "",
         "notes": "local-model batch (Qwen-Image 2.1 GGUF); model and output terms not verified (" + AUDIT + ")"}
UNKNOWN = {"source": "unknown", "status": "unverified", "terms_url": "", "notes": "not covered by " + AUDIT + "; find the source"}

# path -> (id, kind, size, pivot, license, restrictions)
EXISTING = {
    "terrain/grass.png": ("any/terrain/grass/a", "tile", (48, 48), None, HYPNOBIUS, ["no_ai_reference", "no_redistribution"]),
    "generated/sand-local-v1.png": ("any/terrain/sand-shore/src512", "tile", (512, 512), None, LOCAL, []),
    "generated/water-local-v2.png": ("any/terrain/water/src512", "tile", (512, 512), None, LOCAL, []),
    "terrain/flagstone_slate.png": ("any/terrain/flagstone-slate/a", "tile", (48, 48), None, ORIGINAL, []),
    "terrain/paving_stone.png": ("any/terrain/paving-stone/a", "tile", (48, 48), None, UNKNOWN, []),
    "buildings/wall_stone.png": ("medieval/structure/wall-stone/a", "tile", (96, 96), None, HYPNOBIUS, ["no_ai_reference", "no_redistribution"]),
    "a1/sprites/oak-a1-v1.png": ("any/nature/tree-oak/a", "sprite", (224, 208), (112, 193), CLOUD, []),
    "a1/sprites/pine-a1-v1.png": ("any/nature/tree-pine/a", "sprite", (176, 240), (88, 227), CLOUD, []),
    "a4/static/static-apple_tree-a4-v1.png": ("any/nature/tree-apple/a", "sprite", (192, 224), (96, 208), UNKNOWN, []),
    "a1/sprites/boulders-a1-v1.png": ("any/nature/boulders/a", "sprite", (128, 96), (64, 86), CLOUD, []),
    "a1/sprites/berry-bush-local-a1-v1.png": ("any/nature/berry-bush/a", "sprite", (80, 96), (40, 87), LOCAL, []),
    "a4/static/static-fern-a4-v1.png": ("any/nature/fern/a", "sprite", (80, 80), (40, 68), UNKNOWN, []),
    "a4/static/static-green_fern-a4-v1.png": ("any/nature/fern/green", "sprite", (80, 80), (40, 68), UNKNOWN, []),
    "a4/static/static-mushrooms-a4-v1.png": ("any/nature/mushrooms/a", "sprite", (64, 64), (32, 56), UNKNOWN, []),
    "a4/static/static-reeds-a4-v1.png": ("any/nature/reeds/a", "sprite", (80, 112), (40, 100), UNKNOWN, []),
    "a4/static/static-wildflowers-a4-v1.png": ("any/nature/wildflowers/a", "sprite", (80, 80), (40, 68), UNKNOWN, []),
    "a4/static/static-fallen_log-a4-v1.png": ("any/nature/fallen-log/a", "sprite", (160, 96), (80, 80), UNKNOWN, []),
    "a1/sprites/campfire-a1-v1.png": ("medieval/light_source/campfire/a", "sprite", (96, 96), (48, 86), CLOUD, []),
    "a4/static/static-deer-a4-v1.png": ("any/creature/deer/a", "sprite", (160, 160), (80, 144), UNKNOWN, []),
    "a4/static/static-goat-a4-v1.png": ("any/creature/goat/a", "sprite", (128, 128), (64, 112), UNKNOWN, []),
    "a4/static/static-sheep-a4-v1.png": ("any/creature/sheep/a", "sprite", (128, 128), (64, 112), UNKNOWN, []),
}
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")


def existing(paths: Paths, overwrite: bool = False, session: str = "unnamed") -> dict:
    done = {"written": [], "kept": [], "missing_files": []}
    for rel, (asset_id, kind, size, pivot, lic, restrictions) in EXISTING.items():
        if paths.record_path(asset_id).exists() and not overwrite:
            done["kept"].append(asset_id)
            continue
        f = paths.myassets / rel
        if f.exists():
            with Image.open(f) as im:
                size = im.size
        else:
            done["missing_files"].append(rel)
        out = {"path": rel, "base": "myassets", "size": list(size)}
        if pivot:
            out["pivot"] = list(pivot)
        rec = new_record(asset_id, kind, status="approved", style_version="pre_catalog", outputs=[out], license=dict(lic),
                         review={"by": "pre-catalog", "date": "", "notes": "in use by the game before the catalog existed"})
        if restrictions:
            rec["restrictions"] = list(restrictions)
        add_provenance(rec, "bootstrap", "bootstrap", session, notes=f"record created for an existing file; see {AUDIT}")
        save_record(paths, rec)
        done["written"].append(asset_id)
    return done


def unrecorded(paths: Paths) -> list[str]:
    known = set()
    for rec in iter_records(paths):
        for o in rec["outputs"]:
            known.add(paths.resolve_output(rec["id"], o).resolve())
    out = []
    if not paths.myassets.exists():
        return out
    for f in sorted(paths.myassets.rglob("*")):
        if f.suffix.lower() not in IMAGE_EXT or not f.is_file():
            continue
        rel = f.relative_to(paths.myassets)
        if rel.parts[0] in ("catalog", "3D"):
            continue
        if f.resolve() not in known:
            out.append(rel.as_posix())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bootstrap", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("existing")
    e.add_argument("--overwrite", action="store_true")
    sub.add_parser("unrecorded")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.cmd == "existing":
        r = existing(paths, a.overwrite, a.session)
        print(f"written {len(r['written'])}, kept {len(r['kept'])}")
        for rel in r["missing_files"]:
            print(f"  file not found (record written with the size from the code): {rel}")
    else:
        files = unrecorded(paths)
        for rel in files:
            print(rel)
        print(f"{len(files)} image files without a record")
    return 0


if __name__ == "__main__":
    sys.exit(main())
