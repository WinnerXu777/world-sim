# 1201 art assets design: how every asset session works

Status: **plan (governing for asset sessions once the owner approves it)**. Written 2026-12-02.
Audience: any agent session that makes art for Eden (Codex, Antigravity, ChatGPT image sessions, local pipelines) and the owner who reviews it.
Parent design: `designs/1201_open_world_design.md` (sections 8.4 to 8.7, proposals OW-P13 to OW-P16, OW-P20). Read that document's sections 1 and 8 once; this document is the working manual.

---

## 0. Read this first (for a session that has just been handed this file)

1. **Do not make one-off assets.** Every asset goes through the pipeline in section 5, from a batch in the queue (section 11), with a prompt template (section 6) and the style references (section 3). If something you need is missing (a template, a script, a reference), make that first and record it, so the next session reuses it.
2. **Never commit art.** `myassets/`, images, video, meshes and archives are never committed to git (`.gitignore`, `rule.md`). Scripts, prompt templates, schemas and this document may be committed, on the session's own branch only.
3. **Every file gets a record.** No asset exists without its `asset.json` (section 4): provenance, license, status. An asset with no record is treated as unlicensed and deleted.
4. **Stay inside the vocabulary.** Make only what the queue asks for. The queue comes from the game's vocabulary and gap lists; art nobody uses is waste.
5. **Report in the format of section 12** at the end of the session, including what failed.
6. **Never imitate a specific existing game, franchise, studio or named living artist.** Describe the look in plain terms (section 3). Never put trademarks, logos or real brand names on assets.

## 1. What we are making and why the numbers stay finite

Eden is an open-world simulation with no authored plot. History is generated as the game runs and can move through eras: **medieval → early modern / industrial → modern cities → futuristic, cyberpunk.** The game is 2D now (Godot, 48 px tiles) and will eventually have a realistic 3D client (Unreal 5).

The models that write the story may only use declared building blocks, so **asset count grows with the vocabulary, not with the story.** We make a finite set of base assets per vocabulary entry and multiply them with parameters: material and palette swaps, tint, scale, decals, and composition (blade + guard + hilt; modular walls, roofs, doors). Every descriptor also has a fallback (exact asset → same family with a palette swap → generic icon), so nothing is ever undrawable.

The vocabulary is **function-first**: the game names functions, and each era supplies its own versions.

| Function | Medieval | Industrial / modern | Cyberpunk |
| --- | --- | --- | --- |
| `transport` | walking, horse, cart | train, car | maglev, drone |
| `light_source` | torch, candle | gas lamp, electric light | neon, holograms |
| `message` | spoken gossip, letters | newspaper, telephone | network, implants |
| `weapon_ranged` | bow | rifle | smart gun |
| `dwelling` | cottage | apartment block | arcology stack |
| `work_site` | forge | factory | automated fab |

Every asset therefore carries `function`, `family`, `era` and, where it matters, `region` (section 4).

**Two tracks, one catalog:**
- **2D track (now):** tiles and sprites the Godot client uses today.
- **3D track (later):** realistic, physically based assets for the Unreal client. For now this track produces **reference material only** (turnarounds, textures, style bibles) and a small pipeline experiment (batch B6). Do not mass-produce 3D models yet: the tools improve every few months.

## 2. Tools and what each is for

