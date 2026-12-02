# 1201 design: an open, never-ending world with no authored plot

Status: **plan (draft)**. Nothing in this document is built yet. It records the user's direction from the 1201 design discussion, what the repository already provides, the research on small decision and writing models, and a proposed plan. Rows marked *proposed* need the user's yes before work starts.

Written: 2026-12-02, on top of `b40e281`. Updated the same day with eras and technology (8.4), backend reuse (8.5), rendering strategy (8.6) and the asset pipeline (8.7).
Extends: `designs/implementation.md` (Stage 2 plan), `designs/newdesign.md` (Tier 1), `designs/tier3.md` (Tier 3 and the `director` mode), `contracts/model_api.md` (wire contract), `designs/worldgen.md` (chunks).
Ledger: decisions here get rows in `../DECISIONS.md` once the user confirms them (ids `OW-*`).

---

## 1. The goal in one paragraph

Eden becomes an open-world game with **no plot written in advance and no fixed endings**. We do not author 100 endings. Every interaction the player has changes the world's history, and that history keeps going: the player lives through it as it happens. To keep it going, small models write the next part of the story **while the game runs**: decision models choose, small writing models propose, larger models summarise eras. The world LLM, the resident (NPC) LLMs and the dialogue LLM stay in place. Because each player's history can branch away from every other player's, **every part of the game must be modular**: NPC control, map generation, content, rendering. Then any branch, however far it diverges, can still be simulated and drawn. History is not fixed to one period either: it can move from medieval villages to modern cities and on to a futuristic, cyberpunk world, on the same backend. The game is 2D first and eventually realistic 3D.

## 2. Decisions

### 2.1 Decided by the user

