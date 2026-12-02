"""Asset pipeline (tools/assets, batch B0 of design_docs/designs/1201_art_assets_design.md): ids, records, queue, stages, checks."""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "at_the_beginning"))

import numpy as np
from PIL import Image, ImageDraw

from tools.assets import asset_queue, bootstrap, brief, catalog, check, cleanup2d, generate, imageops, review
from tools.assets.common import (Paths, PipelineError, new_record, parse_id, save_record, set_status, slug, unslug,
                                 validate_record, get_record)


def _tree_image(path: Path, bg=(200, 200, 200)):
    im = Image.new("RGB", (600, 600), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([280, 300, 320, 560], fill=(120, 80, 40))
    d.ellipse([150, 60, 450, 360], fill=(40, 140, 60))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.paths = Paths(Path(self._tmp.name) / "myassets")
        asset_queue.build(self.paths)

    def tearDown(self):
        self._tmp.cleanup()

    def drop(self, asset_id, maker=_tree_image, n=1):
        maker(self.paths.sub("_inbox") / f"{slug(asset_id)}__{n}.png")


class TestIdsAndRecords(unittest.TestCase):
    def test_parse_and_slug(self):
        self.assertEqual(parse_id("medieval/work_site/forge/a")["function"], "work_site")
        self.assertEqual(unslug(slug("any/terrain/grass-sand-transition/blob47")), "any/terrain/grass-sand-transition/blob47")
        for bad in ("Medieval/x/y/z", "medieval/x/y", "future/x/y/z", "medieval/x/y/z/w", "medieval/x//z"):
            with self.assertRaises(PipelineError):
                parse_id(bad)

    def test_validate_record(self):
        rec = new_record("medieval/work_site/forge/a", "sprite")
        self.assertEqual(validate_record(rec), [])
        rec["era"] = "modern"
        rec["kind"] = "statue"
        rec["license"]["status"] = "maybe"
        errs = " ".join(validate_record(rec))
        for word in ("era", "kind", "license.status"):
            self.assertIn(word, errs)

    def test_status_transitions(self):
        rec = new_record("any/nature/tree-birch/a", "sprite")
        with self.assertRaises(PipelineError):
            set_status(rec, "approved")
        for s in ("reference", "draft", "review", "approved"):
            set_status(rec, s)
        self.assertEqual(rec["status"], "approved")


class TestQueueAndBootstrap(unittest.TestCase):
    def test_every_worldgen_gap_is_expanded_or_skipped(self):
        from systems.worldgen.assets import GAPS
        gap_ids = {g["id"] for g in GAPS}
        self.assertEqual(gap_ids, set(asset_queue.GAP_ITEMS) | set(asset_queue.SKIPPED_GAPS))
        self.assertEqual(set(asset_queue.GAP_ORDER), set(asset_queue.GAP_ITEMS))

    def test_queue_items_are_valid(self):
        items = asset_queue.gap_items()
        ids = [it["id"] for it in items]
        self.assertEqual(len(ids), len(set(ids)))
        templates = {p.stem for p in (ROOT / "tools" / "assets" / "prompts").glob("*.md")}
        for it in items:
            parse_id(it["id"])
            self.assertIn(it["template"], templates, it["id"])
            if it["kind"] == "sprite":
                (w, h), (px, py) = it["size"], it["pivot"]
                self.assertTrue(0 < px < w and 0 < py <= h, it["id"])

    def test_bootstrap_table_matches_worldgen_palette(self):
        from systems.worldgen.assets import all_palette_paths
        self.assertEqual(set(bootstrap.EXISTING), set(all_palette_paths()))

    def test_bootstrap_writes_valid_records_and_restrictions(self):
        with tempfile.TemporaryDirectory() as d:
            paths = Paths(Path(d) / "myassets")
            r = bootstrap.existing(paths)
            self.assertEqual(len(r["written"]), len(bootstrap.EXISTING))
            rec = get_record(paths, "any/terrain/grass/a")
            self.assertEqual(rec["status"], "approved")
            self.assertIn("no_ai_reference", rec["restrictions"])
            self.assertEqual(bootstrap.existing(paths)["kept"], r["written"])


class TestSpritePipeline(Base):
    ID = "any/nature/tree-birch/a"

    def test_end_to_end(self):
        pack = generate.outbox(self.paths, "B1", "G-TREES")
        prompt = (pack / f"01_{slug(self.ID)}.txt").read_text()
        self.assertIn("birch tree", prompt)
        self.assertNotIn(",,", prompt)
        self.assertNotIn("{", prompt)
        self.drop(self.ID)
        (self.paths.sub("_inbox") / "unrelated.png").write_bytes(b"x")
        res = generate.import_inbox(self.paths, "chatgpt-image", "gpt-image")
        self.assertEqual(res["imported"], [(self.ID, "cand-1.png")])
        self.assertEqual(res["unmatched"], ["unrelated.png"])
        rec = get_record(self.paths, self.ID)
        self.assertEqual(rec["status"], "reference")
        self.assertIn("birch", rec["provenance"][-1]["prompt"])
        review.select(self.paths, self.ID, 1)
        src = self.paths.record_dir(self.ID) / "ref" / "cand-1.png"
        cleanup2d.process(self.paths, self.ID, palette_from=src, colors=8)
        out = imageops.load_rgba(self.paths.record_dir(self.ID) / "out" / "2d" / "tree-birch-a.png")
        self.assertEqual(out.shape[:2], (208, 224))
        self.assertEqual(imageops.opaque_bbox(out)[3], 193)          # base on the foot pivot
        self.assertEqual(out[0, 0, 3], 0)                           # background removed
        rep = check.run_checks(self.paths, self.ID)
        self.assertTrue(rep["passed"], rep)
        self.assertEqual(get_record(self.paths, self.ID)["status"], "review")
        review.approve(self.paths, self.ID, "owner")
        cat = catalog.build(self.paths)
        levels = {c["id"]: c["level"] for c in cat["coverage"]}
        self.assertEqual(levels[self.ID], 1)
        self.assertEqual(levels["any/nature/tree-dead/a"], 3)
        self.assertTrue((self.paths.sub("_reports") / "coverage.md").exists())

    def test_family_coverage_from_bootstrap(self):
        bootstrap.existing(self.paths)
        cat = catalog.build(self.paths)
        levels = {c["id"]: c["level"] for c in cat["coverage"]}
        self.assertEqual(levels["any/nature/berry-bush/bare"], 2)

    def test_approve_requires_review_and_reject_records_reason(self):
        brief.run(self.paths, "B1", "G-TREES")
        with self.assertRaises(PipelineError):
            review.approve(self.paths, self.ID, "owner")
        review.reject(self.paths, self.ID, "owner", "leaves too saturated")
        self.assertEqual(get_record(self.paths, self.ID)["status"], "rejected")
        notes = (self.paths.sub("_prompts") / "sprite_prop.notes.md").read_text()
        self.assertIn("leaves too saturated", notes)

    def test_failed_check_blocks_review(self):
        brief.run(self.paths, "B1", "G-TREES")
        self.drop(self.ID)
        generate.import_inbox(self.paths, "manual")
        review.select(self.paths, self.ID, 1)
        cleanup2d.process(self.paths, self.ID, no_quantize=True)
        rec = get_record(self.paths, self.ID)
        rec["outputs"][0]["size"] = [10, 10]
        save_record(self.paths, rec)
        self.assertFalse(check.run_checks(self.paths, self.ID)["passed"])
        self.assertEqual(get_record(self.paths, self.ID)["status"], "draft")

    def test_restricted_files_are_not_style_references(self):
        bootstrap.existing(self.paths)
        style = self.paths.sub("_style") / "any"
        style.mkdir(parents=True)
        grass = self.paths.myassets / "terrain" / "grass.png"
        grass.parent.mkdir(parents=True)
        Image.new("RGB", (48, 48), (0, 255, 0)).save(grass)
        Image.new("RGB", (48, 48), (0, 0, 255)).save(style / "ok.png")
        os.symlink(grass, style / "grass.png")
        refs, banned = brief.style_references(self.paths, "any")
        self.assertEqual([p.name for p in refs], ["ok.png"])
        self.assertEqual([p.name for p in banned], ["grass.png"])


def _gradient(path: Path):
    x = np.linspace(0, 255, 400)
    arr = np.stack([np.tile(x, (400, 1))] * 3, axis=2).astype(np.uint8)
    rng = np.random.default_rng(0)
    arr = np.clip(arr.astype(int) + rng.integers(-6, 6, arr.shape), 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, "RGB").save(path)


class TestTilesAndSheets(Base):
    def _prepare(self, asset_id, maker, gap):
        brief.run(self.paths, "B1", gap)
        maker(self.paths.sub("_inbox") / f"{slug(asset_id)}__1.png")
        generate.import_inbox(self.paths, "manual")
        review.select(self.paths, asset_id, 1)

    def test_ground_tile_is_made_seamless(self):
        asset_id = "any/terrain/mud/a"
        self._prepare(asset_id, _gradient, "G-GROUND-TYPES")
        self.assertGreater(imageops.seam_ratio(imageops.resize(imageops.load_rgba(
            self.paths.record_dir(asset_id) / "ref" / "cand-1.png"), (48, 48))), check.SEAM_LIMIT)
        cleanup2d.process(self.paths, asset_id, no_quantize=True)
        rep = check.run_checks(self.paths, asset_id)
        self.assertTrue(rep["passed"], rep)
        seam = next(r for r in rep["results"] if r["check"] == "seamless")
        self.assertEqual(seam["status"], "pass")

    def test_tile_without_seamless_pass_fails_the_seam_check(self):
        asset_id = "any/terrain/mud/a"
        self._prepare(asset_id, _gradient, "G-GROUND-TYPES")
        cleanup2d.process(self.paths, asset_id, no_quantize=True, seamless=False)
        self.assertFalse(check.run_checks(self.paths, asset_id)["passed"])

    def test_overlay_keeps_transparency(self):
        asset_id = "any/decoration/pebbles/a"

        def pebbles(path):
            im = Image.new("RGB", (300, 300), (230, 230, 230))
            ImageDraw.Draw(im).ellipse([110, 110, 190, 190], fill=(90, 90, 90))
            path.parent.mkdir(parents=True, exist_ok=True)
            im.save(path)
        self._prepare(asset_id, pebbles, "G-DECOR-TILES")
        cleanup2d.process(self.paths, asset_id, no_quantize=True)
        out = imageops.load_rgba(self.paths.record_dir(asset_id) / "out" / "2d" / "pebbles-a.png")
        self.assertEqual(out[0, 0, 3], 0)
        self.assertEqual(out[24, 24, 3], 255)
        self.assertTrue(check.run_checks(self.paths, asset_id)["passed"])

    def test_tileset_sheet(self):
        asset_id = "any/terrain/grass-sand-transition/blob47"
        self._prepare(asset_id, _gradient, "G-TERRAIN-TRANSITIONS")
        rec = cleanup2d.process(self.paths, asset_id, no_quantize=True)
        self.assertEqual(rec["outputs"][0]["size"], [384, 288])
        sheet = imageops.load_rgba(self.paths.record_dir(asset_id) / rec["outputs"][0]["path"])
        self.assertEqual(sheet.shape[:2], (288, 384))


def _glb(path: Path, positions, indices):
    pos = np.array(positions, dtype=np.float32)
    idx = np.array(indices, dtype=np.uint16)
    bin_ = idx.tobytes() + b"\0" * (-len(idx.tobytes()) % 4) + pos.tobytes()
    off = len(idx.tobytes()) + (-len(idx.tobytes()) % 4)
    gltf = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(bin_)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(idx.tobytes())},
                            {"buffer": 0, "byteOffset": off, "byteLength": len(pos.tobytes())}],
            "accessors": [{"bufferView": 0, "componentType": 5123, "count": len(idx), "type": "SCALAR"},
                          {"bufferView": 1, "componentType": 5126, "count": len(pos), "type": "VEC3",
                           "min": pos.min(axis=0).tolist(), "max": pos.max(axis=0).tolist()}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 1}, "indices": 0}]}]}
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    data = struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(bin_), b"BIN\0") + bin_
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(data)) + data)


