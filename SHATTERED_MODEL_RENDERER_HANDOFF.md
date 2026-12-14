# Shattered Baldur's Dungeon — model and renderer handoff for a coding agent

**Snapshot:** 2026-12-14. Read this before modifying the game. This document describes the actual local working tree and the work performed in the Meshy conversation, not a guarantee about the state of GitHub or future changes. Re-check paths, hashes, Git status, available dependencies and tests before acting.

## 1. Essential facts — read first

1. **The game to work on is the existing local checkout**:
   ```text
   C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e
   ```
   Call this `GAME_ROOT` below. GitHub is `https://github.com/ReuDav/ShatteredBaldursDungeon`, but the local tree contains important uncommitted and untracked changes. **Do not replace it with the GitHub version, reset it, clean it, or assume a fresh clone is equivalent.**
2. **Most model changes described below are already applied to this local source.** In this same checkout, do not reapply all historical patches, copy an old `models.py` over the current file, or look for a set of GLB files to import. The updated models are mostly procedural Python meshes in `game/render3d/models.py` and `game/render3d/trap_models.py`, plus the baked Python geometry modules listed below. The registry already points to them.
3. To see source changes, run the game/viewers from the updated source using a Python environment that already has Pygame. The pre-existing `.exe` files **were not rebuilt** during the model refactors and must not be assumed to contain any of the changes. Rebuilding executable(s) is a separate step: inspect the builder and ask the user before overwriting existing build products or installing build tools.
4. The actual game renderer and inventory preview still use a **painter's algorithm** (one depth per face), and the round-shield depth-ordering artifacts are **not fixed**. The standalone depth code is an experiment; it is not used by the game. Do not label it integrated, production-ready or a shield fix.
5. The assignment is still **incomplete**. Many items, traps, scenery and a few creature families were refactored, but the user originally requested **all** models. A registry/catalog building successfully is not evidence that every model was artistically refactored or verified in gameplay.
6. Preserve the game's existing low-poly / voxel-inspired aesthetic, silhouettes, palette, Pygame compatibility, per-face flat colors, current gameplay, usable model editor, per-part overrides and performance. Detail should be visibly improved and visually connected, but separate editor parts should remain separate.
7. The work is a **digital game asset** project. Do not introduce watertight/3D-printing requirements, convert it wholesale to textured GLB, or silently introduce NumPy, OpenGL/GPU, or native build tools as mandatory dependencies.

## 2. What the user asked for, in order

The conversation's substantive requests were:

- "Refactor ALL models ... maintaining the color scheme and the game style consistently."
- Start with weapons, items and dungeon scenery.
- Keep the sword but revise the chest; make changes more noticeable and permit a bit higher detail.
- Continue remaining weapons, potions and other items; make chest details more prominent.
- Make remaining items a bit more realistic, soften edges and make parts look linked together.
- Make armor changes more noticeable; investigate shield-rendering artifacts; continue remaining models.
- Continue scenery, explore a shield renderer fix, show remaining creatures.
- Plan depth-aware rendering, refactor rat and crab, continue scenery.
- Refactor bat and spider, continue scenery and prototype depth-aware rendering.
- Refactor golem and skeleton, continue scenery and explore faster depth-buffer approaches.
- Explore an optional native accelerated backend.
- Produce this detailed handoff for another coding agent.

Interpret "linked together" as **visual overlap / connection**, not fusing editor parts into one primitive. Keep existing part IDs, transforms, colors, grip positions, scene placement and gameplay behavior whenever practical. Use clear named per-part additions after existing parts rather than renumbering earlier ones. Verify exact behavior, especially with saved overrides.

## 3. Important locations and ownership

| Purpose | Location / status |
|---|---|
| Authoritative game source | `GAME_ROOT` above; local working tree is the source of truth. |
| Main procedural registry and builders | `GAME_ROOT\game\render3d\models.py` |
| Mesh/face/part primitives | `GAME_ROOT\game\render3d\geometry.py` |
| Trap mesh builders | `GAME_ROOT\game\render3d\trap_models.py` |
| Editor overrides | `GAME_ROOT\game\render3d\overrides.py` |
| Editor | `GAME_ROOT\helper\model_editor.py`, entry `helper\model_editor_main.py` |
| World rendering / camera / inventory preview | `game\render3d\renderer3d.py`, `camera.py`, `preview.py` |
| Runtime geometry data | `game\render3d\rat_tail_low.py`, `bat_wing_coarse.py`, `spider_leg_data.py`; keep these with `models.py`. They are Python data, not NumPy or Blender runtime dependencies. |
| Reference depth prototype | `game\render3d\depth_prototype.py`; isolated, not integrated. |
| Regression tests | `tests\test_model_stage5.py` through `test_model_stage9.py`, `tests\test_depth_prototype.py`, plus existing game tests. |
| Review patches, comparison images, renderer plan and independent speed study | `C:\Users\reuco\Documents\Meshy\Projects\project_d593c0df-c4fb-472b-abba-66902eb3dcce\model-pilot` (called `PILOT_ROOT` below). |
| Experiments and temporary drafts | A private Meshy work directory exists, but is not a durable integration source. Use the in-game files or preserved `PILOT_ROOT` deliverables instead; do not depend on private temporary paths in a future build. |

**No asset swap is needed in this exact checkout for stages already applied.** If the coding agent is working in a different checkout, port changes by comparing the relevant source/builders and data files against that checkout. Preserve that checkout's independent changes, verify dependencies and part metadata, and merge selectively. See section 11.

## 4. Local Git snapshot — preserve all user work

At this snapshot, the checked-out branch was `main`, and `HEAD` was `3c638ac10565a2c7e22c5b0b9980ff85829ee841` (`3c638ac`). The local tree had **uncommitted changes**, including modifications not created by this model task. This is an observation, not permission to stage, commit, discard, overwrite or upload anything.

