# 3dmodelingstack audit és integrációs jegyzőkönyv

Forrás: <https://github.com/MacWulf/3dmodelingstack>  
Vendelt másolat: `tools/3dmodelingstack/` (`.git` nélkül), commit `d0aab3e20b3f29372ffc14d1d60ad212a010f59e`, `pyproject.toml` verzió `0.6.4`.  
A fájl nem módosítja az upstream kódot; a tények a fenti másolatból és a `stack3d`/`docs`/`launch` forrásokból származnak.

## 1. Belépési pontok és architektúra

| Belépés | Hely / parancs | Megjegyzés |
| --- | --- | --- |
| Telepítő | `python install.py --home "$HOME/.stack3d" --codex --native` | A `docs/installation.md` szerint; a `launch.py` a `$HOME/.stack3d` alá generálódik. |
| Kezelt CLI | `python -I $HOME/.stack3d/launch.py doctor`, `self-test`, `install-component`, `remove-component` | A README és az installation doc által dokumentált operátori parancsok. |
| Python CLI script | `stack3d = stack3d.platform.cli:main` | `pyproject.toml` `[project.scripts]`. |
| MCP szerver | `asset-orchestrator = stack3d.server:main`; `python -m stack3d.server` | stdio MCP; `server.py` regisztrálja a generikus és platform eszközöket. |
| Helyi generátor provider | `provider --brief <json> --output <glb>` | A `stack3d.providers.run_local()` hívja meg; hibánál/üres kimenetnél blokkol. |
| Adaptálogok | `stack3d/adapters/trellis2.py`, `triposr.py` | TRELLIS.2 INT8 ComfyUI és TripoSR lokális CLI adapter. |

Architektúra (`docs/architecture.md`):

- `stack3d/platform`: katalógus, workflow-tervező, verziózott projektállapot, atomikus JSON-checkpointok, projekt- és számítási lockok, háttér-worker. A CLI és az MCP ugyanezt a réteget használja.
- `stack3d/server.py` → `orchestrator.py` (generikus állapotgép: `draft → ready → processing → review → complete/revise`, budget/progress stop), `providers.py`, `blender.py`, `godot.py`.
- Munkaútvonal: brief (leírás, típus, kritériumok, referenciák, technikai limitek) → jóváhagyás → provider-generálás GLB-be → Blender feldolgozás (import, LOD, preview, export) → review → javítás → export.
- `blender.py` izolált processzben dolgozik, timeout `600` s, repair esetén legalább `1200` s. `godot.py` import-ellenőrzés timeoutja `120` s.
- Blokkoló provider nem hoz létre kitalált verziót; kézi jóváhagyás és review szükséges.

## 2. Modell- és stílusvezérlés

- Generikus MCP belépők (`server.py`): `create_asset(description, kind, criteria, references, threshold, technical_limits, max_versions, lod_ratios, vram_gb, target_triangles)`, `approve_asset`, `asset_status`, `eligible_providers`, `generate_version(job, source, provider, notes, merge_distance, source_origin, source_license)`, `repair_asset_version`, `submit_review`, `get_preview`, `get_reference`, `verify_godot_import`, `recover_interrupted`.
- Platform belépők (`platform/api.py`): `get_capabilities`, `check_environment`, `list_components`, `get_guidance`, `plan_workflow`, `create_project`, `approve_project`, `get_status`, `run_next_step`, `review_step`, `score_candidate`, `revisit_part`, `export_project`, `compare_components`, `set_default_component`, `rollback_component`.
- Bemenetek: szöveges `description`/prompt, `kind` (`prop`, `environment`, `character`, `building`), referencia-képek, `seed`, technikai limitek (`target_triangles`, LOD arányok, VRAM), `provider`/`source` választás. A Stack3D-nek nincs külön natív „style preset” mezője: a stílus promptban, a brief `notes`/`inputs` mezőiben és technikai limitekben fejeződik ki.
- A projekt saját brief-szerződése (`tools/generate_3dstack_staging.py` → `tools/stack3d_local_provider.py`): `schema: 1`, `description`, `kind`, `stage`, `references`, `source`, `notes`, `inputs{preset, category, asset_id, seed, prompt, negative_prompt, target_sprite, stack_commit, max_faces, target_height, max_texture}`. Ez a Stack3D `run_local` provider-szerződésével fut (`--brief`/`--output`).
- TRELLIS.2 adapter (`adapters/trellis2.py`): 1 elülső referenciakép, `512`/`1024` profil, `target_triangles` `100..200000` vagy `0`, explicit vagy random seed, ComfyUI startup limit `180` s, HTTP timeout `15` s, inference timeout alapból `1650` s, OOM esetén 512 fallback a kódban.
- TripoSR adapter: 1 referenciakép, lokális súlyok, vertex-color GLB (nincs texture bake).
- Kimeneti formátumok: provider → GLB; Blender feldolgozás → `.blend`, GLB, preview képek; a játék importere GLB/glTF/OBJ-t fogad, FBX-et világos hibával elutasít. A runtime asset nem GLB, hanem a játék saját szoftver-rendererének `sbd-mesh-v1` JSON mesh + PNG textúra (`assets/models/`).
- Determinság: a TRELLIS.2 KSampler seedje az explicit seedből és stage-eltolásból számolódik; a mi providerünknél a `seed` + `prompt` + `preset` + `asset_id` + `stack_commit` együtt determinisztikus GLB-t és PNG-textúrát ad. A manifest `timestamp` alapból UTC most; `SOURCE_DATE_EPOCH` vagy `--timestamp` megadásával az egész manifest is reprodukálható. Az importer kimenete nem tartalmaz időbélyeget; azonos bemenet azonos bájtokat ad.