| Tool | Who has it | Use it for | Do not use it for |
| --- | --- | --- | --- |
| **ChatGPT image generation** | owner, subscription ending soon | **first priority: the reference library (batch A0)**; concepts, turnaround sheets, tileable textures, sprite drafts | anything after the subscription ends; plan its batches first |
| **Antigravity with Nano Banana Pro** (Google AI Pro) | owner | **consistency work**: it accepts up to 14 reference images per request (reported), so attach the approved style set every time; grid prompts for tile sets; variants of an approved asset; orthographic "blueprint" views for 3D | relying on plan quotas without checking them |
| **Codex sessions** | owner | writing and running the pipeline code (section 5): cleanup scripts, Blender `bpy` batch jobs, manifest validation, catalog reports; image generation where the session offers it | committing art; skipping the records |
| **ComfyUI, headless** (local GPU) | to set up | mass generation once a style LoRA exists; workflows saved as JSON and submitted through its API, so a batch is a script, not clicking | before at least 30–50 approved images exist to train the LoRA on |
| **TRELLIS.2** (MIT; NVIDIA dependency licenses to check) / **TripoSR** (MIT) / Hunyuan3D 2.1 (regional license limits) | local GPU, about 16 GB / 6–8 GB | image → 3D for props and buildings (B6) | characters; anything shipped without retopology review |
| **Blender, headless** (`blender -b --python ...`) | local | cleanup, decimate / remesh, UVs, baking, LODs, export; rendering 3D masters into 2D sprite sheets | hand work that a script could repeat |
| **Blender MCP** | local | letting an agent drive Blender interactively | running on any machine but the owner's (it executes arbitrary Python) |
| **UniRig** / Mixamo / MetaHuman | local / web | rigging; MetaHuman for realistic people later | — |
| **Poly Haven, ambientCG** | web | CC0 PBR materials and HDRIs | — |
| **Google Genie 3 / Project Genie** | owner (access varies by plan and country) | **optional**: exploring the mood of a place, pitch videos | **production**: worlds cannot be exported, only recorded as video; text and signs come out mangled; it is an experimental prototype |
| World Labs Marble | — | if a world model is ever needed for assets: it exports Gaussian splats and meshes | — (not planned) |

**Verdict on Genie:** not useful for producing assets. It generates explorable video worlds, not meshes, textures or sprites, and it cannot export to an engine or to Blender. At most, use it to explore what a region or era should feel like before writing the style bible, the same role as concept art.

## 3. The style bible (locked before mass production)

Nothing is mass-produced until batch **S0** has locked the style and the owner has approved it. S0 produces `style/2d_style_v1.md` and an approved reference set of 6–14 images per era (stored under `myassets/catalog/_style/`), which every later request attaches.

### 3.1 2D track rules (from the existing game; do not change without the owner)

| Rule | Value | Source |
| --- | --- | --- |
| Tile size | **48 × 48 px**, periodic (seamless) for ground tiles | `myassets/manifest.json`, `designs/worldgen.md` |
| World scale | 8 units per tile; actor radius 2.4 | `systems/worldgen/spec.py` |
| Freestanding sprites | 64–240 px, **pivot at the foot** (bottom centre, a few pixels above the bottom edge), recorded as `[x, y]` | `systems/worldgen/assets.py` |
| Reference sizes | oak 224×208 pivot [112,193]; pine 176×240 [88,227]; boulders 128×96 [64,86]; berry bush 80×96 [40,87]; ore node 96×96 [48,86]; animal 128×128 [64,112], small animal 64×64 [32,56] | `systems/worldgen/assets.py` |
| Characters | 4-direction walk strips like `myassets/characters/` | worldgen gap `G-ANIMALS` |
| Background | transparent PNG, no drop shadow baked in unless the style sheet says so | — |
| View, light direction, outline, palette | **locked in S0** by matching the existing approved art (`myassets/terrain/`, `a1/`, `a4/static/`) | S0 |

### 3.2 3D track rules (reference now, production later)

| Rule | Value |
| --- | --- |
| Shading | physically based, metal/roughness |
| Scale | real-world metres; one unit = one metre |
| Budgets (triangles, LOD0) | small prop 1–5k; large prop 5–20k; building module 5–30k; hero or close-to-camera asset up to about 50k (PC); LOD1 about 50%, LOD2 about 25% |
| Texel density | one value per class, fixed in S0 |
| Environment filler | trim sheets and texture atlases (512–2048) instead of unique textures |
| Modular kits | one snap grid per era (for example 0.5 m), checked in the engine |
| Export | glTF 2.0 (`.glb`) master, plus whatever the engine needs later |

### 3.3 How to describe the look

Describe it in plain terms: era, region, materials, wear, lighting, palette, camera. Example: "late-medieval northern European village, timber framing over stone footings, weathered oak, lime plaster, moss on north faces, soft overcast daylight, muted earth palette". Never "in the style of <game or artist>".

## 4. Names, folders and the asset record

### 4.1 Asset ids

`<era>/<function>/<family>/<variant>`, lowercase, hyphens inside parts. Examples:
- `medieval/dwelling/cottage-timber/a`
- `medieval/work_site/forge/a`
- `medieval/terrain/grass-sand-transition/blob47`
- `any/nature/tree-birch/young` (era `any` for things that do not change with era)
- `modern/transport/car-sedan/a`