| Id | Decision | Source |
| --- | --- | --- |
| OW-U1 | The end goal is an open world with no authored plot and no fixed or enumerated endings. Every player interaction affects the outcome. The game never ends; the player experiences history being made. | 1201 discussion |
| OW-U2 | Every component of the game is fully modular (NPC control, map generation, and so on), so that any plot or world branch, however different, can be simulated and rendered. | 1201 discussion |
| OW-U3 | Use small decision models (first candidate: Convai's **Laya**) and other models to write the world's master plot, alongside the world LLM and NPC LLMs, which stay. | 1201 discussion |
| D-008-USER (existing) | Tiered intelligence: Tier 0 instincts → Tier 1 matrix (default) → Tier 2 typed-choice model ("Clef") → Tier 3 LLM on escalation. No Tier 4. The rules/roster driver is the baseline and the fallback. | `DECISIONS.md` |
| D-002 (existing) | Every model tier defaults to `off`; the switch is `off | shadow | on`. Flag off stays bit-identical to the baseline. | `DECISIONS.md` |
| (existing) | Code and API first; the user supplies models later; Clef request mapping held until a real API exists. | `DECISIONS.md` line 66 |
| OW-U4 | 2D first; **eventually 3D at a close-to-real-world, realistic level** (not stylized 3D). | 1201 discussion |
| OW-U5 | The setting is not fixed to the medieval period: history can move on through the eras (medieval → modern cities → futuristic, cyberpunk). The game must accommodate this. | 1201 discussion |
| OW-U6 | The backend logic built so far must be reused across eras; each era adds content, not a new backend. | 1201 discussion |

### 2.2 Proposed (need the user's yes)

| Id | Proposal | Why | Section |
| --- | --- | --- | --- |
| OW-P1 | **Finite vocabulary, unbounded combinations.** Models never invent code or art at runtime. They compose from declared primitives (things, components, verbs, powers, places, roles, factions). Divergence comes from combinations and state. | The only way "any branch can be rendered" stays true and testable. | 3.1 |
| OW-P2 | **The simulation is the only writer.** Every model output is a proposal checked against the capability manifest and executed by deterministic code, or dropped. | Already the house rule (Tier 3 gate); extend it to the Director. | 3.2 |
| OW-P3 | **Laya fills the Tier 2 slot** (the Clef backend), shadow first. Add a `score` question kind to contract v1. | Laya's input/output shape matches `DecidePayload` almost exactly. | 5.2 |
| OW-P4 | **The Director works as generate → select → validate.** A small writing LLM proposes N seeds; Laya ranks them and checks storylet triggers; the game validates and applies. | Small models are reliable on narrow tasks, not open-ended writing (Munk et al. 2026). | 6 |
| OW-P5 | **Plot = seeds and storylets, never cutscenes.** A seed is a pressure, goal, arrival or world event; residents and the player play it out. | Keeps player agency; endings are just world states. | 6.2 |
| OW-P6 | **A history layer:** event ledger → resident memories → chronicle → canonical facts. The Chronicler maintains it per era. | Long-run coherence is the biggest risk with small models. | 7 |
| OW-P7 | **Content as data:** items, species, structures, biomes, roles and factions are schema-checked definitions in content packs, not Python constants. | Lets the Director introduce a new *kind* of thing without a code change. | 8.1 |
| OW-P8 | **The renderer resolves semantic descriptors with fallbacks** (exact sprite → same family with a palette swap → generic icon; later, sprites generated and cached per world). | Whatever the Director can create must have a visual. This is the binding constraint, so it goes early. | 8.2 |
| OW-P9 | **Modules are packages, not just flags.** A module has a manifest (systems, actions, powers, content, required assets, version). A save records its module set and versions, as it already records map SHA-256s. | Turns about 35 `EDEN_*` flags into composable units. | 8.3 |
| OW-P10 | **Every model output that changes the world is recorded in the save** (`recorded` backend), so each player's history replays exactly. | Debugging, and testing divergent branches. | 9 |
| OW-P11 | **Testing moves to invariants and soaks.** Branches can't be golden-tested one by one; test properties (no coin duplication, no actors in walls, resident deaths must not rise) and long soaks with mock and recorded directors. | Golden tests still guard flag-off identity. | 10 |
| OW-P12 | **The realistic 3D client is built last, in Unreal Engine 5,** as a second renderer over the same wire contract. Godot stays for the 2D client. The wire contract stays free of 2D assumptions (world units with height, entities as descriptors, no tile or sprite ids in game logic). | Godot has no equivalent of Nanite or Lumen; Unreal adds MetaHuman, PCG and World Partition. The Python simulation is unchanged. | 8.6 |
| OW-P13 | **One asset pipeline:** ChatGPT image (reference) → open-source image-to-3D → Blender, headless and scripted → rigging → automatic checks → human approval → catalog. Characters use MetaHuman plus a shared animation library, not image-to-3D. | Open tools exist for every stage; generators are good at props and buildings, weak at characters. | 8.7 |
| OW-P14 | **The asset catalog is demand-driven.** Every asset carries descriptor tags (including `era`), license, provenance and style version; a tool compares content packs with the catalog and outputs a coverage report and an "assets needed" queue ranked by use. | Asset count grows with the vocabulary, not the story; make only what the game uses, in order of impact. | 8.7 |
| OW-P15 | **Build a reference library now** with ChatGPT image generation, before the subscription ends: turnaround sheets, tileable textures, a style bible per era, portrait and clothing references per role. Saved with prompt, date and vocabulary tag. | These are the inputs the pipeline needs; 3D assets themselves should not be produced yet (the tools improve every few months). | 8.7 |
| OW-P16 | **Function-first vocabulary with era implementations.** Code names functions (`transport`, `light_source`, `message`, `weapon_ranged`, `dwelling`, `work_site`); eras supply implementations. Definitions and assets carry `era` and `requires_tech` tags. Eras ship as **era packs** (content packs plus module packs). | Verbs and systems stay the same code across eras (OW-U6). | 8.4 |
| OW-P17 | **Progress comes out of the simulation:** a technology system (discoveries from population, trade, need and chance; spread along trade routes and migration). Regions can be in different eras at the same time. The Director may only use technology unlocked in that place. | No calendar switch; emergent, historically plausible change. | 8.4 |
| OW-P18 | **Hierarchical simulation before cities:** full detail near the player, simplified in the surrounding city, statistical for distant regions, growing out of the offscreen and dormancy system. | Tick cost is about 38 ms for 30 residents and about 131 ms for 100; a city has thousands. | 8.4 |
| OW-P19 | **Make the backend era-agnostic by extracting medieval content into the first content pack.** Acceptance test: a small "early-modern" test pack (gunsmith instead of blacksmith, pistol instead of sword) runs the full commission loop with zero code changes. | 95 files in `at_the_beginning/` mention `iron`, `sword` or `forge`; the engine is reusable only once the content is data. | 8.5 |
| OW-P20 | **Proper asset storage:** catalog JSON in git; binary assets in object storage or Git LFS. The `rule.md` Drive sync stays until the owner decides otherwise. | Thousands of catalog entries won't fit a zip-to-Drive workflow. | 8.7 |

## 3. Principles

### 3.1 A finite vocabulary with unbounded combinations (OW-P1)

Divergent histories come from *which* primitives combine and *what state they leave*, the way a small grammar produces endless sentences. Each primitive is a self-contained module that declares:

- the data it adds (components, fields);
- what it reads and writes per tick (already enforced by `@system(reads, writes)` in `harness/registry.py`);
- what can be done with it (`@action`, `@power`, with JSON Schema);
- how it looks (an asset descriptor, section 8.2).

Models write *against* this vocabulary. The validation gate type-checks them. Growing the vocabulary (content packs) is ongoing work; it is what makes worlds feel different.

### 3.2 The simulation is the only writer (OW-P2)

```
 ┌────────────────────────────────────────────────────────┐
 │ 5. Chronicler / Director (slow, async)                 │  reads history, writes seeds and storylets
 ├────────────────────────────────────────────────────────┤
 │ 4. Residents' minds (Tier 1 matrix / Tier 2 / Tier 3)  │  goals, plans, dialogue
 ├────────────────────────────────────────────────────────┤
 │ 3. Validation gate + capability manifest               │  every proposal checked against the schema
 ├────────────────────────────────────────────────────────┤
 │ 2. Deterministic simulation (systems, verbs, powers)   │  the ONLY layer that changes state
 ├────────────────────────────────────────────────────────┤
 │ 1. Content as data (definitions + asset descriptors)   │  item, species, structure, biome, faction, role
 ├────────────────────────────────────────────────────────┤
 │ 0. Renderer: draws semantic descriptors, falls back    │  never needs to know the plot
 └────────────────────────────────────────────────────────┘
 History: event ledger → memories → chronicle → canonical facts (read by layers 4 and 5)
```

## 4. What the repository already provides

| Need | Already there | Where |
| --- | --- | --- |
| A declared, checkable list of capabilities | `@system / @action / @power` with phases, reads/writes, risk, a JSON Schema per callable, a deterministic manifest with `retrieval_text` for ToolRAG | `at_the_beginning/harness/registry.py` |
| A model-agnostic boundary | Contract v1: roles `decide / resident / dialogue / world`, deadlines, `world_epoch` and `state_revision` for stale replies, cancellation, JSON Schema and OpenAPI generated from dataclasses | `model_server/contract.py`, `model_server/schema.py` |
| Swappable backends | `mock`, `rules`, `recorded`, `openai_compat`, and a `clef` stub with only `to_native` / `from_native` left to write | `model_server/backends/` |
| A typed-choice decision slot | `DecidePayload`: legal options in, one probability per option out; `question_kind` `choice / yes_no`; up to 64 options | `model_server/contract.py:121` |
| The game-side model plane | queue, budgets, breaker, dedupe, stale drops, `off / shadow / on` switch, `/model_status` | `at_the_beginning/systems/modelplane/` |
| A Director slot | `world` role, `director` mode: typed context in, at most 6 power intents out, each *planned* by `harness.powers.plan`, destructive powers gated | `systems/modelplane/tier3/`, `designs/tier3.md` |
| Tier 2 request builder | macro-menu `DecisionRequest`, gated on "unsure AND significant", flag `EDEN_AGENT_TIER2` | ledger row `TIER2-BUILDER` |
| Event plumbing | orchestrator packets (`intake / router / phases / runtime`), god event ledger with witnesses, permanent memories and relationships | `at_the_beginning/orchestrator/`, `systems/god/`, `systems/memory/` |
| Procedural space | seeded chunks, regions, biomes, rings; chunk window; offscreen villages that catch up on wake | `systems/worldgen/`, `harness/window*.py`, `harness/offscreen.py` |
| Replayable branches | the `recorded` backend; versioned saves with map revision and SHA-256 | `model_server/backends/recorded.py`, `persistence/` |

## 5. Research: small decision models

**Caveat.** This environment's network blocks huggingface.co and most blogs, so the Laya model card was not read directly. The facts below come from search summaries of third-party write-ups and preprints (sources in section 13). Treat every figure as unverified until step O0 (section 11).

### 5.1 Laya (Convai Innovations)

| Property | Reported value |
| --- | --- |
| Kind | "System 1" decision model; non-autoregressive; does not generate text |
| Base | ModernBERT-large encoder plus a decision head |
| Size and context | 421M parameters, 512 tokens (English); multilingual variant 322M, 1,024 tokens, 100+ languages, about 2.2x faster; a fine-tuned "typed decisions" variant |
| Input | text plus a list of options supplied **per request**, each a name and description; a `[MASK]` marker before each option |
| Output | one forward pass; a softmax over the offered options, giving calibrated probabilities; an "act" head estimates whether to answer at all |
| Question kinds | choice, score, yes/no |
| New option sets | no retraining needed; just pass different options |
| Latency | about 33 ms on a GPU (vendor figure); CPU latency not reported |
| Accuracy | 0.362 zero-shot on its own typed-decision benchmark; 0.766 for the fine-tuned checkpoint. A fast base to fine-tune, not a drop-in engine |
| Known weakness | follows the option *name* over its description when they disagree (preprint); option names must be precise |
| License and hosting | Apache 2.0; self-hosted (pip package, GitHub) or Vercel AI Gateway (`convaiinnovations/laya`, with a free tier) |
| Closed counterpart | **Jev** (TypeSafe AI), the same three question types behind an API |

### 5.2 Where Laya fits (OW-P3)

**Tier 2 (residents).** `DecidePayload` already says "options are already legal; the model returns one probability per option." The `clef` backend is a stub waiting for exactly this. Work needed:
- a `LayaBackend` (or the `clef` mapping): `to_native` turns `state` and `trigger` into a short context of at most 512 tokens and turns each `DecideOption` into a name and description; `from_native` returns `{option_id: probability}`;
- add `score` to `QUESTION_KINDS` (contract v1 stays compatible: a new enum value, schema regenerated);
- reuse the existing confidence gate (`min_top_p`, `min_margin`) and the `off / shadow / on` switch; tune thresholds from shadow logs.

**Director (bigger value).** Laya is a fast judge for the narrative layer:
- **storylet trigger checks**: "does this condition now hold?" as yes/no over a short summary of recent events (section 6.3);
- **seed selection**: rank N candidate seeds on tension, novelty and fit with canon (score/choice);
- **gating**: "should the Director act now?" (yes/no, the act head);
- **consistency**: "does this candidate contradict canon fact X?" (yes/no).

**Fine-tuning data is cheap for us.** The rules provider, Tier 1, the S-1 scenarios and the `recorded` backend already produce labelled decisions. A larger teacher model can label Director candidates offline.

## 6. The Director: writing the plot as the game runs

### 6.1 Generate → select → validate (OW-P4)

1. **Trigger:** once per in-game day, after a major event (a death, a war, a god power, a player milestone), or when tension is low.
2. **Context:** canonical facts (section 7), recent chronicle entries, active storylets, a summary of the player's recent deeds, and the vocabulary (a manifest slice from ToolRAG).
3. **Generate:** a small writing LLM proposes N (for example 4–8) candidate seeds as JSON. Decoding is constrained by a grammar generated from the seed schema (XGrammar or llama.cpp grammars), so output is always valid syntax.
4. **Select:** Laya scores the candidates and picks one (or none).
5. **Validate:** schema check plus every intent *planned* by `harness.powers.plan`, every new definition checked against the content schemas and the asset resolver. Invalid → next candidate → fall back to doing nothing.
6. **Apply:** the deterministic simulation executes it; the result goes into the event ledger and, at era end, the chronicle.

The Director runs off the critical path (async, `background` priority) and never blocks a tick.

### 6.2 Seeds and storylets (OW-P5)

A **seed** is a pressure, never a scripted outcome. Kinds:

| Kind | Example | Becomes |
| --- | --- | --- |
| arrival | a stranger from a new faction arrives wanting iron | a new resident (roster entry), a goal, maybe a new faction definition |
| pressure | a drought in the eastern region | a power intent (`scarcity_area`), weather, resource fields |
| goal | Brann's apprentice wants to leave and found their own forge | a resident goal (Tier 3 plans it) |
| rumour | word of ruins in the highlands | a memory planted in some residents; a place definition |
| storylet | "if the well is claimed by one family, a feud starts" | a condition and outcome watched over time |

Sketch of the seed schema (the final one is generated from the manifest):

```json
{
  "seed_id": "s_000123",
  "kind": "arrival | pressure | goal | rumour | storylet",
  "summary": "one sentence for the chronicle",
  "because": ["event ids or canon fact ids this follows from"],
  "intents": [{"power": "spawn_resident", "args": {}}],
  "new_definitions": [{"type": "faction | item | species | place | role", "def": {}}],
  "goals": [{"resident": "r_brann_apprentice", "goal": {}}],
  "storylets": [{"condition": "natural language, checked by Laya", "outcome": {"intents": []}, "expires_day": 40}]
}
```

`because` is required: every seed must follow from something that happened, which keeps the history causal and lets players see their impact.

### 6.3 Storylet triggers

Drama Llama and Dramamancer write storylet conditions in natural language and have a large LLM check all active conditions after every event. That is too slow and costly across a whole world. Laya answers the same question (yes/no over a short event summary) in about 33 ms, so many storylets can be checked per in-game hour. A positive check is a *proposal*: the outcome still goes through validation.

## 7. History and canon (OW-P6)

| Layer | What it holds | Written by | Exists? |
| --- | --- | --- | --- |
| Event ledger | every applied event with witnesses | the simulation | yes (`systems/god/events.py`, harness events) |
| Resident memories | per-resident memories and relationships | `systems/memory` | yes |
| Chronicle | per-era prose summary ("year 3, spring: the smiths' guild fell") | the Chronicler | **no** |
| Canonical facts | a small structured store: who rules, who is dead, which factions exist, wars, ownership of key places | the Chronicler, checked by the game against the simulation's state | **no** |

The Chronicler runs per era (for example every in-game season) on a larger model (about 9B) asynchronously. Canon facts are checked against simulation state before they are stored; the simulation wins any disagreement. The Director and Tier 3 read canon, never the raw ledger.

## 8. Making every component modular: content, eras, rendering, assets (OW-P7 to OW-P9, OW-P12 to OW-P20)

### 8.1 Content as data (OW-P7)

Today, kinds of things are code: biome ids in `systems/worldgen/spec.py`, species, items and tensor columns in `genesis_config.py`. Proposal:
- a definitions registry with JSON Schemas for item, species, structure, biome, role, faction and place;
- each definition is a combination of existing components (an "iron sword" and a "bronze sword" differ only in material and stats);
- a content pack = a folder of definitions plus asset descriptors plus a manifest;
- the Director may create definitions at runtime only inside these schemas; they are saved with the world.

Fixed tensor columns limit runtime components. Options: keep tensors for the hot per-tick fields and move extensible components into a component store (the `aux_state`, `creature_store` and `structure_store` pattern already exists in `harness/`).

### 8.2 Rendering by descriptor (OW-P8)

The client receives a semantic descriptor, for example `{"kind": "weapon", "family": "sword", "material": "bronze", "tags": ["ornate"]}`, and resolves it through a tagged asset catalog:
1. an exact match;
2. the same family with a material palette swap or overlay;
3. a generic icon for the kind;
4. later (optional): a sprite generated once per world and cached, stored with the save.

The server never sends art. Map tiles already follow this pattern (authored maps with a SHA-256 check, chunk palettes). The resolver goes early because it limits everything the Director may create.

### 8.3 Modules as packages (OW-P9)

| Today | Proposed |
| --- | --- |
| about 35 `EDEN_*` flags, all default off | a module = a package with a manifest: systems, actions, powers, content, required assets, version, dependencies |
| flags read from the environment | a world declares its module set at creation; saves record module ids and versions |
| flag off proven bit-identical by goldens | the same rule per module: a world without the module is bit-identical |

Map generation, NPC control (roster, agent, tiers), creatures, calendar, settlements, market and justice become modules behind the same interfaces they already have.

### 8.4 Eras and technology (OW-U5, OW-P16 to OW-P18)

History can move from the medieval period to modern cities and on to a futuristic, cyberpunk world. That has to be designed in now, before content is built in a way that only fits medieval.

**a) Design by function, fill in by era (OW-P16).** The simulation's vocabulary names functions; each era supplies its own versions.