## 3. Erőforrás-, idő- és hibatűrési tények

- Dokumentált GPU-út (`baseline/README.md` összefoglalója): NVIDIA GPU, RTX 4080 Laptop 12 GiB VRAM, 64 GB RAM, legalább 100 GB szabad hely; Pinoké TRELLIS RTX 40 sorozathoz. A súlyok nincsenek a repóban, a licencek komponensenként eltérnek (FLUX.2 Klein Base 9B non-commercial).
- Timeoutok: TRELLIS.2 `1650` s, ComfyUI indulás `180` s, HTTP `15` s, Blender `600` s, Blender repair `>=1200` s, Godot `120` s, `providers.run_local` alap `1800` s, worker/project lock `14400` s; a WTiVo javítási út `180` s után fallbackel.
- Cache/állapot: atomikus JSON írás és per-processz lock; a projekt- és worker-lockok sorosítják a módosítást; a job-ok `workspace/jobs/<uuid>/vNNN/` alatt verziózódnak; a runtime oldalon `asset_registry` `_MESH_CACHE` → `models._MODEL_CACHE` → preview cache lánc van, az import sha256-ot ellenőriz.
- Korlátok: nincs általános automatikus PBR bake, kollízió- vagy rig-/animáció-szintézis; a statikus LOD-ok külön fájlok, skinned LOD szándékosan kimarad; a provider parancs trusted code, nem sandbox; a Blender/Godot/TRELLIS súlyok és a GPU-backend kézi telepítést igényelnek.

## 4. Mi hiányzik ezen a gépen (kézi lépések)

1. Nincs NVIDIA GPU / `nvidia-smi` és nincs `torch`; a valódi TRELLIS.2/TripoSR GPU-inferencia nem futtatható.
2. Hiányoznak a Stack3D Python-függőségei: `filelock`, `mcp`, `jsonschema`, `win32file`/`pywin32`; a `stack3d.adapters`/MCP szerver importja elhasal, a `providers.configured()` viszont stdlib-only módon működik.
3. Nincsenek letöltve a modell-súlyok és nincs `stack3d-install.json`, Blender és Godot. A `launch.py` generálása/telepítése (`install.py`) kézi lépés.
4. Ezért a próbagenerálás a **projekt lokális, determinisztikus procedurális fallback providerével** (`tools/stack3d_local_provider.py`, id `proc-pixel-bg-local`) készül, a Stack3D provider-szerződésén keresztül. **Nem TRELLIS.2 és nem TripoSR.** Ezt minden staging `manifest.json` `generator`/`provider` mezője és a dokumentáció is jelzi.
5. Valódi GPU-generálásnál kézi lépés a referencia-kép elkészítése, a Stack3D `install.py --native` telepítés, `launch.py doctor`/`self-test`, a brief jóváhagyása és a review; a generált GLB ezután ugyanazzal a `tools/import_3dstack.py normalize` lépéssel importálható.

## 5. Elkészült projekt-integráció

- `assets_raw/3dstack/style_profiles.json`: közös `pixel_dungeon_bg_earthy_v1` stílus, anyagok, limitek, 10 kategória.
- `tools/generate_3dstack_staging.py`: staging generátor, `--force` nélkül tiltja a felülírást, `manifest.json`-t ír.
- `tools/import_3dstack.py`: GLB/glTF/OBJ → normalizált `assets/models/<category>/<asset_id>.json` + textúra + `index.json`; `--force` védelem, poligonszám- és textúrakapu, validáció.
- `assets/models/registry.json`: sprite → `asset_id` bindek (`item_3dstack_oathblade → iron_oathblade`, `item_3dstack_antler_helm → antler_guard_helm`, `item_antler_guard_helm → antler_guard_helm`, `creature_3dstack_bog_ooze → bog_ooze`). Az új `antler_guard_helm` sisak bekerült az `ARMORS` táblába (`helm` slot, `item_antler_guard_helm` sprite), így a 5×6/5×30 rácsban, a 7 slotos drag-and-dropban és a viselt sisak overlayben is működik; a meglévő `WEAPONS` tábla (63 fegyver) változatlan, a próba kard a `item_3dstack_oathblade` aliasan érhető el. A `goo` sprite szándékosan a meglévő részletes procedurális modelljét használja (a legacy parts- és face-szám tesztek miatt); a `bog_ooze` asset ugyanazzal a talp-anchorral (`z = 0`) készül, így a Goo víz feletti clearance-szabálya változatlan.
- `game/render3d/asset_registry.py` + `models.py`: `build_model`/`has_model` asset-feloldás, validáció (`yaw=0`, talp `z=0`), hiba esetén csendes fallback a meglévő builderre; override továbbra is a procedurális/asset mesh fölött érvényesül.
- `tools/import_3dstack.py` runtime JSON-jában nincs időbélyeg; a manifest provenance (seed, prompt, preset, stack commit, timestamp, forrás-hash-ek) a staging mappában marad.