```text
 M game/core/combat_engine.py
 M game/core/status.py
 M game/game.py
 M game/render3d/geometry.py
 M game/render3d/models.py
 M game/render3d/renderer3d.py
 M game/render3d/trap_models.py
 M game/ui/hud.py
 M game/ui/theme.py
 M helper/build_exe.py
?? docs/succubus_voxel.png
?? game/core/dev_console.py
?? game/render3d/bat_wing_coarse.py
?? game/render3d/depth_prototype.py
?? game/render3d/overrides.py
?? game/render3d/rat_tail_low.py
?? game/render3d/spider_leg_data.py
?? helper/model_editor.py
?? helper/model_editor_main.py
?? tests/test_depth_prototype.py
?? tests/test_model_stage5.py
?? tests/test_model_stage6.py
?? tests/test_model_stage7.py
?? tests/test_model_stage8.py
?? tests/test_model_stage9.py
?? tests/test_succubus_console.py
```

The model editor, override module, combat/UI/console changes and build changes are **local existing work**; do not assume all were authored in this conversation. Files being untracked does not mean they are disposable. Ignored artifacts such as build directories, executables, caches, save files and `bench_tmp.py` are likewise not disposable. This handoff itself will appear as a new file after it is created.

Snapshot SHA-256 values, useful as a change detector, **not** a mandate to revert:

```text
game/render3d/models.py          DEFEEA3B2F53B99C84ACA8E6949F1A9624A14DA9EBAB1F30663D1E2D01C2C03F
game/render3d/geometry.py        242B77690A5AA1FA536211507484D6FB2188E49C4598B0E8DE59C95BE2FB5D0D
game/render3d/overrides.py       984F8370F2A5897765B5B517B65BC7FE3FE42E67C79675036A487AE68670B7E4
game/render3d/renderer3d.py       B664C463108AC76A771FBECBB04FDD96A1FA15679191BC99509FA1771938A94D
game/render3d/camera.py          FF639BBE5322770D3AE4FBD7909E6E82B725092BA32A0E82302F294E696BEA46
game/render3d/preview.py         89FFDB8CC99551411DF9DD71DA0EDDCF8A550E3A3F2C157237DC606C1F21AA3B
game/render3d/depth_prototype.py E9FA598C7E5C2E2BA910183FBFACB4A18B73E9BE69B3F1918CE1C96752942EC9
requirements.txt                  7A0D435A848ECF61B598C34A5913E9CCEC72AC3AA3AF6C8FD915B0C9052A2DDD
```

Compare hashes immediately before modifying a file. If they differ, inspect and merge new work instead of overwriting. Git status and hashes naturally change when the user or another agent edits files.

## 5. Game model architecture

### 5.1 Geometry and coordinate conventions

- Geometry is produced by Python builders and rendered by a CPU/Pygame 3D pipeline, not loaded as high-poly textured FBX/GLB. `Mesh` stores vertices, `Face` records, editor `parts`, and `face_parts`. `Face` stores polygon vertex indices, RGB color and optional `glow`.
- The coordinates in `geometry.py` are in **game tile units**: X/Y horizontal, Z up, one tile = one model unit. `TILE` is the pixel/world conversion used elsewhere. Do not treat values as millimetres or GLB metres.
- The existing primitive functions include `box`, `wedge`, `cylinder`, `cone`, `sphere`, `octahedron`, and `ring`; `models.py` also includes `_soft_box`. Low-poly facets and shade variations are deliberate. Some primitives omit bottom faces and are not designed as closed printable solids.
- `Mesh.add(...)` records `Part` metadata with sequential IDs `part_0`, `part_1`, etc., offsets, scales and rotations. The editor/overrides depend on these IDs. A single part may contain multiple faces; connected appearance can be achieved by overlapping parts without fusing the editor structure.
- Dynamic mesh color is important: models may be built using different entity colors and accents. Do not bake one catalog variant's color into shared creature geometry or replace a dynamic palette with an arbitrary new texture.

### 5.2 Registry, variants and caching

- `_BUILDERS` in `models.py` maps sprite keys to builder functions. `build_model(sprite, color=(180,160,130), accent=None)` caches by sprite/color/accent in `_MODEL_CACHE`; it falls back to `_build_humanoid` if a key/builder fails certain checks. Merely receiving a mesh is therefore not proof the intended builder exists: use `has_model`, registry audits and visual inspection.
- `model_for_entity(entity)` uses `entity.sprite`, `entity.color`, `accent_color` and radius-based scaling; some bosses have special scaling. Several bestiary entities share a sprite builder with different colors: e.g. bat / swarm-of-flies appearances, spider / cave-spinner, skeleton / bone-skeleton. The visual registry model name and the bestiary entity key are not always identical.
- `TRAP_BUILDERS` from `trap_models.py` is added to `_BUILDERS` as `trap_<key>`. Scroll rune builders are also registered dynamically. Do not only count literal dictionary entries.
- Four relevant caches exist: `_MODEL_CACHE`, `_GEAR_CACHE`, `_PARTS_CACHE`, `_HAND_CACHE`. An in-memory audit confirmed changing mocked override data after the first `build_model('rat')` still returns the cached mesh. Restart the process or deliberately invalidate the relevant cache when testing changed builders/overrides. Do not mutate a cached shared mesh in place in a way that unexpectedly changes all instances.
- The animated hero and held-weapon builders use their own paths/caches; the held-weapon path calls `_BUILDERS` directly. Do not assume changing a ground-model override automatically changes the animated hero or held weapon.
- Hero body, gear and held weapons have separate paths (`build_player_geared`, `build_player_parts`, `build_weapon_in_hand`, `_PARTS_CACHE`, `_HAND_CACHE`, `_GRIP_HEIGHTS` and related weapon specs). Check the item on the ground, in inventory and in the hero's hand, including animation and grip alignment. Do not infer a correct held pivot from a ground-item preview alone.