### 4.2 Folder layout (under `myassets/`, never committed)

```
myassets/catalog/
  _style/                     approved style references per era, style sheets
  _queue/asset_queue.json     the work queue (section 11)
  _prompts/                   prompt templates, one file per asset class (section 6)
  <era>/<function>/<family>/<variant>/
    asset.json                the record (4.3)
    ref/                      generated references and turnarounds (inputs)
    src/                      working files (layered images, .blend, raw meshes)
    out/2d/                   final sprites, tiles, sheets
    checks.json               output of the automatic checks

myassets/3D/                  every 3D file, kept apart from the 2D set (owner's rule, 4.4)
  <era>/<function>/<family>/<variant>/
    src/                      raw image-to-3D meshes, .blend working files
    out/                      final .glb and LODs
```

The record for a 3D asset stays in `myassets/catalog/<id>/asset.json`; its outputs point into `myassets/3D/<id>/` (output `base: "3d"`). So one catalog covers both tracks while the bulky 3D files live in their own folder.

Existing assets (`myassets/terrain/`, `a1/`, `a4/`, `generated/`, `characters/`) stay where they are; batch B0 writes `asset.json` records for them that point at their current paths, so the catalog covers everything without moving files the game already loads.

### 4.3 `asset.json`

```json
{
  "id": "medieval/work_site/forge/a",
  "function": "work_site",
  "family": "forge",
  "era": "medieval",
  "region": "any",
  "tags": ["smithy", "fire", "stone"],
  "kind": "sprite | tile | tileset | character_sheet | texture | prop3d | character3d | reference",
  "status": "requested | reference | draft | review | approved | rejected",
  "style_version": "2d_style_v1",
  "outputs": [{"path": "out/2d/forge-a.png", "size": [96, 96], "pivot": [48, 86]}],
  "provenance": [{
    "step": "reference | generate | cleanup | image_to_3d | blender | rig",
    "tool": "chatgpt-image | antigravity-nano-banana-pro | comfyui | trellis2 | blender | manual",
    "model_or_version": "",
    "prompt_template": "_prompts/sprite_prop.md",
    "prompt": "full prompt as sent",
    "seed": null,
    "references": ["_style/medieval/ref-03.png"],
    "date": "2026-12-02",
    "session": "short session name"
  }],
  "derived_from": [],
  "license": {"source": "generated | kit | cc0 | original", "terms_url": "", "status": "verified | unverified", "notes": ""},
  "checks": "checks.json",
  "review": {"by": "", "date": "", "notes": ""}
}
```

A later tool builds `myassets/catalog/catalog.json` from all records, plus the coverage report and the queue (open design OW-P14). Whether the catalog JSON moves into git is open question 11 of the 1201 design (OW-P20).

### 4.4 Storage on Google Drive (owner's rule)

The assets live in the owner's Google Drive, reached through the Google Drive connector. Git never holds them.

| Local folder | What it holds | Copy on Drive (My Drive root) |
| --- | --- | --- |
| `myassets/` (everything except `myassets/3D/`) | the 2D generated assets and the game's current art, plus `catalog/` (records, references, 2D outputs) | `myassets.zip` |
| `myassets/3D/` | all 3D files: raw meshes, `.blend` files, `.glb` outputs, LODs | **`myassets_3D.zip`**, a separate archive (created by the first session that has 3D files) |

Rules:
- Keep 3D files only under `myassets/3D/`, never mixed into the 2D folders, so the 2D archive stays small and the large 3D archive is uploaded on its own.
- When zipping `myassets.zip`, exclude `myassets/3D/`.
- The end-of-day sync in `rule.md` uploads both archives (the 3D one only on days it changed) and records both Drive file ids in the handover.
- Drive holds two `myassets.zip` copies at the time of writing: `1lpB29bUfn9r6EHJ9j3pruiF8u_mv-Ffv` (2026-11-18, the id named in `rule.md`) and `1w9Cg3M9SQvvGDkRnDaxrjgqrUrgB0Fir` (2026-11-27, newer, about 321 MB). Restore from the newer one unless the owner says otherwise; trash old copies only with the owner's yes.
- A session starting on a machine without `myassets/` downloads and unzips `myassets.zip` (and `myassets_3D.zip` if the batch needs 3D) from Drive first.

## 5. The pipeline: recipes, not one-offs

