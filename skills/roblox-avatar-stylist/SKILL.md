---
name: roblox-avatar-stylist
description: Real Roblox catalog search and visual avatar try-on workflow for budgeted R6/R15 outfit recommendations using verified Marketplace items, rendered previews, and iterative visual QA.
origin: custom
---

# Roblox Avatar Stylist

Use this skill whenever the user asks for a Roblox outfit, avatar styling, catalog-item recommendation, or try-on preview.

## Non-negotiable rules

1. **Never invent AssetIds.** Every recommended catalog item must come from the `search_roblox_catalog` tool. Treat the returned AssetId, item name, creator, sale state, and current Robux price as the source of truth.
2. **Respect the user's constraints.** Keep the complete outfit within the stated total Robux budget, theme, and requested R6/R15 rig. If no combination satisfies all constraints, say so instead of silently exceeding the budget or changing the rig.
3. **Try on before finalizing.** Call `render_tryon_avatar` after selecting a candidate outfit and before presenting it as final.
4. **Inspect the returned PNG visually.** Check color harmony, overall proportions and silhouette, hair/hat interactions, face/accessory placement, layered-clothing overlap, and obvious clipping or floating parts.
5. **Iterate when QA fails.** If an item clashes or clips, identify the conflicting item, search the catalog again for a real replacement, recompute the total, and re-render. Do not finalize an outfit that has not passed visual inspection.
6. **Final answer must be auditable.** List every item with its verified current Robux price, calculate the total, state the rig, and include the direct Roblox catalog URL for every item.

## Required workflow

### Step 1 — Parse constraints

Extract the theme/style, total Robux budget, R6 or R15 preference, required/forbidden categories, and optional base user/avatar. Do not assume a budget or rig preference that the user did not provide.

### Step 2 — Search the real catalog

Call `search_roblox_catalog` for each needed category. Use maxPrice when it can prune candidates, but still verify the returned price and sale state before adding an item to the outfit. Prefer a small candidate set rather than many untested items.

### Step 3 — Build a candidate outfit

Sum verified prices before rendering. Reject any candidate whose known total exceeds the user's budget.

For a specific base avatar, call `get_user_avatar` first and use its asset/body-color/scale information as the base where appropriate.

### Step 4 — Render

Call `render_tryon_avatar` with the candidate AssetIds and requested R6/R15 rig. The tool returns an MCP PNG image plus a text summary. The image is the required visual QA artifact.

If ROBLOX_COOKIE is unavailable, the tool may return an individual-asset thumbnail fallback; label that limitation clearly and do not claim it proves full-outfit fit.

### Step 5 — Visual QA and iteration

Inspect the returned image yourself. If there is clipping, overlap, a poor silhouette, or a theme/color conflict:
1. remove or replace the offending item;
2. call `search_roblox_catalog` for a real replacement;
3. recompute the total;
4. call `render_tryon_avatar` again;
5. inspect the new image.

Repeat only while useful candidate changes remain. If the render service remains unavailable, report the blocker rather than pretending the outfit passed visual QA.

### Step 6 — Final recommendation

Present the rig, every item name, AssetId, current Robux price, direct Roblox catalog URL, total Robux, and one short visual-QA note explaining why the final combination passed.

Never substitute guessed IDs, stale prices, search snippets, or fabricated links for tool-verified catalog data.