### 5.3 Overrides and editor

- `overrides.py` reads `assets/model_overrides.json` in the source layout; it supports per-sprite `parts` and optional `new_parts`, including transforms, visibility and color. Rotation order is X→Y→Z, then component scale, then offset; rotations are in degrees.
- **Path caveat:** despite its docstring describing a first-existing-file search, the current `overrides_path()` selects the source/dev path when its parent `assets` directory exists, even if the JSON does not. In frozen one-file builds, an extracted assets directory could make editor writes temporary rather than persistent beside the EXE; this is a risk inferred from the implementation, not a verified frozen-runtime result. Check the actual editor/game path and persistence before depending on it.
- **At the stage-9 apply time**, no `assets/model_overrides.json` or root `model_overrides.json` was present. That is only a historical observation; check again. Never delete/overwrite a user-created override file to make tests pass.
- `build_model` applies overrides inside a broad exception handler and caches the result. Preserve this behavior deliberately or design a separately tested improvement; it can conceal errors. Existing tests mock hiding of a part; they do not prove every editor operation, on-disk reload, UI interaction or every override combination works.
- The editor is a local existing tool. Preserve original part IDs, offsets, scales, rotations and mapping wherever possible. A nested mesh added to `Mesh` becomes one top-level part, not a recursively flattened set of editable parts. For new parts, append instead of inserting ahead of old ones. Re-run `tests/test_model_stage5.py` through `test_model_stage9.py`, perform actual editor interaction/override reload where possible, and compare original metadata before/after.
- **Confirmed existing override defect, not repaired by these model passes:** with a nonempty mocked override on a two-part, ten-face mesh, `apply_overrides` returned 10 faces but 20 `face_parts` entries, starting with five empty IDs; returned `parts` metadata was empty. This happens because `_record=False` adds empty IDs and the override code appends IDs again. The editor's face-based picking/highlighting may therefore be wrong. Independently reproduced in memory without writing JSON. Test `len(face_parts) == len(faces)` **after** an actual override, and verify picking/highlighting before claiming full compatibility.
- **Confirmed existing all-hidden behavior:** when every part is hidden, `apply_overrides` falls back to the original visible mesh instead of returning an empty one. Invalid/missing JSON is silently treated as empty; saving rewrites the JSON. Inspect and fix these separately if asked, with regression tests and preservation of real user overrides. Existing stage tests exercise some hide behavior but do not catch these defects.
- Editor capabilities include selection, gizmos, transforms, color/hide, add/duplicate/mirror and undo/redo/autosave. The audited duplicate operation can substitute a generic small box for an original part rather than reproducing its geometry. Verify this behavior in a safe copy before relying on duplication; launching and interacting with the editor can write override data.

### 5.4 Image-derived weapon route is present but not active

- `game/render3d/sprite_meshes.py` contains a particular 2D weapon-sprite-to-voxel-relief routine: it crops transparent/color-key pixels, reduces them to a grid, chooses cell colors, connects some diagonal gaps and infers depth bands from the silhouette. That is not a general image-to-3D reconstruction, character importer or GLB loader; unseen surfaces cannot be recovered from a single sprite.
- The current runtime was independently inspected: `SPRITE_WEAPONS` contains 51 entries, `_CRAFTED_WEAPONS` contains 60, and `RELIEF_WEAPONS` is empty. Despite older comments about sprite-traced thrown weapons, no current weapon key is routed through the relief set; `tests/test_chasm_diamond_healing.py` also notes nothing is currently traced from a picture. Respect the actual runtime and tests, not stale comments.
- `docs/succubus_voxel.png` is an existing untracked local image; the inspected succubus builder is procedural. Do not assume that image was newly generated here or that the game automatically imports it. `models.py` mentions OBJ/GLB as a possible future loader, not an implemented asset pipeline. No evidence in this audit establishes the original provenance of every game asset.

## 6. Model refactoring history and current applied scope

The numbered stages below are **review milestones**, not separate game releases. Later stages can revise shapes modified in earlier stages. Meshes in the current local `models.py` are the source of truth. A key changing in the registry means its built geometry hash changed between saved snapshots; it does **not** imply that every unrelated key was artistically reviewed.

### Pilot and stage 2 — sword family / chest

- Pilot explored a faceted sword, chest lid bands and matching mimic disguise. The user kept the sword direction but requested a more prominent chest and greater detail. Stage 2 refined the sword family, chest and mimic while preserving game colors and overall visual language. Saved `sword-chest-pilot.patch`, `weapon-chest-stage2.patch`, and comparison/game-view images.
- Pilot draft: 46 renderer/weapon tests and item/entity audits passed; gameplay and editor compatibility were not yet verified. Stage 2: 46 targeted renderer/weapon tests and an item audit passed; sword bounds and grip positions were retained. The chest was still subtle at game zoom.
- A saved registry comparison for the delivered sword family recorded changes to: `item_bastard_sword`, `item_broadsword`, `item_greatsword`, `item_longsword`, `item_shortsword`, `item_sword`, `item_worn_shortsword`.
- Do not assume an old patch is the final version of the chest: subsequent stage 3 revised it further.

### Stage 3 — weapons, potions and chest

