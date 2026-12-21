## I. kötet — Bevezetés, módszertan és projekt-áttekintés

### 1.1 A riport tárgya

Ez a riport a **Shattered Baldurs' Dungeon** (`https://github.com/ReuDav/ShatteredBaldursDungeon`) nevű, Pygame-alapú, valódi 3D akció-RPG / dungeon crawler projekt **teljes saját forráskódját** dokumentálja: a 26 szintes pályagenerátort, a valós idejű szünetelős (RTwP) harcrendszert, a D&D / AD&D 2e ihletésű kockadobásos szabályokat, a 4 kasztot és képességeiket, a Tengu-maszkból választható Gladiátor és Kensai alkasztokat, a Kai képességet, az ellenségeket és főnököket, a ládákat és lootot, a szakadékokat és az AI-t, a 3D modelleket és override-rendszert, a szerkesztőket és a `.txt` mentést.

A feldolgozás **statikus**: a generátor (`helper/generate_own_source_report.py`) beolvassa a projekt Python-fájljait, AST-ból kinyeri az osztályokat, függvényeket, konstansokat, importokat és hívásokat, beolvassa a tiszta adatmodulokat (`game/data/*`), a konfigurációs és dokumentációs fájlokat, valamint hash-eket számol. A játék nem lett lefuttatva, és a projekt forrásfájljaiban semmilyen módosítás nem történt.

### 1.2 Projekt-összesítés

{{GEN:inventory_summary}}

### 1.3 Python-modulok katalógusa

{{GEN:python_catalog}}

### 1.4 A projekt architektúrája

- **`main.py`** — belépési pont, CLI (`--seed`, `--smoke-test`).
- **`game/config.py`** — globális konfiguráció: `GAME_TITLE`, ablakméret (`WINDOW_W=1280`, `WINDOW_H=720`, `LOGICAL_*`, `VIEW_W`, `VIEW_H=552`, `HUD_H`), `FPS=60`, `TILE=32`, `YOG_MODEL_SCALE=0.65`, `YOG_HITBOX_RADIUS=26`, `DEFAULT_RULES` (THAC0/ascending mód, kritikus szorzó 2, nat20 auto-hit, nat1 auto-miss), `KEYS` alap billentyűk, `FONT_CANDIDATES`.
- **`game/paths.py`** — platformfüggetlen beállítások és `saves/` mappa a játék mellett; környezeti felülírások (`DOTEYE_SETTINGS_DIR`, `DOTEYE_SAVE_DIR`, lásd `tests/__init__.py` és `tests/test_save_txt.py`).
- **`game/game.py`** — főmenü → játék ciklus, input, szünet (Space), mentés, szintváltás, HUD-események.
- **`game/core/`** — üzleti logika (pygame-független): `dice_and_rules.py`, `status.py`, `entities.py`, `player.py`, `keybinds.py`, `pathfinding.py`, `save_txt.py`, `combat_engine.py`, `dungeon_generator.py`, `world.py`, `combat_log.py`, `dev_console.py`, `gladiator.py`.
- **`game/bosses/`** — `base.py`, `goo.py`, `tengu.py`, `dm300.py`, `dwarf_king.py`, `yog_dzewa.py`.
- **`game/data/`** — `classes.py`, `items.py`, `zones.py`, `bestiary.py`, `abilities.py`, `traps.py`.
- **`game/render3d/`** — szoftveres 3D pipeline: `geometry.py`, `models.py`, `renderer3d.py`, `camera.py`, `preview.py`, `overrides.py`, `enemy_lod.py`, kréta-/szerkezet-modellek (`creature_models.py`, `horned_helmet_model.py`, `succubus_model.py`, `yog`-modellek stb.), `trap_models.py`, `sprite_meshes.py`.
- **`game/ui/`** — `theme.py`, `main_menu.py`, `hud.py`, `minimap.py`, `portraits.py`, `renderer.py`.
- **`helper/`** — külön eszközök és nézők: `build_exe.py`, `model_editor.py`, `seed_map_viewer.py`, `icon_viewer.py`, `item_viewer.py`, `entity_viewer.py`, `floor_viewer_main.py`, a riportgenerátorok és képernyőkép-ellenőrző scriptek.
- **`tests/`** — 53 unittest fájl a szabályokra, harcra, pályákra, mentésre, kasztokra, override-okra és a megőrzött követelményekre.
- **`assets/`** — 4 portré, fegyver-ikonok, `assets/weapons/manifest.json`, zenei és hangeffekt-fájlok (mp3/ogg).
- **`docs/`** — riportok, képernyőképek, ellenőrző mappák.
- **Futtatható fájlok** a gyökérben: `ShatteredBaldursDungeon.exe`, `ShatteredModelEditor.exe`, `ShatteredFloorViewer.exe`, `ShatteredItemViewer.exe`, `ShatteredEntityViewer.exe`, `icon_viewer.exe`; a build a `helper/build_exe.py`-val történik.

### 1.5 Jelölések és a riport felépítése

- **II. kötet (tematikus fejezetek):** 2.1 Szintek; 2.2 Szobák; 2.3 Szakadékok és környezet; 2.4 Ládák, loot, tárgyak; 2.5 Ellenségek és spawnok; 2.6 Random események és esélyek; 2.7 Kasztok, képességek, fejlődés, 3D, szerkesztő, mentés; 2.8 A megőrzött követelmények és állapotuk.
- **III. kötet:** minden Python-fájl teljes AST-szerkezete és sorszámozott forráskódja, majd III.B a szöveges konfiguráció/dokumentáció/adatfájlok.
- **IV. függelékek:** IV/A RNG-audit; IV/B numerikus konstans- és egyensúly-audit; IV/C projektfájl-jegyzék SHA-256 hash-ekkel; IV/D import- és hívásgráf, tesztkatalógus, szöveges literálok.
- A forráshivatkozások a projekt gyökeréhez viszonyított útvonalak (`game/...`). A kódidézetekben a bal szélen sorszám áll (`123| ...`).
- Ahol a kódban valami hiányos, másképp viselkedik vagy továbbfejlesztés alatt áll, a fejezetek ezt külön jelzik. A dokumentált szándék és a tényleges kód eltérése esetén a kód a mérvadó; ahol eltérés van a `README.md`-vel, azt jelezzük.

### 1.6 Módszertani megjegyzések

- Az AST-elemzés minden osztályt, metódust, függvényt, argumentumot, alapértéket, visszatérési típust, dekorátort, docstringet és modulszintű konstansot kigyűjt.
- Az adattáblák (`HERO_CLASSES`, `SUBCLASSES`, `ABILITIES`, `WEAPONS`, `ARMORS`, `SHIELDS`, `CONSUMABLES`, `TEMPLATES`, `ENEMY_XP`, `RARE_VARIANTS`, `TRAP_TYPES`, `ZONES`, `BOSS_FLOORS`) közvetlenül a tiszta adatmodulokból (`game/data/*.py`) kerülnek kiírásra, így az esélyek, HP-k, sebzéskockák, XP-k és árak pontosan a futó játék adatait tükrözik.
- A véletlenhívások teljes listája a IV/A, a számoké a IV/B függelékben található; a 2.6 fejezet a rendszerezett összefoglalót adja.

---

## II. kötet — Tematikus fejezetek