class Test3DChecks(Base):
    def test_glb_stats_and_checks(self):
        asset_id = "medieval/container/barrel/a"
        f = self.paths.three_d_dir(asset_id) / "out" / "barrel.glb"
        _glb(f, [[0, 0, 0], [0.6, 0, 0], [0, 1.0, 0], [0.6, 1.0, 0.5]], [0, 1, 2, 1, 3, 2])
        self.assertEqual(check.glb_stats(f), {"triangles": 2, "size": [0.6000000238418579, 1.0, 0.5]})
        rec = new_record(asset_id, "prop3d", status="draft", size_m=1.0,
                         outputs=[{"path": "out/barrel.glb", "base": "3d"}],
                         provenance=[{"step": "image_to_3d", "tool": "trellis2", "date": "2026-12-02"}])
        save_record(self.paths, rec)
        rep = check.run_checks(self.paths, asset_id)
        self.assertTrue(rep["passed"], rep)
        by = {r["check"]: r["status"] for r in rep["results"]}
        self.assertEqual((by["triangle_budget"], by["real_world_scale"], by["lods"]), ("pass", "pass", "warn"))
        rec = get_record(self.paths, asset_id)
        rec["size_m"] = 3.0
        rec["status"] = "draft"
        save_record(self.paths, rec)
        self.assertFalse(check.run_checks(self.paths, asset_id)["passed"])