Every stage is a script with an input folder and an output folder, safe to re-run, and it advances `status` in `asset.json`. A session runs **a batch of one asset class at a time** (all trees, then all ore nodes), so the same template, references and settings are reused across the batch.

```
 queue (asset_queue.json)
    │  batch of one class
    ▼
 S1 brief        fill the prompt template for each item; attach the style references
    ▼
 S2 reference    generate N candidates per item (ChatGPT image / Nano Banana Pro / ComfyUI)  → ref/
    ▼
 S3 select       owner or reviewer picks one per item, or asks for another round              status: reference
    ├──────────────── 2D path ─────────────────┐            ┌──────────── 3D path (B6 only for now) ─────────┐
    ▼                                          │            ▼                                               │
 S4 2D cleanup   background removal, palette   │   S5a image → 3D (TRELLIS.2 / TripoSR) from the turnaround    │
                 reduction to the style        │   S5b Blender headless: clean, remesh/decimate to budget,     │
                 palette, pixel-grid snap,     │       UVs, bake normals from the raw mesh, materials, LODs,   │
                 resize, pivot, tile seams,    │       export .glb                                             │
                 sheet packing      → out/2d/  │   S5c rig (characters only; UniRig / Mixamo) → myassets/3D/  │
    ▼                                          │            ▼                                               │
 S6 checks       automatic checks (section 9)                                        → checks.json   status: review
    ▼
 S7 review       human approval with the rubric (section 9)                                         status: approved / rejected
    ▼
 S8 register     catalog rebuilt; coverage report and queue updated; the game's manifests updated where the game loads it
```

The B0 scripts are built in `tools/assets/` (tests: `tests/test_asset_pipeline.py`). One entry point: `python -m tools.assets <stage> ...`; `--myassets PATH` (or `EDEN_MYASSETS`) points at the assets root, `--session NAME` (or `EDEN_ASSET_SESSION`) names the session in provenance.

| Module | Stage | Does | Status |
| --- | --- | --- | --- |
| `bootstrap.py` | — | `existing`: records for the 21 assets the worldgen palette uses (files stay in place, licenses from `ASSET_LICENSE_AUDIT.md`, the Hypnobius files marked `no_ai_reference`); `unrecorded`: image files no record points to | built |
| `asset_queue.py` | — | `build` / `next` / `claim` / `status`: the queue from the worldgen `GAPS` (each gap expanded into concrete items with size, pivot and template; 63 items) plus `_queue/requests.json` | built |
| `brief.py` | S1 | fills the templates (`tools/assets/prompts/`, copied to `_prompts/` on first use), creates record stubs, writes `ref/request.md`; style references from `_style/<era>/` and `_style/any/`, minus files whose license forbids AI use | built |
| `generate.py` | S2 | `outbox`: paste-ready prompt packs for ChatGPT / Antigravity; `import`: moves `_inbox/<slug>__*.png` into `ref/` with provenance; `comfyui`: batch generation through the ComfyUI HTTP API with a saved workflow (`{{PROMPT}}`, `{{SEED}}`, `{{WIDTH}}`, `{{HEIGHT}}`, `{{NEGATIVE}}`) | built (ComfyUI path tested against a fake server only) |
| `review.py` | S3, S7 | `select` a candidate; `approve` (needs status review and passed checks); `reject` with a reason, which is appended to `_prompts/<template>.notes.md` | built |
| `cleanup2d.py` + `imageops.py` | S4 | sprites: background flood fill from the border, trim, fit, base on the foot pivot, crisp alpha; tiles: centre square, seamless cross-fade, resize; overlays keep transparency; tilesets: grid split and sheet; palette quantisation (`_style/palettes/<style_version>.json`, or `--palette-from IMAGE`) | built |
| `check.py` | S6 | record, location, provenance, license (warn when unverified), size, pivot, transparent border, stray pixels, seamless, opaque tiles, palette; 3D: glTF triangle budget, real-world scale, LODs; OCR and manifold/UV checks are reported as skipped | built |
| `catalog.py` | S8 | `catalog.json`, coverage levels (1 exact, 2 family stand-in, 3 generic icon), `_reports/coverage.md`, the list of unverified licenses | built |
| `blender_batch.py` | S5b | headless Blender recipe per class for raw meshes | **not built**: needs Blender and a GPU machine (batch B6) |

