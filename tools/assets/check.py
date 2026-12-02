"""S6 automatic checks -> ``checks.json``; a draft that passes moves to ``review``.

Each check gives ``pass``, ``warn`` (reported, does not block), ``fail`` (blocks) or ``skip`` (not applicable or no tool here).

    python -m tools.assets check --id ID
    python -m tools.assets check --batch B1 [--gap G-TREES]
    python -m tools.assets check --all
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

import numpy as np

from . import asset_queue, imageops as io
from .cleanup2d import OVERLAY_FUNCTIONS, palette_path
from .common import Paths, PipelineError, add_common_args, get_record, iter_records, save_json, save_record, set_status, today, validate_record

TRI_BUDGET = {"prop3d": 20000, "character3d": 50000}
SEAM_LIMIT = 2.5            # wrap-around edge difference / typical neighbour difference
PALETTE_MIN = 0.99
BORDER_OPAQUE_MAX = 0.005


# ------------------------------------------------------------------------------------------------------------------ glTF

def glb_stats(path: Path) -> dict:
    """Triangle count and bounding box of a binary glTF (.glb), from the JSON chunk only."""
    data = path.read_bytes()
    magic, version, _length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError("not a glTF 2.0 binary")
    clen, ctype = struct.unpack_from("<I4s", data, 12)
    if ctype != b"JSON":
        raise ValueError("first chunk is not JSON")
    gltf = json.loads(data[20:20 + clen])
    acc = gltf.get("accessors", [])
    tris, lo, hi = 0, [float("inf")] * 3, [float("-inf")] * 3
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mode = prim.get("mode", 4)
            if mode != 4:
                continue
            if "indices" in prim:
                tris += acc[prim["indices"]]["count"] // 3
            else:
                tris += acc[prim["attributes"]["POSITION"]]["count"] // 3
            pos = acc[prim["attributes"]["POSITION"]]
            if "min" in pos and "max" in pos:
                lo = [min(a, b) for a, b in zip(lo, pos["min"])]
                hi = [max(a, b) for a, b in zip(hi, pos["max"])]
    size = [h - l for l, h in zip(lo, hi)] if tris and lo[0] != float("inf") else None
    return {"triangles": tris, "size": size}


# ---------------------------------------------------------------------------------------------------------------- checks

def _r(name, status, detail=""):
    return {"check": name, "status": status, "detail": detail}


def check_record(paths: Paths, rec: dict) -> list[dict]:
    res = []
    errs = validate_record(rec)
    res.append(_r("record_valid", "fail" if errs else "pass", "; ".join(errs)))
    expected = paths.record_path(rec["id"])
    res.append(_r("record_location", "pass" if expected.exists() else "fail", str(expected.relative_to(paths.myassets))))
    pre_catalog = all(o.get("base") == "myassets" for o in rec["outputs"]) and rec["outputs"]
    if rec["provenance"]:
        res.append(_r("provenance", "pass", f"{len(rec['provenance'])} steps"))
    else:
        res.append(_r("provenance", "warn" if pre_catalog else "fail",
                      "asset predates the catalog; provenance only in ASSET_LICENSE_AUDIT.md" if pre_catalog else "no provenance"))
    lic = rec.get("license", {})
    res.append(_r("license", "pass" if lic.get("status") == "verified" else "warn",
                  f"{lic.get('source')}, {lic.get('status')}" + (f": {lic['notes']}" if lic.get("notes") else "")))
    if not rec["outputs"]:
        res.append(_r("outputs", "fail", "no outputs"))
    return res


def check_2d(paths: Paths, rec: dict, item: dict) -> list[dict]:
    res = []
    pal_file = palette_path(paths, rec.get("style_version", ""))
    palette = io.load_palette(pal_file) if pal_file.exists() else None
    for out in rec["outputs"]:
        path = paths.resolve_output(rec["id"], out)
        tag = out["path"]
        if not path.exists():
            res.append(_r("output_exists", "fail", f"{tag} missing"))
            continue
        arr = io.load_rgba(path)
        h, w = arr.shape[:2]
        if "size" in out:
            res.append(_r("size", "pass" if [w, h] == out["size"] else "fail", f"{tag}: {w}x{h}, expected {out['size'][0]}x{out['size'][1]}"))
        if item.get("size") and rec["kind"] in ("sprite", "tile") and out.get("base", "record") == "record":
            res.append(_r("size_matches_request", "pass" if [w, h] == list(item["size"]) else "fail", f"{tag}: request {item['size']}"))
        if rec["kind"] == "sprite":
            pv = out.get("pivot") or item.get("pivot")
            if not pv:
                res.append(_r("pivot", "fail", f"{tag}: no pivot"))
            else:
                inside = 0 <= pv[0] < w and 0 <= pv[1] < h
                bb = io.opaque_bbox(arr)
                if not inside or bb is None:
                    res.append(_r("pivot", "fail", f"{tag}: pivot {pv} outside the image or image empty"))
                else:
                    gap = abs(bb[3] - pv[1])
                    res.append(_r("pivot", "pass" if gap <= max(4, int(0.08 * h)) else "warn",
                                  f"{tag}: lowest opaque row {bb[3]}, pivot y {pv[1]}"))
            a = arr[..., 3]
            border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
            frac = float((border > 0).mean())
            res.append(_r("transparent_border", "pass" if frac <= BORDER_OPAQUE_MAX else "fail", f"{tag}: {frac:.1%} of the border opaque"))
            stray = io.small_components(arr) if w * h <= 512 * 512 else None
            res.append(_r("stray_pixels", "skip" if stray is None else ("pass" if stray == 0 else "warn"),
                          "image too large to scan" if stray is None else f"{tag}: {stray} islands under 4 px"))
        if rec["kind"] == "tile" and rec["function"] not in OVERLAY_FUNCTIONS:
            ratio = io.seam_ratio(arr)
            res.append(_r("seamless", "pass" if ratio <= SEAM_LIMIT else "fail", f"{tag}: edge/neighbour difference {ratio:.2f} (limit {SEAM_LIMIT})"))
            res.append(_r("opaque_tile", "pass" if (arr[..., 3] == 255).all() else "fail", tag))
        if palette is not None and out.get("base", "record") == "record":
            cov = io.palette_coverage(arr, palette)
            res.append(_r("palette", "pass" if cov >= PALETTE_MIN else "fail", f"{tag}: {cov:.1%} of opaque pixels in {pal_file.name}"))
        else:
            res.append(_r("palette", "skip", "no palette for this style version" if palette is None else "pre-catalog asset"))
    res.append(_r("no_text", "skip", "no OCR engine in the pipeline; reviewer checks by eye"))
    return res


def check_3d(paths: Paths, rec: dict, item: dict) -> list[dict]:
    res = []
    budget = rec.get("budget_tris") or item.get("budget_tris") or TRI_BUDGET.get(rec["kind"])
    glbs = [o for o in rec["outputs"] if o["path"].endswith(".glb")]
    if not glbs:
        return [_r("glb_present", "fail", "no .glb output")]
    for out in glbs:
        path = paths.resolve_output(rec["id"], out)
        if not path.exists():
            res.append(_r("output_exists", "fail", f"{out['path']} missing"))
            continue
        try:
            st = glb_stats(path)
        except (ValueError, KeyError, struct.error) as e:
            res.append(_r("glb_valid", "fail", f"{out['path']}: {e}"))
            continue
        is_lod = "_lod" in Path(out["path"]).stem
        if budget and not is_lod:
            res.append(_r("triangle_budget", "pass" if st["triangles"] <= budget else "fail", f"{out['path']}: {st['triangles']} / {budget}"))
        want = rec.get("size_m")
        if want and st["size"] and not is_lod:
            biggest, target = max(st["size"]), max(want) if isinstance(want, list) else float(want)
            ok = abs(biggest - target) <= 0.1 * target
            res.append(_r("real_world_scale", "pass" if ok else "fail", f"{out['path']}: largest extent {biggest:.2f} m, expected {target:.2f} m"))
    stems = [Path(o["path"]).stem for o in glbs]
    has_lods = any(s.endswith("_lod1") for s in stems) and any(s.endswith("_lod2") for s in stems)
    res.append(_r("lods", "pass" if has_lods else "warn", "LOD1 and LOD2 present" if has_lods else "LOD1/LOD2 missing"))
    res.append(_r("manifold_uv_texel", "skip", "needs Blender (blender_batch); not run here"))
    return res


def run_checks(paths: Paths, asset_id: str) -> dict:
    rec = get_record(paths, asset_id)
    item = {}
    try:
        item = next((it for it in asset_queue.load_queue(paths)["items"] if it["id"] == asset_id), {})
    except PipelineError:
        pass
    results = check_record(paths, rec)
    if rec["outputs"]:
        results += check_3d(paths, rec, item) if rec["kind"] in ("prop3d", "character3d") else check_2d(paths, rec, item)
    passed = not any(r["status"] == "fail" for r in results)
    report = {"id": asset_id, "date": today(), "passed": passed, "results": results}
    save_json(paths.record_dir(asset_id) / rec.get("checks", "checks.json"), report)
    if passed and rec["status"] == "draft":
        set_status(rec, "review")
        save_record(paths, rec)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--id")
    g.add_argument("--batch")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--gap")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.id:
        ids = [a.id]
    elif a.all:
        ids = [r["id"] for r in iter_records(paths)]
    else:
        ids = [it["id"] for it in asset_queue.batch_items(asset_queue.load_queue(paths), a.batch)
               if (a.gap is None or it.get("gap") == a.gap) and paths.record_path(it["id"]).exists()]
    failed = 0
    if not a.id:
        waiting = [i for i in ids if get_record(paths, i)["status"] in ("requested", "reference")]
        if waiting:
            print(f"{len(waiting)} records not checked yet (no cleaned output: status requested or reference)")
        ids = [i for i in ids if i not in waiting]
    for asset_id in ids:
        rep = run_checks(paths, asset_id)
        failed += not rep["passed"]
        bad = [r for r in rep["results"] if r["status"] in ("fail", "warn")]
        print(f"{'PASS' if rep['passed'] else 'FAIL'} {asset_id}" + (f"  ({len(bad)} fail/warn)" if bad else ""))
        for r in rep["results"] if a.verbose else bad:
            print(f"    {r['status']:<5} {r['check']}: {r['detail']}")
    print(f"{len(ids) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