class FakeComfy:
    def __init__(self, image_bytes):
        self.image_bytes, self.queued = image_bytes, []

    def queue(self, workflow):
        self.queued.append(workflow)
        return f"p{len(self.queued)}"

    def wait(self, prompt_id):
        return {"9": {"images": [{"filename": f"{prompt_id}.png", "subfolder": "", "type": "output"}]}}

    def image(self, filename, subfolder, kind):
        return self.image_bytes


class TestComfyUI(Base):
    def test_workflow_filled_and_candidates_imported(self):
        tmp = Path(self._tmp.name) / "c.png"
        _tree_image(tmp)
        wf = Path(self._tmp.name) / "wf.json"
        wf.write_text(json.dumps({"3": {"inputs": {"seed": "{{SEED}}", "text": "{{PROMPT}}", "width": "{{WIDTH}}"}}}))
        fake = FakeComfy(tmp.read_bytes())
        made = generate.comfyui(self.paths, "B1", wf, fake, count=2, gap="G-ORE-STONE", seed=1)
        self.assertEqual(len(made), 20)                      # 10 ore items x 2 candidates
        first = fake.queued[0]["3"]["inputs"]
        self.assertIsInstance(first["seed"], int)
        self.assertEqual(first["width"], 960)                # 96 px scaled up to about 1024
        self.assertIn("stone node", first["text"])
        rec = get_record(self.paths, "any/resource/ore-iron/a")
        self.assertEqual(len(rec["candidates"]), 2)
        self.assertEqual(rec["provenance"][-1]["tool"], "comfyui")


if __name__ == "__main__":
    unittest.main()