Status flow: `requested` (brief) → `reference` (candidate imported) → `draft` (selected and cleaned) → `review` (checks passed) → `approved` or `rejected`.

Quick start for a session:

```
python -m tools.assets bootstrap existing
python -m tools.assets queue build
python -m tools.assets queue next
python -m tools.assets generate outbox --batch B1 --gap G-TREES      # paste prompts into ChatGPT / Antigravity
python -m tools.assets generate import --tool antigravity-nano-banana-pro
python -m tools.assets review select --id any/nature/tree-birch/a --candidate 2
python -m tools.assets cleanup2d --batch B1 --gap G-TREES
python -m tools.assets check --batch B1 --gap G-TREES
python -m tools.assets review approve --id any/nature/tree-birch/a --by owner
python -m tools.assets catalog build
```

**Rule:** when a stage needs a manual fix more than twice for the same reason, change the script or template, not the asset.

## 6. Prompt templates

Templates live in `myassets/catalog/_prompts/`, one per class. Each has a fixed **style block** (copied from the locked style sheet) and slots in `{braces}`. Start from these.

**Style block (2D, until S0 replaces it):**
> Game art for a top-down 2D world, matching the attached reference images exactly in viewing angle, line weight, shading and palette. Clean edges, no text, no watermark, no signature, transparent or flat single-colour background.

**Freestanding prop or building sprite**
> {style block} One {object}, {era} {region}, made of {materials}, {condition: new / worn / ruined}. Centred, the whole object in frame, its base resting on the bottom quarter of the image, nothing else in the image. Final size {w}×{h} px with the foot at [{px},{py}].

**Ground tile set (grid prompt)**
> {style block} A {cols}×{rows} grid of seamless 48×48 ground tiles of {surface}, each tile tileable on all four edges, slight variation between tiles, no objects, even lighting.

**Transition / autotile set**
> {style block} A 47-tile blob autotile set for the transition from {surface A} to {surface B}, laid out in the standard blob order, 48×48 per tile, edges periodic along shared borders.

**Character turnaround (2D or 3D reference)**
> {style block for the track} Full-body turnaround of one {role}, {era} {region}, {age and build}, wearing {clothing by role}, holding {tool or nothing}. Four views on one sheet: front, left side, back, three-quarter. Neutral A-pose, arms slightly away from the body, plain flat background, even lighting, same scale in every view.

**Object turnaround / orthographic blueprint (input for image → 3D)**
> One {object}, {era}, {materials}. Orthographic views on one sheet: front, side, back, top, plus one three-quarter perspective. Plain neutral grey background, soft even lighting with no cast shadows, nothing else in the frame, real-world proportions ({size in metres}).

**Tileable PBR texture (3D track)**
> Seamless tileable photographic texture of {material}, {era} {region}, {wear}, viewed straight on, flat even lighting with no shadows or highlights, {resolution}.

**Era style bible page (batch A0)**
> Concept painting of a {place type} in the {era} period, {region}, {time of day}, {weather}. Show architecture, street surfaces, clothing of ordinary people by role, tools and vehicles of the period. Realistic lighting and materials.

## 7. Keeping a consistent look across hundreds of assets

- **Attach the approved style references to every request.** With Nano Banana Pro attach up to 14; with ChatGPT attach as many as it accepts. This matters more than the wording.
- **Generate sets in one image** (grids, turnarounds) so the pieces match each other.
- **Make variants from an approved asset**, not from scratch.
- **Lock the palette**: S4 quantises every 2D output to the style palette.
- **Train a style LoRA** once 30–50 approved images exist, then move bulk generation to ComfyUI headless. Character LoRAs for recurring characters. Do not train on, or use as references, any asset whose license forbids it (section 10).
- **Animation frames are the weak point** of AI generation. For characters, prefer the bridge: 3D master + rig + shared animation library, rendered to 4-direction sprite strips by Blender (`supported_character.md` describes the existing rig work in the old 3D client).

## 8. How production studios use these tools (what we copy)

