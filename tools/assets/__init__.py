"""Eden asset pipeline (batch B0 of design_docs/designs/1201_art_assets_design.md).

One module per stage; every stage reads and writes ``asset.json`` records under ``myassets/catalog/`` and is safe to re-run.

    python -m tools.assets bootstrap existing     records for the assets the game already uses
    python -m tools.assets queue build            the work queue from the worldgen gap list and owner requests
    python -m tools.assets brief --batch B1       S1: prompts and record stubs for a batch
    python -m tools.assets generate outbox ...    S2: paste-ready prompt packs (ChatGPT / Antigravity) ...
    python -m tools.assets generate import ...    ... and import the images dropped into _inbox/
    python -m tools.assets generate comfyui ...   S2: local batch generation through the ComfyUI API
    python -m tools.assets review select ...      S3: pick a candidate (also approve / reject for S7)
    python -m tools.assets cleanup2d ...          S4: background, trim, fit, pivot, palette, seamless tiles, sheets
    python -m tools.assets check ...              S6: automatic checks -> checks.json
    python -m tools.assets catalog build          S8: catalog.json, coverage report

Art is never committed: everything under ``myassets/`` stays out of git.
"""