- Refined curved blades, axes, throwing knives, curved polearms, potion variants and closed/open/mimic chest presentation. Bottle highlights became surface facets rather than protrusions. Curved weapons were reviewed from more than one angle and the chest was inspected in a dungeon screenshot. Some blade silhouettes changed slightly while grips were retained; bows, hammers and other weapons remained.
- Historical checks: 63 targeted tests and a 154-item audit passed; a fixed headless scene was around 9 ms/frame, not full gameplay.
- Registry-changed keys: `chest`, `chest_open`, `mimic_chest`, `item_antidote`, `item_assassins_blade`, `item_battle_axe`, `item_corrosive_gas`, `item_dagger`, `item_dirk`, `item_experience`, `item_frost`, `item_glaive`, `item_greataxe`, `item_greater_heal`, `item_hand_axe`, `item_haste`, `item_heal_potion`, `item_holy_water`, `item_invisibility`, `item_katana`, `item_kunai`, `item_levitation`, `item_liquid_flame`, `item_might`, `item_mind_vision`, `item_paralytic_gas`, `item_poisoned_dagger`, `item_potion`, `item_purity`, `item_rapier`, `item_runic_blade`, `item_sai`, `item_scimitar`, `item_sickle`, `item_small_heal`, `item_strength_potion`, `item_throwing_knife`, `item_tomahawk`, `item_toxic_gas`, `item_war_scythe`.

### Stage 4 — connected items / armor / shields

- Continued the item pass, softening armor corners, rounding flasks/scroll rollers and visually connecting food components while retaining editable round shields. This stage affected armor/shields, potions, food and scroll/rune variants. Later stage 5 further revised armor; do not restore stage-4 armor over stage 5.
- Historical checks: 99 targeted tests, a 154-item audit and 254-model build passed; one fixed headless scene was about 9 ms/frame. The shield rim still suffered sorting artifacts; hiding the rim could expose an uncovered border.
- Registry-changed keys: `item_bread`, `item_buckler`, `item_chain`, `item_cloth`, `item_corrosive_gas`, `item_epic_armor`, `item_epic_shield`, `item_experience`, `item_frost`, `item_fruit`, `item_full_plate`, `item_greater_heal`, `item_haste`, `item_heal_potion`, `item_healing_scroll`, `item_hide`, `item_invisibility`, `item_leather`, `item_levitation`, `item_liquid_flame`, `item_meat`, `item_might`, `item_mind_vision`, `item_paralytic_gas`, `item_plate`, `item_potion`, `item_purity`, `item_ration`, `item_round_shield`, `item_scale`, `item_scroll`, `item_scroll_challenge`, `item_scroll_enchantment`, `item_scroll_healing_scroll`, `item_scroll_identify`, `item_scroll_lullaby`, `item_scroll_magic_mapping`, `item_scroll_mirror_image`, `item_scroll_psionic_blast`, `item_scroll_recharging`, `item_scroll_remove_curse`, `item_scroll_teleportation`, `item_scroll_terror`, `item_scroll_upgrade_scroll`, `item_scroll_wipe_out`, `item_small_heal`, `item_splint`, `item_strength_potion`, `item_studded`, `item_toxic_gas`, `item_upgrade_scroll`.
- Shield geometry adjustments were attempted, but **did not resolve depth-sorting artifacts**. Do not report a rendering fix based on the shield meshes alone.

### Stage 5 — more noticeable armor, traps and props

- Further refined armor silhouettes, studs and connected plates, beveled trap frame/bed/rivet alignment, locked chest and backpack straps; straps were repositioned and the backpack height reduced. `trap_models.py` is an important changed file, not merely `models.py`.
- Historical checks: 492 draft tests and 119 targeted applied-source tests passed; 254 registered models built and existing part IDs were checked. Three earlier geometry-focused shield repair attempts did not fix the sorting artifact; do not continue geometry-only retries without new evidence.
- Registry-changed keys: `chest_locked`, `green_backpack`, `item_chain`, `item_cloth`, `item_epic_armor`, `item_full_plate`, `item_hide`, `item_leather`, `item_plate`, `item_robes`, `item_scale`, `item_splint`, `item_studded`, `trap_alarm`, `trap_blazing`, `trap_burning`, `trap_chilling`, `trap_confusion_gas`, `trap_corrosive_gas`, `trap_cursing`, `trap_disarming`, `trap_disintegration`, `trap_distortion`, `trap_explosive`, `trap_flashing`, `trap_flock`, `trap_frost`, `trap_gateway`, `trap_geyser`, `trap_grim`, `trap_gripping`, `trap_guardian`, `trap_ooze`, `trap_pitfall`, `trap_poison_dart`, `trap_rockfall`, `trap_shocking`, `trap_spike`, `trap_storm`, `trap_summoning`, `trap_teleportation`, `trap_toxic_gas`, `trap_warping`, `trap_weakening`, `trap_worn_dart`.
- `tests/test_model_stage5.py` checks selected part IDs, override hiding, plate overlap, trap-bed/frame/rivets and backpack/chest parts. It is not a complete manual in-game review of every trap/armor.

### Stage 6 — dungeon scenery

- Refined `barricade`, `bookshelf`, `bookshelf_burning`, `pedestal`, `pillar`, `stairs_down`, `stairs_up`, `stone_column`, `well`. Notable details include fitted books, shorter bookshelves, well block origins/footprint, joined stair markers and barricade cross braces. Preserve placement and collision assumptions; do not simply resize architectural pieces to match a preview.
- `tests/test_model_stage6.py` covers selected existing IDs and connections. A stage-6 draft passed **501 tests**, with **73 targeted tests** on applied files at that point; this is historical, not a fresh result.

### Stage 7 — rat, crab, doors, throne and pylon

- `rat`: curved baked, editable tail; four connected feet; muzzle. `game/render3d/rat_tail_low.py` is required. `crab`: eight joined segmented legs and smoother shell. Color variants reuse the appropriate builder/palette.
- `door_open`, `door_open_double_left`, `door_open_double_right`: corrected bands/handles; `throne` and `pylon` base details were softened. Original part metadata was compared against the baseline.
- `tests/test_model_stage7.py` checks selected IDs/overrides, rat tail and feet, eight crab legs and open-door bands/handle direction. Draft: **505 tests**; applied source: **77 targeted tests**. Registry: **254 builds**, creature catalog **67 entries**. A noisy four-creature headless benchmark was roughly **2–5 ms slower** than its earlier baseline; that was not a gameplay measurement.