- **AI is in the loop, not autonomous.** Practitioner summaries of GDC 2026 report AI-assisted texture generation, material setup and retopology helpers as production-ready, and AI asset generation as used by a minority of teams. Human selection and review stay in every batch.
- **A generated mesh is a base, not a finished asset.** Background props can ship close to raw; anything near the camera gets a retopology pass, clean UVs, and a normal map baked from the raw AI mesh onto the clean low-poly mesh.
- **Budgets per class and platform**, checked by script.
- **Trim sheets and atlases** for environment filler; instancing over unique meshes.
- **Modular kits with a snap grid**, tested by assembling them in the engine, not just in the generator.
- **Batch pipelines with saved workflows** (ComfyUI JSON over its API) so a batch is reproducible.
- **Google's own Infinite Scaler demo** generated a sprite sheet with Nano Banana and then derived normal, roughness and emission maps from it: generated 2D art can feed lighting in a 2D engine too.

## 9. Checks

**Automatic (S6, `check.py`):**

| Check | 2D | 3D |
| --- | --- | --- |
| record complete (provenance, license, style version) | yes | yes |
| size and pivot match the request | yes | — |
| tile seams continuous on all four edges | ground tiles | tileable textures |
| colours inside the style palette (after S4) | yes | — |
| transparent background, no stray pixels outside the object | yes | — |
| no text or watermark (OCR finds nothing) | yes | yes |
| triangle count within the class budget, LODs present | — | yes |
| real-world scale within ±10% of the stated size | — | yes |
| manifold mesh, no flipped normals, UVs inside 0–1, texel density | — | yes |
| file names and folders follow section 4 | yes | yes |

**Human review rubric (S7):** fits the style references; readable at game zoom; correct era and function; no anatomy or construction errors; no resemblance to a known game, brand or real person; would a player believe it belongs in the same world as the approved set? Reject with a one-line reason; the reason goes into the template notes.

## 10. Licenses and provenance

