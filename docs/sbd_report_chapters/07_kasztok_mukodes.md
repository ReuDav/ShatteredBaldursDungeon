### 2.7 Kasztok, képességek, fejlődés, 3D modellek, szerkesztő és mentés

#### 2.7.1 A 4 alapkaszt

A kasztok a `game/data/classes.py`-ban adatként élnek (`HERO_CLASSES`, `CLASS_ORDER = ("harcos", "koborlo", "varazslo", "zsivany")`, `DEFAULT_CLASS = "harcos"`). A kaszt a statokat, HP-t, THAC0-t, kezdő fegyvert/páncélt/pajzsot/sisakot, kezdőtárgyakat, képességeket és a 3D sziluettet adja. A szabálymotor (THAC0, AC, kritikusok, mentések) közös.

{{GEN:class_tables}}

- A kasztválasztó menüben **pontosan a 4 alapkaszt** jelenik meg; a Gladiátor és a Kensai a `SUBCLASSES` táblában van, és csak a Tengu-maszkból érhető el (a `SUBCLASS_KEYS` és a `tests/test_subclasses_mask.py` ellenőrzi).
- Kezdő felszerelés és italok kasztonként a fenti táblázatban; a `STARTER_INVENTORY` és `STARTER_WEAPONS` az `items.py`-ban van.

#### 2.7.2 Kasztképességek (`ABILITIES`)

{{GEN:ability_table}}

A képességek a `game/data/abilities.py`-ban adatként (`Ability` dataclass) és a `combat_engine.py`-ban végrehajtásra kerülnek. A kasztonkénti képességek:

- **Harcos:** Erőteljes csapás (2d8+2 + 2×STR, garantált kritikus), Pajzslökés (1d6+2 + STR, 1,2 mp kábítás, 6 mp −2 AC), Csatakiáltás (+2 támadás/sebzés, −1 AC 12 mp).
- **Kóborló:** Célzott lövés (2d6+2 + ÜGY távoli lövedék), Csapda (1 mp után 1d4+2,5 mp gyökér), Vadászjel (+3 AC a célpontnak, +4 sebzés találatonként 15 mp-ig).
- **Varázsló:** Varázslövedék (2d6+2 + 2×INT, sosem téveszt), Fagyhullám (2d6+2 + INT hideg AoE, lassulás + gyökér), Láncvillám (2d6+2 + INT, 3 célpont, ÜGY-mentés fél sebzés).
- **Zsivány:** Orvtámadás (3d6 + ÜGY, garantált kritikus + vérzés), Füstbomba (3,2 csempe vakság + megszakítás, saját −2 AC), Árnyéklépés (max. 6 csempe irányított helyváltoztatás fallal szemben megállva).

A képességek végrehajtása és a `game/data/abilities.py` forrása:

{{LINES:game/data/abilities.py:1:200}}

{{GREP:game/core/combat_engine.py:def use_ability|def _ability|ABILITY|abilities\.get|power_strike|shield_bash|battle_cry|aimed_shot|snare_trap|hunters_mark|arcane_missile|frost_nova|chain_lightning|backstab|smoke_bomb|shadow_step}}

#### 2.7.3 XP, szintlépés és ölés-számláló

- **XP-táblázat:** `MAX_LEVEL = 30`; `LEVEL_XP_PER_LEVEL = tuple(5 + level * 5 for level in range(1, MAX_LEVEL))` → lépésenként 10, 15, 20, …, 150 XP; `LEVEL_XP` a kumulált küszöbök. A teljes táblázat:

{{GEN:xp_table}}

- **Level-up:** `hero.py` (`Player.level_up`/`gain_xp`) kezeli a HP-növekedést, THAC0-t, képesség-pontokat; a `tests/test_xp_kills_star.py` ellenőrzi a táblázatot, az ölés-számlálót és a csillageffektet.
- **Ölés-számláló:** minden legyőzött ellenségnél +1; a HUD-on és a mentésben is megjelenik.
- **Szintlépési effekt:** 5 ágú sárga csillag, 2 mp.

Forrásrészletek:

{{GREP:game/core/player.py:def gain_xp|def add_xp|level_up|LEVEL_XP|MAX_LEVEL|kills|kill_count|proficiency_points|PROFICIENCY_LEVEL_STEPS}}
{{GREP:game/core/combat_engine.py:kills|kill_count|level_up|star|LEVEL_UP|add_xp|gain_xp}}
{{GREP:game/ui/hud.py:star|STAR|level_up|kills|Kills|ölés}}

#### 2.7.4 Gladiátor alkaszt (Tengu-maszk → Harcos)

A `game/core/gladiator.py` teljes implementációja:

- `COMBO_STEP = 3`, `COMBO_TIMEOUT = 7.5` (7,5 mp-es kombó-ablak).
- `COMBO_DEFS` — 7 kombó, az `1..7` shortcut gombok/slotok sorrendjében: `cleave` (Hasítás), `clobber` (Súlyos ütés), `slam` (Földre sújtás), `parry` (Hárítás), `shockwave` (Lökéshullám), `crush` (Zúzás), `execution` (Kivégzés).
- `unlocked_combos(stacks) = clamp(stacks // 3, 0, 7)`; minden 3 sikeres találat új kombót nyit; a kombó használata nullázza a számlálót (`reset_combo`), és 0,45 mp támadási cooldownnal jár.
- A számláló a HUD-on `..X` alakban látszik; minden találat frissíti a 7,5 mp-es ablakot (`register_combo_hit`), lejáratkor a `combo_timer` nullázza a stacket (`player.py` `update`).

A `gladiator.py` teljes forrása a III. kötetben; a `perform_combo` és a kombók listája:

{{CLASS:game/core/gladiator.py:COMBO_DEFS}}
{{METHOD:game/core/gladiator.py:perform_combo}}
{{GREP:game/ui/hud.py:\.\.|combo|COMBO|shortcut|1.*7|gladiator}}

#### 2.7.5 Kensai alkaszt (Tengu-maszk → Harcos)

- **Páncél-/sisaktiltás:** a Kensai nem viselhet páncélt és sisakot; az AC a páncél nélküli értékre (`AC = 0` a páncél-hozzájárulásban) áll be, az inventory-ban piros `X` és figyelmeztetés jelzi, ha páncélt/sisakot próbálnak felvenni. A kódbeli ellenőrzés a `player.py`-ban: `if self.is_kensai ...` a páncél-felvevő ágban, a `save_txt.py` a betöltéskor is kényszeríti a Kensai páncélmentességét.
- **Járatossági pontok:** `2` pont a maszktól + `1` pont a `10.`, `15.`, `20.`, `25.` és `30.` szinten (`PROFICIENCY_LEVEL_STEPS = (10, 15, 20, 25, 30)`); a pont elköltése kötelező, felugró ablakkal (`proficiency_pending`), a rangnevek `Kezdő` .. `Nagymester` (`PROFICIENCY_RANKS`, `PROFICIENCY_MAX = 5`).
- **Fegyver-kategóriák járatossága:** `PROFICIENCY_CATEGORIES` / `PROFICIENCY_NAMES`, a bónusz képlete a `items.py`-ban (`proficiency_bonus`): `pct = min(30, level * 5 + (5 if level >= PROFICIENCY_MAX else 0))` plusz további bónusz a max szinten.
- **Kai képesség:** 10 mp aktív, 75 mp cooldown; a `combat_engine.py` a Kai alatt a fegyversebzést a **felső sebzéshatárra** állítja, vörös izzást és vörös `KAI!!!` feliratot jelenít meg; a HUD-on kis pixeles ikon és az aktív idő sávja látszik. A `tests/test_new_systems.py` / `tests/test_classes_menu.py` / `helper/weapon_tilt_capture.py` (`_kai_sheet`) tartalmazza a kapcsolódó ellenőrzéseket.

Forrásrészletek:

{{GREP:game/core/player.py:is_kensai|proficiency|PROFICIENCY|kensai|kai\b|KAI}}
{{GREP:game/core/combat_engine.py:kai_|Kai\b|KAI|kai_active|proficiency|percent_bonus|damage_bonus}}
{{GREP:game/data/items.py:PROFICIENCY_RANKS|PROFICIENCY_CATEGORIES|PROFICIENCY_NAMES|def proficiency_|pct = min\(30}}

#### 2.7.6 Tengu-maszk viselkedése

A megőrzött követelmény szerint: min. 150 lapos, nem pajzsszerű, jól látható fekete `T` vonal/kivágás; Tengu halálakor fixen esik; nem jelenik meg a hősön; hátizsákból használható; használatakor végleges Gladiátor/Kensai választás; füst-effekttel eltűnik; azonnal frissül az inventory, a bal oldali kiírás és a mentésfájl.

A maszkhoz tartozó kódrészletek:

{{GREP:game/data/items.py:tengus_mask|Tengu|mask}}
{{GREP:game/core/combat_engine.py:tengus_mask|Tengu-maszk|subclass_choice|choose_subclass|smoke|füst}}
{{GREP:game/core/save_txt.py:subclass|gladiator|kensai|tengus_mask}}
{{GREP:game/ui/hud.py:mask|Gladiátor|Kensai|subclass}}

A maszk tárgy definíciója és használati logikája a `game/data/items.py`-ban, illetve a `game/core/player.py` / `game/game.py` használatkezelő ágában található; a teljes forrás a III. kötetben olvasható.

#### 2.7.7 Mentés és betöltés (`.txt` slotok)

- **Fájlok:** `<játék mappa>/saves/slotN.sav` (N = 1, 2, 3), titkosítva (slot-kulcs) és HMAC-tel aláírva; a fejléc emberi olvasásra szánt magyar mezőket tartalmaz (`VERSION`, `SAVED_AT`, `SEED`, `DUNGEON_LEVEL`, `ZONE_NAME`, `CLASS`, `NAME`, `LEVEL`, `XP`, `HP`, `MAX_HP`, `THAC0`, `BASE_AC`, `POS_X/Y/Z`, `STR..CHA`, `ACTIVE_EFFECTS`, `WEAPONS`, `WEAPON_UPGRADES`, `EQUIPPED_WEAPON`, `EQUIPPED_ARMOR`, `EQUIPPED_SHIELD`, `ITEM=...|QTY=N`, `FLOOR_STATE` sorok).
- **Perzisztens szintek:** `FLOOR_STATE` sorok megőrzik a megölt ellenségeket, élő szörnyek HP-ját és pozícióját, kinyitott ládákat, átkutatott kupacokat, kiürült földi lootot, kioldott csapdákat, kinyitott ajtókat és a tetemeket.
- **Tiltások és hibakezelés:** 0 HP-n a mentés minden úton elutasított; sérült vagy módosított fájlt a rendszer töröl, és érthető magyar `SaveError`-t ad; a `tests/test_save_txt.py` izolálja a fejlesztői `settings.json`-t (`DOTEYE_SETTINGS_DIR` / `DOTEYE_SAVE_DIR`).
- **Beállítások és billentyűk:** `settings.json` a játék mellett (`game/paths.py`), átállítható billentyűkiosztás (`game/core/keybinds.py`), a Space szünet alapértelmezett és átkölthető.

A `save_txt.py` és a `paths.py`, `keybinds.py` forrásrészletei:

{{GREP:game/core/save_txt.py:^def |^class |VERSION|SAVED_AT|FLOOR_STATE|WEAPON_UPGRADES|ITEM=|HMAC|hmac|slot|SaveError|tengus|subclass|proficiency}}
{{METHOD:game/core/save_txt.py:save_game}}
{{METHOD:game/core/save_txt.py:serialize_game}}
{{METHOD:game/core/save_txt.py:apply_save}}
{{GREP:game/paths.py:def |DOTEYE_|settings|saves}}
{{GREP:game/core/keybinds.py:^def |^class |pause|DEFAULT|rebind|duplicate}}

#### 2.7.8 3D modellek, override-rendszer és szerkesztő

- **Szoftveres 3D pipeline:** `game/render3d/geometry.py` (`Mesh`, `Face`, box, gömb, henger, kúp, oktéder, gyűrű), `camera.py` (perspektív kamera, követő/szabad mód, dőlésszög 20–70°, zoom 1,55–23 csempe), `renderer3d.py` (mélység-rendezés, dinamikus fények, árnyékok, köd), `models.py` (`_BUILDERS` szótár: név → mesh-gyártó függvény), `preview.py` (élő 3D tárgy-előnézet a tooltipen), `overrides.py` (modell-override-ok betöltése/mentése), `enemy_lod.py` (ellenség-részletességi szintek).
- **Modellek:** kasztok, szörnyek, főnökök (Goo, Tengu, DM-300, Törp Király, Yog-Dzewa szem + 4 ököl), tárgyak (`item_*` mesh-ek), csapdák (`trap_models.py`), sisak (`horned_helmet_model.py`), Succubus (`succubus_model.py`).
- **Override kompatibilitás:** a `game/render3d/overrides.py` kezeli a felhasználói/fejlesztői modell-felülírásokat; a `tests/test_overrides.py` ellenőrzi a kompatibilitást. A `helper/model_editor.py` a `ShatteredModelEditor.exe` forrása: interaktív 3D modell-szerkesztő (forgatás, vetítés, csúcsok/lapok szerkesztése, mentés), a `helper/build_exe.py` PyInstallerrel építi a hat futtatható fájlt (`ShatteredBaldursDungeon`, `ShatteredModelEditor`, `ShatteredFloorViewer`, `ShatteredItemViewer`, `ShatteredEntityViewer`, `icon_viewer`).

Forrásrészletek:

{{GREP:game/render3d/overrides.py:^def |^class |override|json|save|load|model}}
{{GREP:game/render3d/models.py:_BUILDERS|def register|override|def build|def item_mesh|def mesh}}
{{GREP:helper/build_exe.py:BUILD_TARGETS|def build|target|pyinstaller|onefile|exe}}
{{GREP:helper/model_editor.py:^class |^def |save|override|export|json}}

A `game/render3d/overrides.py` teljes forrása:

{{LINES:game/render3d/overrides.py:1:300}}

#### 2.7.9 Tesztkatalógus és ellenőrzés

{{GEN:test_catalog}}
