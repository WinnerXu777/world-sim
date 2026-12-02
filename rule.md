# Rules

## End of day: sync the assets to Google Drive
At the end of every working day, the session closing the day (normally the orchestrator) does this:

1. Zip the `myassets/` folder **without `myassets/3D/`** into a fresh `myassets.zip` (the 2D assets).
2. If `myassets/3D/` changed that day, zip it into a fresh `myassets_3D.zip` (the 3D assets).
3. Upload the new archive(s) to the owner's Google Drive with the Google Drive connector, in the same folder as the current copies (My Drive root). Last known `myassets.zip` copies: `1lpB29bUfn9r6EHJ9j3pruiF8u_mv-Ffv` (2026-11-18) and `1w9Cg3M9SQvvGDkRnDaxrjgqrUrgB0Fir` (2026-11-27, newest). No `myassets_3D.zip` exists yet.
4. Rename or trash old copies on Drive only after the owner says yes.
5. Record the new Drive file id(s) in the day's handover, so the next upload knows which files to replace.

Notes:
- 3D files (meshes, `.blend`, `.glb`, LODs) live only under `myassets/3D/`; see `design_docs/designs/1201_art_assets_design.md` section 4.4.
- `myassets/`, `myassets.zip` and `myassets_3D.zip` are never committed to git.
- If the upload fails or is skipped, say so in the handover. Then the next day's first session does it.