### Stage 8 — bat, spider, bones and torches; isolated depth prototype

- `bat`: gently bent baked wings, visible ears/eyes, dynamic face shades. Requires `bat_wing_coarse.py`. `spider`: eight legs extending from the body with lower sections appended as editable parts; requires `spider_leg_data.py`. Shared entity variants use their original game colors.
- Scenery: `bone_pile`, `torch`, `torch_small`. Original IDs/transforms for those keys and the bat/spider were audited unchanged.
- `tests/test_model_stage8.py` checks parts and selected connections; `test_depth_prototype.py` checks the separate reference rasterizer. The stage-8 draft passed **516 tests**, applied files **61 targeted tests**. A fixed four-variant headless scene was about **7.7 ms before** and **8.2–8.4 ms after**; not full gameplay.
- `depth_prototype.py` is present in the game folder but is **not called by the production renderer**. It is an opaque-triangle reference only; see section 8.

### Stage 9 — golem, skeleton, corpse and hanging skeleton

- `golem`: softened/faceted existing stone pieces plus separately editable shoulders, fists and two chest panels. `skeleton`: softened rib bars plus hips, collar, feet, jaw and hand/weapon connection. `bone_skeleton` is a color variant using the skeleton sprite.
- `corpse`: more distinct spine/rib/leg structure; `hanging_skeleton`: connected chain, jaw and arm links. The hanging prop kept the established ceiling-anchor/bounds; check actual wall placement if modifying it further.
- Existing part IDs and transform metadata were compared and remained unchanged for these four keys. Final saved registry change counts: `corpse` 38→91 faces, `golem` 60→114, `hanging_skeleton` 171→186, `skeleton` 107→157. These are geometry-face counts, not frame times or triangle counts.
- Stage-9 final draft: **520 tests passed**. After applying: **65 focused tests passed**; all **254 registered models** built and all **67 creature catalog entries** built. Delivered preview images were byte-identical to the tested draft previews.
- A serial, fixed-scene four-creature headless measurement was about **8.6 ms median before** and **9.4–9.5 ms after**. This is a single limited draw benchmark, not a claim about gameplay FPS.

## 7. Review artifacts and visual references

All paths in this section are relative to `PILOT_ROOT` from section 3. They are review aids; the PNGs are not game assets, and the patches are historical deltas, **not instructions to reapply them blindly**.

| Stage | Patch | Relevant previews / checks |
|---|---|---|
| Pilot | `sword-chest-pilot.patch` | `sword-chest-comparison.png` |
| 2 | `weapon-chest-stage2.patch` | `stage2-sword-family.png`, `stage2-chest-and-sword.png`, `stage2-in-game.png` |
| 3 | `weapons-potions-chest-stage3.patch` | `stage3-weapons-potions.png`, `stage3-curved-weapons.png`, `stage3-chest-in-game.png` |
| 4 | `connected-items-stage4.patch` | `armor-shields-stage4.png`, `potions-stage4.png`, `scrolls-food-keys-stage4.png` |
| 5 | `armor-traps-props-stage5.patch` | `armor-comparison-stage5.png`, `traps-stage5.png`, `props-stage5.png` |
| 6 | `scenery-stage6.patch` | `scenery-comparison-stage6.png`, `scenery-in-dungeon-stage6.png` |
| 7 | `creatures-scenery-stage7.patch` | `rat-crab-comparison-stage7.png`, `rat-crab-in-dungeon-stage7.png`, `doors-scenery-comparison-stage7.png` |
| 8 | `bat-spider-scenery-depth-stage8.patch` | `bat-spider-comparison-stage8.png`, `bat-spider-in-dungeon-stage8.png`, `bones-torches-comparison-stage8.png`, `depth-prototype-stage8.png` |
| 9 | `golem-skeleton-scenery-stage9-crlf.patch` | `golem-skeleton-comparison-stage9.png`, `golem-skeleton-in-dungeon-stage9.png`, `corpse-hanging-skeleton-stage9.png` |