| Function (stable in code) | Medieval | Industrial / modern | Cyberpunk |
| --- | --- | --- | --- |
| `transport` | walking, horse, cart | train, car | maglev, drone |
| `light_source` | torch, candle | gas lamp, electric light | neon, holograms |
| `message` | spoken gossip, letters | newspaper, telephone | network, implants |
| `weapon_ranged` | bow | rifle | smart gun |
| `dwelling` | cottage | apartment block | arcology stack |
| `work_site` | forge | factory | automated fab |

Verbs (travel, trade, craft, talk, fight) and systems (economy, memory, justice) are the same code in every era. An **era pack** = a content pack (8.1) plus a module pack (8.3) that adds definitions, assets and a few new mechanics. Every definition and catalog asset carries `era` and `requires_tech`; the renderer resolves descriptors by era (8.2 with one more tag).

**b) Progress comes out of the simulation (OW-P17).** A technology system: discoveries arise from population, trade, need and chance, and spread along trade routes and through migration. Regions can be in different eras at the same time (a modern city beside medieval hill villages), as in real history. The Director may only propose things whose `requires_tech` is unlocked where they appear; the validation gate enforces it. Faster communication feeds back into existing systems: gossip at walking speed versus by telephone changes how memories and reputations travel.

**c) Scale is the real cost of modern eras (OW-P18).** A medieval village has 8 residents; a modern city has thousands of buildings and residents.
- *Hierarchical simulation*: full detail near the player, simplified for the surrounding city, statistical for distant regions. The offscreen and dormancy system (`harness/offscreen.py`, `harness/dormancy.py`) is the seed; it has to grow into proper levels of simulation detail.
- *Procedural cities*: street layouts plus buildings generated by rules over modular kits per era (Unreal PCG, Blender Geometry Nodes). Nobody hand-places a city.