- **Allowed sources:** our own generated output (record tool and terms), CC0 (Poly Haven, ambientCG, Quaternius kits), packs with a license file in `myassets/licenses/`.
- **Check the terms** of every generator used (OpenAI's and Google's current terms of use; model licenses for local models such as TRELLIS.2 and its NVIDIA dependencies, Hunyuan3D's regional limits, Qwen-Image). Record them in `license.terms_url`.
- **Do not use** the Hypnobius "Medieval Village Exterior" pack as AI references or LoRA training data: its license forbids use in AI training datasets (`ASSET_LICENSE_AUDIT.md`). Same for any pack whose license is unknown.
- **Do not use** the `adventurer_pack_2` character sheets or their recolours as references: their license is unknown (high release risk). Batch B2 replaces them.
- **No trademarks, logos, real brands or real people.** Be careful with objects based on real-world designs (for example firearms in later eras).
- **Steam** requires developers to disclose AI-generated content; provenance makes that disclosure accurate.

## 11. The queue: batches in priority order

| Batch | What | Tool | Done when |
| --- | --- | --- | --- |
| **A0** (urgent, owner) | **Reference library before the ChatGPT subscription ends**: for each era (medieval first, then early modern, modern, cyberpunk) 8–12 style bible pages (template in section 6), 10 turnaround sheets of key objects, 10 tileable textures, portrait and clothing references for 8 roles. Save each with its prompt, date and intended id | ChatGPT image | files plus records under `_style/` and `catalog/` with status `reference` |
| **B0** | Pipeline skeleton: the folder layout, the `asset.json` schema and validator, the scripts of section 5 (at least `queue`, `brief`, `cleanup2d`, `check`, `catalog`), records for all existing assets | Codex | `check.py` passes on every existing asset; `catalog.py` prints a coverage report |
| **S0** | Style lock: `2d_style_v1.md` (view, light, outline, palette, sizes) and 6–14 approved reference images per era | Antigravity or ChatGPT, owner approval | owner approves |
| **B1** | The worldgen gaps already listed in code, in this order: `G-WATER-SAND-48`, `G-GROUND-TYPES`, `G-TERRAIN-TRANSITIONS`, `G-DECOR-TILES`, `G-TREES`, `G-ORE-STONE`, `G-ANIMALS`, `G-RESOURCE-MARKERS`, `G-POI-ART`, `G-CROPS` (exact sizes and pivots in `systems/worldgen/assets.py` `GAPS`) | Nano Banana Pro with style refs; ComfyUI once a LoRA exists | each gap's assets approved and wired into the palette; worldgen tests pass |
| **B2** | Replace the unlicensed character sheets (7 in use, `adventurer_pack_2` and recolours) with original 4-direction sheets for the 8 roster residents | 3D master → Blender render to strips (preferred) or generated sheets | the license audit shows no high-risk character |
| **B3** | Medieval vocabulary coverage: one approved asset per function and family the game uses (dwellings, work sites, tools, items, clothing by role, furniture, containers, light sources, transport) | pipeline | coverage report shows every medieval entry at level 1 (exact) or 2 (palette swap) |
| **B4** | Variants by parameter: material and palette sets, wear states (new, worn, ruined), seasonal states for nature | `cleanup2d.py` recipes | each family has at least 3 variants without new generation |
| **B5** | Era reference packs for early modern, modern and cyberpunk (references only, no game assets) | Antigravity, ChatGPT while it lasts | style bible pages per era approved |
| **B6** | 3D pipeline experiment on the GPU machine: ten medieval props from turnarounds → TRELLIS.2 → Blender headless → checks | local | ten props pass the 3D checks and review; the recipe is written down |

The queue file is regenerated by `queue.py`; owner requests are added to it, not done on the side.

## 12. Session protocol

**Start:** read section 0; read the last session's report; claim one batch (write your session name into the batch entry of `asset_queue.json`).

**During:** run the stages in order; keep every record current; when a template or script is improved, note it.

**End-of-session report** (paste into the handover and the owner's chat):

```
Session: <name>   Date: <yyyy-mm-dd>   Batch: <id>
Done:      <n> approved, <n> in review, <n> rejected (one line per reason)
Assets:    <ids>
Changed:   templates / scripts / style (what and why)
Failed:    <what failed and why; what was skipped>
Licenses:  <any unverified terms>
Next:      <the next batch or the rest of this one>
Drive:     <myassets.zip / myassets_3D.zip uploaded? new file ids> (rule.md, section 4.4)
```

**End of day:** the closing session does the Drive sync in `rule.md` and records the new file id.

## 13. Sources

Tools:
- [Agent Factory recap: Gemini 3, AI Studio, Antigravity and Nano Banana (Google Cloud)](https://cloud.google.com/blog/topics/developers-practitioners/agent-factory-recap-building-with-gemini-3-ai-studio-antigravity-and-nano-banana)
- [Nano Banana Pro in Google Antigravity](https://vertu.com/lifestyle/nano-banana-pro-in-google-antigravity-ai-image-generation-for-developers)
- [Nano Banana Pro: tips for asset production](https://antigravityide.org/blog/the-complete-guide-to-nano-banana-pro-10-tips-for-professional-asset-production/)
- [Google: Infinite Scaler, built with Nano Banana and Antigravity](https://x.com/Google/status/2067255276307132905)
- [ComfyUI game asset pipeline for indies (2026)](https://www.strayspark.studio/blog/comfyui-game-asset-pipeline-indie-2026)
- [Comfy.org sprite sheet generator template](https://comfy.org/workflows/use-cases/sprite-sheet-generator/)
- [Series Entertainment case study (ComfyUI)](https://blog.comfy.org/p/case-study-how-series-entertainment)
- [Generating sprites workflow](https://aigaming.nuilab.org/workflows/sprites/)

Genie and world models:
- [Genie 3 isn't a game engine (Strayspark)](https://www.strayspark.studio/blog/genie-3-world-model-vs-game-engines-2026)
- [Genie 3 vs Marble for game development](https://www.elseland.ai/blog/genie-3-vs-marble-game-development)
- [World models and the future of game development](https://creategame.ai/blog/world-models-future-of-game-development/)
- [Genie 3 review and alternatives](https://sculpty.ai/ai-tools/genie-3)

Production practice:
- [GDC 2026 AI takeaways for indie developers](https://www.strayspark.studio/blog/gdc-2026-ai-takeaways-indie-developers)
- [Building an AI 3D asset pipeline for indie studios](https://higen3d.com/blog/ai-3d-asset-pipeline-for-indie-devs)
- [AI 3D model tools: import-ready checklist 2026](https://gamineai.com/blog/ai-3d-model-generator-tools-indie-games-import-ready-checklist-2026)
- [Atlas: generate 3D game assets](https://atlas.design/workflows/generate-3d-game-assets)
- [AI tools for indie game developers (2026 stack)](https://www.summerengine.com/blog/ai-tools-for-indie-game-developers)

Image-to-3D, rigging, Blender and licenses: see section 13 of `designs/1201_open_world_design.md`.