Other review material: `native-depth-stage10\README.md` and its sibling files contain the optional native rasterizer study; `remaining-creatures.png` shows the 57 creature/NPC catalog, and `remaining-bosses.png` the 10 boss/boss-part catalog, using game colors. They were presented as the remaining catalog at stage 6; some displayed variants were subsequently refactored in stages 7–9. These images are a **catalog**, not proof of a completed refactor. `depth-aware-renderer-plan.md` is a design plan, not an integrated feature. `depth-speed-stage9\` contains the later isolated speed study.

**Patch warning:** The first `golem-skeleton-scenery-stage9.patch` was generated with incompatible line endings for the Windows baseline and failed a clean apply check. It was left in place. Use the separate `golem-skeleton-scenery-stage9-crlf.patch` for review of stage 9: it was checked forward against the stage-8 draft and reverse against the applied stage-9 tree. Even the corrected patch must not be applied to the already-updated current checkout. Other historical patches have not all been revalidated against arbitrary checkouts; always use `git apply --check` against a known matching baseline and check CRLF/context before considering a selective port.

## 8. Rendering problem and experiments — what is and is not done

### 8.1 Production behavior and why shields still show artifacts

- World `Camera3D.project_face` in `camera.py` computes projected integer screen points and a **single average camera depth per face**. In the current path, faces with a vertex at/behind `NEAR` are rejected rather than clipped.
- `renderer3d.py` collects shaded faces from static and dynamic meshes, sorts by average depth and uses `pygame.draw.polygon`. This is efficient but cannot correctly order intersections or cyclic overlaps; one face-level sort cannot guarantee pixel-level depth for a shield intersecting/overlapping a body, weapon or wall.
- Some RGBA faces, notably black Goo, use a separately composited overlay. Other passes cover lighting, fog, shadows, particles, halos, UI/effects and item rendering. These passes must be classified and deliberately preserved in any integration. The model editor and creature viewer also have their own projections/painter sorting, so verify them separately rather than assuming the world or item-preview fix covers every tool.
- `preview.py` is a separate orthographic renderer with its own face sorting; fixing only the world path does not automatically fix inventory previews.
- Neither the geometry-only shield revisions nor the separate depth prototype prove the in-game shield issue is fixed.

### 8.2 Existing depth reference

`game/render3d/depth_prototype.py` implements a small independent `DepthPrototype`:

- Opaque RGB screen-space triangles only; positive forward camera depth for its view input.
- Near-plane polygon clipping before perspective division; a clipped triangle can produce a quad, triangulated as a fan.
- Per-pixel top-left shared-edge rule, double depth values and strict greater-than visibility: exact ties keep the first fragment. Perspective depth uses `1/z`; orthographic callers must use a linearly interpolated score such as `-z`.
- `tests/test_depth_prototype.py` tests selected crossings, near clipping, orthographic scoring, shared edges, ties and invalid cases.
- It is a correctness experiment, not wired to gameplay. It lacks complete game-scene collection, general n-gon handling, transparency, lighting/fog/effects integration and acceptable reference-Python performance.

### 8.3 Faster Python/Pygame and optional NumPy study

The independently saved files are in `PILOT_ROOT\depth-speed-stage9\`:

- `README.md`: exact setup, methodology, numerical caveats, results and reproduction commands.
- `depth_backends.py`: Pygame scanline and optional NumPy candidates.
- `run_backend.py`: Pygame-only batched horizontal runs.
- `test_depth_backends.py`, `extreme_probe.py`, `benchmark_depth.py`, `results.json`.
- All candidates are standalone. NumPy was already available in the Meshy environment for the study; it is **not** listed in the game's requirements and must not become mandatory without user agreement.

An independently repeated synthetic **640×480 / 240 triangles** case measured medians approximately **487 ms** original reference, **237 ms** Pygame-only batched runs and **21 ms** optional NumPy. These values are *only* the clear/rasterization of synthetic triangles, not the entire game frame; camera transform, clipping, scene collection, display, gameplay and effects were excluded. All candidates matched reference RGB/depth/write counts in the tested cases; seven correctness tests passed with and without NumPy, and a 1,200-case extreme-coordinate color probe reported zero mismatches after fallback. This is differential testing against a prototype, **not a proof** of arbitrary numerical correctness, general polygon handling, transparency or real-game acceptability. The NumPy timing alone already exceeds a 16.67-ms 60-Hz whole-frame budget for that synthetic case.

### 8.4 Native acceleration

The user's next request was to explore an optional native backend. A standalone C/ctypes experiment was then built and preserved at `PILOT_ROOT\native-depth-stage10\`. It is **not integrated into the game**, and no game source, requirements, production renderer, executables or installed packages were changed by the native study.

Files:
- `depth_native.c`: portable C99 screen-space opaque triangle rasterizer; batched entry point, no SDL/NumPy/Python runtime dependency in the C code. Build without fast-math or fused floating-point contraction.
- `native_depth.py`: optional ctypes wrapper; calls the C routine for 32-bit Pygame surfaces using the actual pitch, locking and mapped pixel format. It inherits near clipping/projection from the Python prototype. It can render one triangle or a batch.
- `depth_native.dll`: locally compiled **Windows x64 proof-of-concept**, using the already installed GCC 16.2 and Windows UCRT. It is not a tested portable or shippable release binary. Source and explicit build commands are in the study README. Do not put it into production or an executable without a deliberate platform/deployment review and user approval.
- `test_native_depth.py`, `benchmark_native.py`, `verify_artifacts.py`, `results.json`, `test-output.txt`, `test-no-numpy-output.txt`, `benchmark-output.txt`, `verify-output.txt`; `native-medium.png` and `native-medium-depth.bin` are synthetic diagnostic outputs, not game assets. `README.md` documents all assumptions, results and reproduction. Its reproduction commands first copy the folder to a new private work location because the benchmark regenerates result/image files.
- Wrapper fallback on a missing DLL uses the **slow Python depth prototype**, not the game's production painter renderer. A future game integration must implement its own explicit, tested production-painter fallback; do not confuse the two.

On the original 2-warmup / 12-sample synthetic **640×480, 240-triangle** case, medians were **521.284 ms** Python reference, **5.599 ms** native per triangle, **4.170 ms** native batched, and **20.747 ms** optional NumPy. A separate 5-sample check of the preserved files measured **568.145 ms** reference, **7.633 ms** per triangle, **4.762 ms** batched and **25.835 ms** NumPy; all four matched on RGB, full float64 depth and write count in that scene. Timings include clear, Python validation/packing, color mapping, surface locking and rasterization; they exclude scene generation/traversal, camera transforms, clipping/projection, lighting, overlays, display/blit and gameplay. The variability and synthetic scope matter. Even a ~4–5 ms raster pass does **not** establish acceptable end-to-end FPS or a 60-Hz frame budget in the real game.

Seven native test groups passed independently both normally and with NumPy imports blocked. The preserved C source was also independently rebuilt with the documented GCC flags into a separate temporary directory and passed the same seven groups. Checks cover 550 successive seeded triangles, per-triangle and batched pixel/depth/count comparisons, shared edges, ties, near cases inherited from the reference, buffer dimensions/capacity guards, padded pitch, color masks, lock release, missing-DLL fallback and 1,200 selected extreme-coordinate inputs. Saved PNG and binary depth were reopened and compared to a fresh reference render. These are tests against the reference, not proof for arbitrary floating-point inputs, compilers, raw pointers or platforms. The raw C entry point cannot verify forged pointer validity, allocation ownership, non-overlap or thread safety. Windows x64 was tested; other platforms were not.

The next meaningful step is to capture/profile representative real game geometry and verify the renderer integration plan, not to treat this proof-of-concept as production-ready. Transparency, n-gons, actual shield scenes, game visual effects, full frame cost and frozen/packaged deployment remain untested.

### 8.5 Safe future integration plan — do not skip stages

1. Establish repeatable real-world shield baselines: held/moving and ground shields, multiple shield types, yaw/pitch/distance, overlapping actors and walls, and orthographic inventory previews; save screenshots with game version and settings. Add Goo, fog, lights, particles, HUD and near-plane cases.
2. Capture representative real scene distributions, render-scale, face/triangle counts, overdraw, frame median/p95 and memory. Synthetic microbenchmarks alone are not representative gameplay performance.
3. Retain per-vertex camera depth through **all relevant opaque scene producers**; clip at the near plane before dividing; triangulate real face shapes correctly, including concave polygons. Preserve face colors, normals, backface and two-sided behavior, lighting/glow and all required data.
4. Add a genuinely optional, selectable world backend behind a switch with the existing painter fallback intact. Never implement a shield-only overlay that ignores walls/actors; it cannot generally resolve intersections.
5. Implement depth-tested translucent passes deliberately. Preserve Goo blending/ordering and classify all shadows/particles/fog/effects; HUD should not be blindly depth-tested against world geometry.
6. Adapt the independent orthographic preview separately using linear depth. Preserve its outlines/lighting and validate inventory UI behavior.
7. Add test scenes for intersections, near clipping, ties, shared edges, concave faces, transparency and round shields. Compare screenshots/metrics in gameplay, dense scenes, preview, editor and fallback.
8. Only consider default enablement, extra dependencies or packaging after the user agrees to the tradeoffs and correctness/performance are demonstrated. No integration has been authorized merely by the existence of a prototype.

## 9. Tests and commands for another agent

### 9.1 Environment

`requirements.txt` contains `pygame>=2.5.0`. The Meshy-bundled Python used during these checks was:

```text
C:\Users\reuco\AppData\Local\Programs\Meshy\resources\app\dist\native\python\python.exe
```

The pre-existing Pygame installation used without installing packages was:

```text
C:\Users\reuco\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\site-packages
```

These are machine-specific. Check whether they still exist and whether that Pygame matches the selected Python. The user previously declined a Pygame installation; do not silently retry a package install or add dependencies. Use an existing working interpreter when available. If an environment is genuinely missing, explain and obtain appropriate permission rather than changing it implicitly.

### 9.2 Read-only state checks (PowerShell)

```powershell
$game = 'C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e'
git -C $game status --short --branch
git -C $game log -1 --format='%H %s'
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $game 'game\render3d\models.py')
Test-Path -LiteralPath (Join-Path $game 'assets\model_overrides.json')
```

Take a non-destructive snapshot or create an isolated draft **only with care to preserve all tracked, untracked and ignored user content**. Do not run `git reset`, `git clean`, `git checkout --`, or blind whole-file replacements.

### 9.3 Headless full suite using the already installed Pygame

The following follows the setup used for historical tests. It writes test saves to a **new unique temporary path**, not the user's save directory. It does not install anything. Verify the two fixed paths first. `sys.dont_write_bytecode=True` avoids writing Python bytecode from this invocation. Some tests can still write their own temporary outputs; inspect them if the environment needs stricter isolation.

```powershell
$game = 'C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e'
$python = 'C:\Users\reuco\AppData\Local\Programs\Meshy\resources\app\dist\native\python\python.exe'
$site = 'C:\Users\reuco\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\site-packages'
if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath $site)) { throw 'Select an existing Python/Pygame environment first.' }
$env:SDL_VIDEODRIVER='dummy'
$env:SDL_AUDIODRIVER='dummy'
$env:PYGAME_HIDE_SUPPORT_PROMPT='1'
$env:DOTEYE_SAVE_DIR = Join-Path $env:TEMP ('shattered-handoff-tests-' + [guid]::NewGuid())
$env:HANDOFF_GAME=$game
$env:HANDOFF_SITE=$site
& $python -c "import os,sys,unittest;sys.dont_write_bytecode=True;g=os.environ['HANDOFF_GAME'];sys.path[:0]=[g,os.environ['HANDOFF_SITE']];r=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(os.path.join(g,'tests'),top_level_dir=g));raise SystemExit(not r.wasSuccessful())"
```

Targeted suite after integration, using the same environment variables and paths (the listed command was rerun on the local game during this handoff and passed 65 tests):

```powershell
& $python -c "import os,sys,unittest;sys.dont_write_bytecode=True;sys.path[:0]=[os.environ['HANDOFF_GAME'],os.environ['HANDOFF_SITE']];names=['tests.test_model_stage5','tests.test_model_stage6','tests.test_model_stage7','tests.test_model_stage8','tests.test_model_stage9','tests.test_depth_prototype','tests.test_render3d','tests.test_zone_monsters','tests.test_goo_visuals','tests.test_dressing_rules'];r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(names));raise SystemExit(not r.wasSuccessful())"
```

To check the creature catalog programmatically, from an environment with Pygame and game root on `sys.path`:

```python
from helper.entity_viewer import main
raise SystemExit(main(['--check']))
```

The prior catalog check reported **4 categories, 67 models**, all building. Check `_BUILDERS` / `has_model()` separately: the most recent registry inventory built **254 keys**. Repeat these checks; passing them only means builders run, not that every model is refactored, visually correct or performant.

For manual source gameplay, use the game's existing launch instructions in `README.md` and a working Python/Pygame environment, e.g. `python main.py --seed 4242`. `python main.py --smoke-test` is a headless smoke test. For the local model editor, inspect `helper/model_editor_main.py` and its dependencies first; starting a GUI and saving an edit may write `assets/model_overrides.json`. **Do not overwrite a user's editor overrides.**

### 9.4 Required verification beyond unit tests

- Review selected model variants at several angles and actual dungeon/inventory/held-weapon size, against the reference screenshots and the user's color/style request. Check silhouettes, clipping, part joins, pivot/grip, transparency and painter-sort artifacts.
- Compare old/new original part IDs, offsets, scales, rotations and relevant `face_parts`; test hide/color/transform override behavior and saved override reload in a safe copy.
- Build **all** registered models and relevant creature variants, and check there are no silent fallback models. Run focused tests and the full suite.
- Inspect actual world placement for doors/stairs/wells/wall decorations/traps; preserve footprints and game semantics. Check collision, player movement and equipment, not only standalone model previews.
- Benchmark fixed seeds/scenes before and after with identical display settings, resolutions and workload. Report median and distribution and the number of samples; do not claim unchanged frame rate from a screenshot or one microbenchmark.
- Be explicit about manual gameplay, exe packaging, cloud tasks, transparency, test failures and anything not verified. Existing screenshots and historical numbers do not replace a fresh verification after future edits.

## 10. Open work and priorities

1. **Audit the unrefactored remainder** of the 254 registered model keys and all 67 creature/boss catalog entries against `remaining-creatures.png`, `remaining-bosses.png`, current game code and actual variants. Do not infer completeness from registry counts. Choose manageable batches and maintain the palette, part editor compatibility and performance.
2. Continue meaningful scenery work beyond the subsets in sections 6–7, only after checking how each prop is placed in the dungeon. Several already improved pieces can still need visual polish; do not undo their fixes.
3. Build reproducible shield cases and a renderer baseline. Depth-sort fixes remain a separate, higher-risk engineering project. Test actual world and inventory paths; no synthetic rasterizer currently proves an in-game shield fix.
4. The first native acceleration study is complete and preserved separately; assess representative real game scenes and deployment concerns before considering any opt-in integration. Keep the game running without a compiler/optional library. Do not silently modify `requirements.txt`, enable the native prototype by default or change deployment.
5. Run a full interactive gameplay/editor regression and, if specifically requested/approved, rebuild and test fresh executable(s). The current existing executables are not proof that source changes were packaged.

## 11. How to transfer changes to a different checkout safely

1. Confirm which checkout the user actually wants changed. If it is the exact `GAME_ROOT` above, inspect the current files first: stage 1–9 source changes are already present and need no second application.
2. Capture the target's `git status --short --branch`, relevant SHA-256 hashes, local overrides and current source version. Preserve every uncommitted/untracked change; do not assume this handoff's snapshot equals the target now.
3. Compare the target's `models.py`, `trap_models.py`, `geometry.py`, editor/override code and required baked data modules to the source snapshot. Compare visual/part metadata and build/test behavior, not only timestamps.
4. Use stage patches and preview images **for review/history**. They are successive deltas against specific earlier states. Run `git apply --check` only on a compatible isolated baseline; do not run all patches on an already-updated tree. The stage-9 CRLF patch is the checked version; the LF version is known incompatible with the original Windows baseline. Resolve differences manually and narrowly, including existing target edits.
5. If porting only rat/bat/spider, include the corresponding baked data module and verify that the target's model builder references it. Do not paste a single builder without its helper functions/imports and palette/part metadata.
6. Validate all relevant keys, dynamic color variants, editor IDs, local overrides, held weapon positions, bounding/placement and registry/catalog. Run the appropriate targeted tests plus the full suite and review real in-game views.
7. A source update does not update prebuilt `.exe` files. After source validation, discuss whether to rebuild the game and separate viewers/editor; inspect the current `helper/build_exe.py` targets and existing outputs. Do not overwrite binaries or install PyInstaller without the user's approval.

## 12. Suggested prompt for the other coding agent

> Read `SHATTERED_MODEL_RENDERER_HANDOFF.md` in the game root in full. First report `git status`, confirm the current source hashes and whether the stage-1–9 models and baked data modules are already present, and identify any user changes. Do not reset, clean, overwrite files, reapply historical patches, install dependencies, or rebuild executables without asking. Preserve Pygame, flat-face palette, low-poly style, editor part IDs/overrides, game placement and performance. Compare the current models with the named preview images. Then propose a small next batch from the unrefactored remainder, or establish an actual shield-rendering baseline as a separate task. Make changes in an isolated draft, verify registry/variants, editor behavior, tests, appearance and frame cost, and only merge the specific approved changes. The depth prototypes are experimental and do not establish an in-game shield fix.

## 13. Evidence and limitations

- The actual local files and a registry audit were checked at the snapshot. Stage-specific detailed inventories above use saved comparison outputs, not a claim that every one of 254 models received an individual refactor.
- The tests and benchmarks quoted are historical results for their named draft/applied state. The 520-test run was on the stage-9 draft; the 65-test subset was run on applied source. A real interactive end-to-end playthrough was not completed.
- Visual inspection was limited to the saved previews and selected headless dungeon images. No user acceptance of every individual mesh is implied.
- No game or viewer executables were rebuilt in these refactor stages. A separate Windows x64 experimental native DLL was compiled for the standalone depth study only. No new mandatory package was installed for depth experiments. Existing local non-model work has been preserved, not attributed to this conversation.
- Absolute paths are specific to this Windows machine. If artifacts are moved, update references and verify copies; private work folders may not persist.