**d) Asset coverage differs by era.** Modern is the best covered by free and cheap realistic assets (most scans are of the modern world); medieval is moderate (clothing and armour are the gap); cyberpunk is the weakest and relies most on generation, kitbashing and a strong style bible. Photorealism helps consistency across eras: reality is the shared style, and lighting and material rules carry over.

**e) Scope.** Each era is close to a full game's worth of content. Order: (1) design the abstractions for all eras now (functions, era tags, technology system, hierarchical simulation), which is cheap now and expensive to retrofit; (2) build only medieval, in depth; (3) add eras later as packs, with early modern / industrial second because it reuses most of the medieval vocabulary.

### 8.5 Backend reuse across eras (OW-U6, OW-P19)

Most of the backend built so far is era-agnostic, on one condition: the backend must stop knowing it is medieval. Today it partly does: 95 Python files in `at_the_beginning/` mention `iron`, `sword` or `forge`.

| Part | Reusable across eras? | Examples |
| --- | --- | --- |
| Engine core | **yes, as is** | 20 Hz tick, `@system / @action / @power` registry and scheduler, event ledger, save/continue with map guards, chunk windowing, offscreen catch-up, the wire contract |
| Intelligence stack | **yes, as is** | Tier 0 to 3, model plane, confidence gate, `off / shadow / on`, Director and Chronicler slots, memory and relationships, emotion, personality |
| Social and economic systems | **yes, once content moves to data** | market, credit, justice, labour, occupation, bonds, commissions (a smith's commission and a car-repair order are the same escrow, order and lifecycle logic), crafting (stations, recipes, resolver), construction, settlements |
| Survival and nature | **mostly** | needs, sleep, health, wounds, temperature, calendar, weather, creatures; in a city hunger is met by a shop instead of a campfire: the same need system, different affordances |
| Content hard-coded in Python | **no, must be extracted** | items, recipes, species, the smith's specifics, biome ids, constants in `genesis_config.py`; this is OW-P7, and medieval becomes the first content pack |
| Scale limits | **must grow** | `MAX_ENTITIES_PER_CHUNK = 16` (`systems/worldgen/spec.py`); tick cost about 38 ms for 30 residents, about 131 ms for 100 (`PERF-ENSURE`); fine for villages, cities need OW-P18 |
| New mechanics per era | **new modules on the same interfaces** | vehicles (a new movement mode), power grids and utilities, fast communication, firearms (a new combat profile), institutions (police, corporations); each is a module with `@system / @action` like the existing systems |

The architecture and most systems carry over; content is per era, as it should be. Two pieces of backend work keep this true: extracting medieval content into a data pack (step by step, under the golden tests so behaviour stays identical) and hierarchical simulation before cities.

**Acceptance test for OW-P19:** a small "early-modern" test pack (a gunsmith instead of a blacksmith, a pistol instead of a sword) runs the full commission loop with **zero code changes**.

### 8.6 Rendering strategy: 2D now, realistic 3D later (OW-U4, OW-P12)

Because the Python simulation is authoritative and the client only draws descriptors, 2D versus 3D is a choice of client, not of game. A realistic 3D client later is a new renderer for the same world, not a rewrite, provided the wire contract stays free of 2D assumptions.

- **Engine.** Every comparison found agrees: Godot is strong for 2D and stylized 3D and has no equivalent of Unreal's Nanite or Lumen. Unreal 5 also brings MetaHuman, the PCG framework and World Partition for large streamed worlds. The realistic client is Unreal; Godot stays for 2D.
- **When.** Stay 2D for the simulation, Director and content system; build the 3D client once the world is worth seeing in 3D. The project already moved 3D → 2D once (the 10-06 re-baseline), so the bar for moving back is "gameplay needs it".
- **Character cost runs against intuition.** In 2D every outfit × animation × facing is drawn; in 3D one rig plus modular outfits plus a shared animation library covers every humanoid. A bridge for the 2D phase: build characters as 3D masters and render them automatically into 2D sprite sheets (check that kit licenses allow rendering to sprites).
- **Realism plus combinatorics.** MetaHuman generates parametric faces and bodies, so every NPC the Director introduces can have a unique realistic face with no new art. Scanned materials plus modular kits plus procedural placement is how large realistic worlds are built.
- **Realism exposes fallbacks.** A palette-swapped sword looks fine in pixel art and cheap in photoreal; the 3D phase needs better base assets per category in the fallback system (8.2).
- **GPU conflict.** Unreal with Lumen at high quality and local language models both want the player's GPU memory. With the realistic client, the Director and NPC models probably run hosted, or are small enough for the CPU (open question 1).

Free asset coverage at realistic quality:

| Category | Free or nearly free? | Sources | Gap |
| --- | --- | --- | --- |
| Terrain, rock, ground, bark materials, HDRI skies | yes | Poly Haven (CC0), ambientCG (CC0) | none |
| Nature (trees, plants, rocks) | mostly | Poly Haven models, Fab free assets, Unreal PCG for placement | variety of regional vegetation |
| Megascans library | check current terms (moved to Fab) | Fab | cost |
| Human faces and bodies | yes | MetaHuman: free under $1M revenue; since 2025 reportedly usable in other engines (verify Epic's EULA; one source disagrees) | none |
| Medieval clothing and armour | **no, the weakest** | some Fab packs; MetaHuman outfits are mostly modern | paid packs or artist time |
| Buildings, props, tools | partly | Fab kits, Poly Haven, photogrammetry | a consistent medieval set; check designs based on real objects (Poly Haven removed gun models over design rights) |
| Animation | partly | Mixamo, Unreal's free animation samples, phone-video motion capture | everyday medieval work motions |

### 8.7 Asset pipeline and catalog (OW-P13 to OW-P15, OW-P20)

The working manual for asset sessions (Codex, Antigravity, ChatGPT image, local pipelines) is `1201_art_assets_design.md`: tools, style bible, asset records, pipeline scripts, prompt templates, checks, licenses and the batch queue.

**The rule: asset count grows with the vocabulary, not the story.** OW-P1 limits the Director to declared primitives, so endless stories never need endless art: a finite set of base assets per vocabulary entry, multiplied by parameters (material and palette swaps, tint, scale, decals, composition such as blade + guard + hilt, modular walls, roofs and doors), plus a fallback for every descriptor.

Source order, cheapest and most reliable first:

| Order | Source | Use for | Notes |
| --- | --- | --- | --- |
| 1 | procedural in code | terrain, autotiles, vegetation scatter, buildings from modules, palette swaps | worldgen already does part of this |
| 2 | clearly licensed kits (CC0 or one-time paid) | base characters, animation library, props, tilesets | every asset in `ASSET_LICENSE_AUDIT.md`; care with copyleft packs (CC-BY-SA, GPL) |
| 3 | AI generation offline, in a pipeline | catalog gaps: item and prop variants, portraits, tiles | style LoRA on our curated set; automatic cleanup (palette reduction, pixel-grid snapping); human approval |
| 4 | image-to-3D plus low-poly remeshing | static 3D props; sources for pre-rendered sprites | not reliable for characters or animation yet |
| 5 | generation at runtime, per world | last fallback for things the Director invents | later, optional; cached in the save |

**The pipeline (OW-P13):**

```
 ChatGPT image (concept, turnarounds, textures)
        │
        ├──► use directly: concept art, portraits, item icons, UI, 2D sprites after cleanup
        ▼
 image-to-3D (TRELLIS.2 / TripoSR / Hunyuan3D)  ──►  raw high-poly mesh + texture
        ▼
 Blender, headless and scripted (bpy), or driven by an agent through Blender MCP
   remesh / low-poly + LODs, UV fix, scale and pivot, PBR materials (Poly Haven / ambientCG)
        ▼
 rigging (UniRig, Mixamo; MetaHuman for realistic people) → shared animation library
        ▼
 automatic checks (polygon budget, scale, naming, tags, license, provenance) → human approval
        ▼
 asset catalog (descriptor tags, including era) → used by both the 2D and 3D clients
```

| Stage | Tool | License / caveat |
| --- | --- | --- |
| Concepts, reference sheets | ChatGPT image generation | OpenAI's terms reportedly assign output rights to the user "to the extent permitted by law" and allow commercial use; copyright in AI output is legally unsettled; outputs are not unique. Check the current terms directly |
| Image to 3D, best quality | TRELLIS.2 (Microsoft) | MIT; its pipeline depends on NVIDIA nvdiffrast / nvdiffrec (NVIDIA source code license), check before shipping; GPU about 16 GB |
| Image to 3D, fast | TripoSR | MIT; 6–8 GB GPU; less detail |
| Image to 3D, alternative | Hunyuan3D 2.1 | Tencent community license: does not apply in the EU, UK or South Korea; user or revenue threshold (sources disagree) |
| Cleanup, LODs, export | Blender headless (`blender -b --python ...`) | free; outputs are ours |
| Agent control of Blender | Blender MCP (`ahujasid/blender-mcp`; `djeada/blender-mcp-server` with async batch jobs) | runs arbitrary Python: only on the owner's machine |
| Low-poly from dense meshes | ComfyUI-LATO2, Blender QuadriFlow / Decimate | — |
| Rigging | UniRig (SIGGRAPH '25; 8 GB GPU), Mixamo for humanoids | UniRig license not confirmed |
| Realistic humans | MetaHuman | see 8.6 |
| Materials | Poly Haven, ambientCG | CC0 |

The cloud container has no GPU and no Blender: the 3D stages run on the owner's computer (or a rented GPU). An agent session can write the batch scripts and drive Blender through MCP once that computer is attached.

**Demand-driven catalog (OW-P14).** Each catalog entry carries tags, `era`, license, provenance (tool, prompt, date, author), style version, footprint and anchor points. A tool compares content packs with the catalog and outputs (1) a coverage report: the fallback level at which each vocabulary entry renders today, and (2) an "assets needed" queue ranked by how often the simulation or Director uses each entry. The queue feeds source orders 2 and 3.

**Reference library now (OW-P15).** Before the ChatGPT subscription ends, generate inputs the pipeline can use, not loose pictures:
1. turnaround sheets: one object on a plain neutral background, front, side, back and 3/4 views (what image-to-3D works best from);
2. tileable textures (stone, plaster, timber, thatch; later brick, asphalt, metal panels);
3. a style bible per era: light, palette, architecture, clothing by social role;
4. portrait and clothing references per role and era (to guide MetaHuman and outfits).

Each is saved with its prompt, date and vocabulary tag (for example `structure/dwelling/era:medieval/region:highland`). 3D assets themselves are not produced yet: the tools improve every few months, and assets made now would be obsolete by the time the 3D client exists.

**Practical rules.** Lock a style guide first (48 px tiles, perspective, palette, outlines for 2D; lighting and material rules for 3D). Keep provenance from day one: the legal status of AI output is unsettled, and Steam requires developers to disclose AI-generated content, including content generated live. Store binary assets in object storage or Git LFS with the catalog JSON in git (OW-P20).

## 9. The model stack

| Role | Model (candidates) | How often | Output | Contract |
| --- | --- | --- | --- | --- |
| Tier 0 instincts | rules | every tick | needs, reflexes | in-process |
| Tier 1 | matrix policy | every tick (batched) | macro choice | in-process |
| Tier 2: resident choices | **Laya** | on escalation ("unsure AND significant") | probabilities over legal options | `decide` |
| Tier 3: plans | small LLM | on escalation | at most 8 plan steps | `resident / plan_ops` |
| Tier 3: dialogue | small LLM | on talk | a line, act, tone | `dialogue` |
| World decrees | small LLM | god commands | power intents | `world / decree` |
| **Director: writer** | about 3–4B writing LLM with constrained decoding | per day or event | N candidate seeds | `world / director` (extended) |
| **Director: judge** | **Laya** | per candidate set; per storylet check | scores, yes/no | `decide` (`score`, `yes_no`) |
| **Chronicler** | about 9B long-form model | per era, async | chronicle entry plus canon facts | new mode on `world` (proposed `chronicle`) |

Candidates to benchmark. All figures are vendor or blog reports; licenses must be checked.

| Model | Size | Why | Reported |
| --- | --- | --- | --- |
| Qwen3.5-4B | 4B | seed writer | strongest reported tool-use numbers in its class; under 3 GB at 4-bit |
| Gemma 4 E4B | about 4B effective | seed writer | Apache 2.0; function calling and structured JSON; built for 8 GB machines |
| Phi-4-mini-instruct | 3.8B | seed writer | MIT; dedicated function-calling format |
| Llama 3.2 3B / 1B | 1–3B | dialogue, low-end fallback | built for on-device agents; 128K context |
| SmolLM3-3B | 3B | seed writer, fully open recipe | JSON/XML tool output |
| POLARIS-9B (Qwen3.5-9B base) | 9B | Chronicler | holds quality at 8–12k words where most small models degrade |

Notes from the research:
- 1–3B models handle reliable single-turn tool use; sub-1B models fail on multi-turn and nested calls (secondary summary of the Berkeley leaderboard).
- Constrained decoding guarantees valid syntax but not schema-level content; the game's validation stays essential.
- XGrammar reports under 40 µs per token of mask overhead for JSON Schema (its own benchmark); no measurements exist for sub-3B models at game-tick latency, so we benchmark on our hardware.

## 10. Risks

| Risk | Mitigation |
| --- | --- |
| Coherence drifts over long play (small models forget) | the canon store, the Chronicler, `because` links on every seed, canon checked against simulation state |
| Open-ended narrative is still unsolved for small models (Munk et al. say so) | keep each model's task narrow: propose seeds from a fixed vocabulary, judge with Laya, validate with code |
| Pure emergence settles into a steady state or loses plot (the Dwarf Fortress trade-off) | the Director injects pressure when tension is low; storylets give medium-term structure |
| Too small a vocabulary makes worlds feel the same | content packs as ongoing work; the Director may create definitions inside schemas |
| Rendering can't keep up with what the Director creates | descriptor resolver with fallbacks (8.2); validation refuses definitions with no visual path |
| Latency or cost on players' machines | everything above Tier 1 async and optional; `off` default; Laya is small; the Director runs rarely |
| Branches can't be tested one by one | invariants, soaks with mock and recorded directors, replays from recorded outputs (OW-P10, OW-P11) |
| Third-party facts about Laya are wrong | O0 verifies them before any design depends on them |
| No shipped game proves this works yet | small vertical slices, each in shadow mode first |
| Each era is close to a full game's worth of content | abstractions for all eras now, medieval only in depth, later eras as packs (8.4 e) |
| Medieval content stays baked into code, so eras need backend rewrites | OW-P19 extraction with the zero-code-change gunsmith test |
| Cities overload the tick | hierarchical simulation before any city (OW-P18) |
| Local models and the realistic renderer compete for the GPU | decide hosted versus local when the 3D client is built (open question 1) |
| Generator and kit licenses (NVIDIA dependencies of TRELLIS.2, Hunyuan3D regional limits, copyleft kits, MetaHuman EULA) | license and provenance on every catalog entry; check each license before shipping |
| Copyright in AI-generated assets is unsettled; store disclosure rules | provenance from day one; disclose AI content |
| Cyberpunk has the weakest free asset coverage | strongest style bible, generation and kitbashing; schedule it last |

Metrics to track from O1 on: schema-validity rate, gate acceptance rate, model latency p50/p99, tick p99 unchanged, contradictions with canon per era, seed novelty, share of seeds whose `because` cites a player action, resident-death invariant.

## 11. Plan

Every step: flag or module default off; flag-off goldens unchanged; shadow before on.

| Step | What | Exit condition |
| --- | --- | --- |
| **O0** | Verify Laya: read the model card; run it locally (needs huggingface.co and PyPI reachable); measure accuracy against the rules / Tier 1 baseline on real `DecidePayload`s (`tools/model_conformance.py`, S-1 family farm) and CPU/GPU latency | a short report in `reports/`; facts in section 5 confirmed or corrected |
| **O1** | `LayaBackend` in the Clef slot; `score` question kind; shadow mode | conformance passes; shadow logs collected; tick p99 unchanged |
| **O2** | Content as data v0: item and species definitions in a pack | the existing items and species load from data with goldens unchanged |
| **O3** | Asset descriptor plus fallback resolver in the client | a new data-only item renders through each fallback level |
| **O4** | History layer: chronicle and canon store; a mock Chronicler | a soak produces per-era entries; canon checked against state |
| **O5** | Director loop with mocks: seed schema from the manifest, mock writer, Laya (or a stub) judge, validation | one seed end to end: a stranger from a data-defined faction arrives wanting an item that doesn't exist yet → Brann works out how to make it → chronicle entry |
| **O6** | A real small writing LLM in the Director, shadow then on | validity and acceptance metrics above agreed thresholds over a long soak |
| **O7** | Modules as packages; saves record the module set | two worlds with different module sets save, continue and replay |
| **O8** | Fine-tuning pipeline: labels from rules, recorded runs and a teacher model; fine-tune Laya (and later the writer) | fine-tuned Laya beats zero-shot on our own held-out decisions |
| **A0** (owner, now) | Reference library with ChatGPT image generation before the subscription ends (OW-P15) | turnarounds, textures, era style bibles and role references saved with prompt, date and tag |
| **O9** | Survey of medieval assumptions in the backend: the 95 files that mention `iron`, `sword` or `forge`, classified by how hard each is to extract | a report in `reports/` that feeds O2 |
| **O10** | Era-agnostic acceptance: an "early-modern" test pack (gunsmith, pistol) (OW-P19) | the full commission loop runs with zero code changes |
| **O11** | Function-first vocabulary and era tags on definitions and catalog entries (OW-P16) | every definition has a function, `era` and `requires_tech`; the resolver picks by era |
| **O12** | Asset catalog tooling: coverage report and "assets needed" queue (OW-P14) | report generated from the content packs; queue ranked by use |
| **O13** | Technology system (OW-P17) | discoveries and spread in a soak; Director limited to unlocked technology |
| **O14** | Hierarchical simulation (OW-P18) | a 1,000-resident region within the tick budget, with full detail only near the player |
| **O15** | Asset pipeline on a GPU machine (OW-P13): image-to-3D → Blender headless → checks → catalog | ten props from reference sheets pass the automatic checks and human approval |
| **O16** (deferred) | Realistic 3D client in Unreal 5 over the same wire contract (OW-P12) | the medieval village renders and plays from the same backend |

## 12. Open questions for the user

1. **Target hardware.** Do models run on the player's machine (CPU only? GPU?) or hosted? This decides model sizes.
2. **Is Clef Laya?** Was "Clef" a placeholder for a typed-choice API like Laya or Jev, or a separate product still expected?
3. **Author control.** Should there be a "world bible" (tone, genre limits, banned themes) that every Director prompt carries?
4. **Generated art.** Is per-world sprite generation (8.2 level 4) in scope, or stay with the catalog and fallbacks?
5. **Player visibility.** Should the chronicle be shown in game (a readable history book), or stay internal?
6. **One world or many.** Strictly single-player worlds, or shared or seeded histories between players later?
7. **Network for O0.** Allow huggingface.co (and PyPI) in the cloud environment so Laya can be benchmarked here.
8. **GPU budget for the realistic client.** If players run Unreal at high quality, do models run hosted, or on the CPU only?
9. **Era order and coexistence.** Is early modern / industrial the second era? May regions stay in different eras indefinitely?
10. **Paid assets.** Is there a budget for paid clothing, armour and animation packs, or a contract artist, for the realistic client?
11. **Asset storage.** Object storage or Git LFS for binary assets, and does the `rule.md` Drive sync continue?
12. **GPU machine for the pipeline.** Which computer runs image-to-3D and Blender, and may an agent session attach to it?

## 13. Sources

Laya and Jev (third-party; the model card could not be read here):
- [Laya on Hugging Face](https://huggingface.co/convaiinnovations/laya) (not reachable from this environment)
- [Vercel AI Gateway: Laya](https://vercel.com/ai-gateway/models/laya)
- [ai-tldr: Laya release](https://ai-tldr.dev/releases/convai-laya/)
- [eesel: Laya AI](https://www.eesel.ai/blog/laya-ai)
- [Medium: What is Laya?](https://medium.com/data-science-in-your-pocket/what-is-laya-3d9f3b60f384)
- [DEV: Laya vs Jev](https://dev.to/vishalmysore/what-is-laya-laya-vs-jev-with-live-demo-4j6e)
- [AI Weekly: Laya, a 421M ModernBERT decision model](https://aiweekly.co/node/13777)
- [Recalibrating Laya's confidence scores (arXiv 2611.16499)](https://arxiv.org/pdf/2611.16499)
- [Labels override definitions in Jev-style typed decision models (arXiv 2610.02586)](https://arxiv.org/pdf/2610.02586)
- [JEV and Laya as System One decision layers (arXiv 2609.28940)](https://arxiv.org/pdf/2609.28940)

Narrative generation and drama management:
- [High-quality generation of dynamic game content via small language models (Munk, Valdivia, Burelli; arXiv 2601.23206)](https://arxiv.org/pdf/2601.23206)
- [Drama Llama: LLM-powered storylets (arXiv 2501.09099)](https://arxiv.org/html/2501.09099v1)
- [Dramamancer: design techniques for LLM-powered interactive storytelling (arXiv 2601.18785)](https://arxiv.org/html/2601.18785)
- [Triangle-spectrum survey of interactive narrative (Senanayake, AIIDE 2025)](https://cs.uky.edu/~sgware/reading/papers/senanayake2025triangle.pdf)
- [CoDi: a director-actor framework (AIIDE)](https://ojs.aaai.org/index.php/AIIDE/article/download/36811/38949/40888)
- [A lightweight RPG design framework based on LLMs (2026)](https://journals.sagepub.com/doi/10.3233/FAIA260065)
- [Benchmarking LLM storytelling in open-ended world simulations (arXiv 2608.15654)](https://arxiv.org/pdf/2608.15654)
- [POLARIS: guiding small models to write long stories (arXiv 2606.04095)](https://arxiv.org/html/2606.04095v2)

Small models, tool use and constrained decoding:
- [KDnuggets: small language models for agentic tool calling](https://www.kdnuggets.com/5-small-language-models-for-agentic-tool-calling)
- [Best small language models 2026](https://localaimaster.com/blog/small-language-models-guide-2026)
- [Small language models for on-device agents in 2026](https://www.digitalapplied.com/blog/small-language-models-on-device-agents-2026-guide)
- [Gemma (Wikipedia)](https://en.wikipedia.org/wiki/Gemma_(language_model))
- [XGrammar (arXiv 2411.15100)](https://arxiv.org/pdf/2411.15100)
- [Guiding LLMs the right way: fast, non-invasive constrained generation (arXiv 2403.06988)](https://arxiv.org/pdf/2403.06988)
- [Small language models for agentic systems: a survey (arXiv 2510.03847)](https://arxiv.org/pdf/2510.03847)

Engines, realistic assets and MetaHuman:
- [Strayspark: Godot vs Unreal 2026](https://www.strayspark.studio/blog/godot-vs-unreal-engine-2026-comparison)
- [Ocean View Games: Unity vs Godot vs Unreal 2026](https://oceanviewgames.co.uk/blog/posts/unity-vs-godot-vs-unreal-2026)
- [Game Design Skills: Godot vs Unreal](https://gamedesignskills.com/game-design/godot-vs-unreal/)
- [Digital Production: MetaHumans for Unity, Godot and Fab](https://digitalproduction.com/2025/06/05/metahumans-graduate-ready-for-unity-godot-and-the-fab-cash-register/)
- [CG Channel: sell MetaHumans or use them in Unity or Godot](https://www.cgchannel.com/2025/06/you-can-now-sell-metahumans-or-use-them-in-unity-or-godot/)
- [Strayspark: MetaHuman 2026 migration (dissenting view on other engines)](https://www.strayspark.studio/blog/metahuman-2026-web-app-shutdown-migration-guide)
- [Poly Haven license](https://polyhaven.com/license) · [Poly Haven FAQ](https://polyhaven.com/faq)
- [Free textures guide (covers ambientCG)](https://www.lilachbullock.com/where-to-get-free-textures/)

Image-to-3D, rigging and Blender automation:
- [ComfyUI: TRELLIS.2 and Pixal3D native (NVIDIA dependency note)](https://blog.comfy.org/p/trellis2-and-pixal3d-are-now-native)
- [State of AI 3D generation 2026](https://3daistudio.com/state-of-ai-3d-generation-2026)
- [TRELLIS 2 vs Hunyuan 3D](https://trellis2.app/blog/trellis-2-vs-hunyuan-3d)
- [Best AI 3D model generators 2026: Meshy, Tripo, Rodin, Hunyuan3D, TRELLIS.2](https://agentpedia.codes/blog/best-ai-3d-model-generators-meshy-tripo-hunyuan3d-2026)
- [ComfyUI-LATO2 low-poly remesh](https://artrealmai.com/article/comfyui-lato2-neural-low-poly-remesh-trellis-hunyuan)
- [UniRig (GitHub)](https://github.com/VAST-AI-Research/UniRig) · [UniRig paper (arXiv 2504.12451)](https://arxiv.org/html/2504.12451)
- [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp) · [djeada/blender-mcp-server](https://github.com/djeada/blender-mcp-server)

2D sprite generation:
- [Tilesets and animation workflows](https://aigaming.nuilab.org/workflows/tilesets-and-animation/)
- [Indie studios and Civitai style LoRAs](https://flowith.io/blog/how-indie-game-studios-use-civitai-custom-ai-art-styles)
- [Sprite generation with LoRA](https://jacklenzotti.github.io/blog/posts/sprite-generation-lora)
- [AI game art: why consistency is the hard part](https://dev.to/makko_ai/ai-game-art-generator-characters-backgrounds-animations-and-why-consistency-is-the-hard-part-4apm)

Rights in generated images (secondary sources; check OpenAI's current terms):
- [What DALL-E 3's terms say (terms.law)](https://www.terms.law/ai-output-rights/dall-e/)
- [Kaboompics: using ChatGPT images commercially in 2026](https://blog.kaboompics.com/can-you-use-ai-generated-images-for-commercial-use/)
- [OpenAI community: copyright of generated graphics](https://community.openai.com/t/copyright-of-generated-graphics/633286)
