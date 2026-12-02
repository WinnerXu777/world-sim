"""S4 2D cleanup: turn the selected candidate into the final game image.

By kind:
* ``sprite``: background removal (flood fill from the border), trim, scale to fit, place the base on the foot pivot, crisp alpha.
* ``tile``: centre square, optional seamless cross-fade (``--seamless``, default on for terrain), resize to the tile size.
  Decoration overlays (function ``decoration``, ``marker``, ``crop``) keep transparency: background removal, no seamless pass.
* ``tileset``: split the selected sheet into the item's grid, resize every cell to the tile size, pack a sheet.
Then, when a palette is given or exists for the style version, quantise every opaque pixel to it.

    python -m tools.assets cleanup2d --id any/nature/tree-birch/a
    python -m tools.assets cleanup2d --batch B1 [--gap G-TREES]
    options: --palette FILE | --palette-from IMAGE [--colors 32] | --no-quantize; --tolerance 32; --no-seamless

The palette for a style version lives at ``_style/palettes/<style_version>.json`` ({"colors": ["#rrggbb", ...]}).
``--palette-from`` builds it from an image (for example an approved style sheet) and saves it there if none exists.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "tools.assets"

import numpy as np

from . import asset_queue, imageops as io
from .common import Paths, PipelineError, add_common_args, add_provenance, get_record, save_record, set_status

OVERLAY_FUNCTIONS = ("decoration", "marker", "crop")


def palette_path(paths: Paths, style_version: str) -> Path:
    return paths.sub("_style") / "palettes" / f"{style_version or 'unversioned'}.json"


def resolve_palette(paths: Paths, rec: dict, palette: Path | None, palette_from: Path | None, colors: int, no_quantize: bool):
    if no_quantize:
        return None, "none"
    if palette:
        return io.load_palette(palette), str(palette)
    default = palette_path(paths, rec.get("style_version", ""))
    if palette_from:
        pal = io.palette_from_image(palette_from, colors)
        if not default.exists():
            io.save_palette(pal, default, source=str(palette_from))
        return pal, f"from {palette_from.name} ({len(pal)} colours)"
    if default.exists():
        return io.load_palette(default), str(default.relative_to(paths.myassets))
    return None, "none (no palette for this style version yet)"


def _queue_item(paths: Paths, asset_id: str) -> dict:
    try:
        for it in asset_queue.load_queue(paths)["items"]:
            if it["id"] == asset_id:
                return it
    except PipelineError:
        pass
    return {}


def process(paths: Paths, asset_id: str, *, palette: Path | None = None, palette_from: Path | None = None, colors: int = 32,
            no_quantize: bool = False, tolerance: float = 32.0, seamless: bool | None = None, session: str = "unnamed") -> dict:
    rec = get_record(paths, asset_id)
    if rec["status"] not in ("reference", "draft"):
        raise PipelineError(f"{asset_id}: status {rec['status']}; cleanup needs a selected candidate (status reference or draft)")
    if not rec.get("selected"):
        raise PipelineError(f"{asset_id}: no candidate selected (python -m tools.assets review select --id ... --candidate N)")
    item = _queue_item(paths, asset_id)
    size = tuple(item.get("size") or (rec["outputs"][0]["size"] if rec["outputs"] and "size" in rec["outputs"][0] else (48, 48)))
    pivot = item.get("pivot") or (rec["outputs"][0].get("pivot") if rec["outputs"] else None)
    src = io.load_rgba(paths.record_dir(asset_id) / rec["selected"])
    pal, pal_note = resolve_palette(paths, rec, palette, palette_from, colors, no_quantize)
    kind, params = rec["kind"], {"tolerance": tolerance, "palette": pal_note}
    out_dir = paths.record_dir(asset_id) / "out" / "2d"
    name = f"{rec['family']}-{asset_id.rsplit('/', 1)[1]}"
    outputs = []

    def finish(arr):
        return io.quantize(arr, pal) if pal is not None else arr

    if kind == "sprite":
        if not pivot:
            raise PipelineError(f"{asset_id}: a sprite needs a pivot (queue item or existing output)")
        arr = io.fit_sprite(io.remove_background(src, tolerance), size, tuple(pivot))
        path = out_dir / f"{name}.png"
        io.save_rgba(finish(arr), path)
        outputs.append({"path": path.relative_to(paths.record_dir(asset_id)).as_posix(), "size": list(size), "pivot": list(pivot)})
    elif kind == "tile":
        overlay = rec["function"] in OVERLAY_FUNCTIONS
        sq = io.centre_square(src)
        if overlay:
            sq = io.remove_background(sq, tolerance)
        do_seam = (not overlay) if seamless is None else seamless
        if do_seam:
            sq = io.make_seamless(sq)
        arr = io.resize(sq, size)
        if overlay:
            arr = io.binarize_alpha(arr)
        else:
            arr[..., 3] = 255
        params["seamless"] = do_seam
        path = out_dir / f"{name}.png"
        io.save_rgba(finish(arr), path)
        outputs.append({"path": path.relative_to(paths.record_dir(asset_id)).as_posix(), "size": list(size)})
    elif kind == "tileset":
        cols, rows = item.get("grid") or (8, 6)
        cells = [finish(np.concatenate([io.resize(c, size)[..., :3], np.full(size[::-1] + (1,), 255, np.uint8)], axis=2))
                 for c in io.split_grid(src, cols, rows)]
        path = out_dir / f"{name}_sheet.png"
        io.save_rgba(io.pack_grid(cells, cols), path)
        params["grid"] = [cols, rows]
        outputs.append({"path": path.relative_to(paths.record_dir(asset_id)).as_posix(), "size": [size[0] * cols, size[1] * rows],
                        "cell": list(size), "grid": [cols, rows]})
    else:
        raise PipelineError(f"{asset_id}: cleanup2d does not handle kind {kind!r} (3D and character sheets have their own path)")
    rec["outputs"] = outputs
    add_provenance(rec, "cleanup", "cleanup2d", session, source=rec["selected"], params=params)
    set_status(rec, "draft")
    save_record(paths, rec)
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cleanup2d", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_args(ap)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--id")
    g.add_argument("--batch")
    ap.add_argument("--gap")
    ap.add_argument("--palette", type=Path)
    ap.add_argument("--palette-from", type=Path)
    ap.add_argument("--colors", type=int, default=32)
    ap.add_argument("--no-quantize", action="store_true")
    ap.add_argument("--tolerance", type=float, default=32.0)
    ap.add_argument("--no-seamless", action="store_true")
    a = ap.parse_args(argv)
    paths = Paths(a.myassets)
    if a.id:
        ids = [a.id]
    else:
        ids = []
        for it in asset_queue.open_items(asset_queue.load_queue(paths), a.batch, a.gap):
            try:
                rec = get_record(paths, it["id"])
            except PipelineError:
                continue
            if rec.get("selected") and rec["status"] in ("reference", "draft"):
                ids.append(it["id"])
    failed = 0
    for asset_id in ids:
        try:
            rec = process(paths, asset_id, palette=a.palette, palette_from=a.palette_from, colors=a.colors,
                          no_quantize=a.no_quantize, tolerance=a.tolerance, seamless=False if a.no_seamless else None,
                          session=a.session)
            print(f"{asset_id}: {', '.join(o['path'] for o in rec['outputs'])}")
        except (PipelineError, ValueError) as e:
            failed += 1
            print(f"{asset_id}: FAILED {e}")
    print(f"{len(ids) - failed} cleaned, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
