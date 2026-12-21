### 2.8 A megőrzött játékbeli követelmények és állapotuk

Ez a fejezet a feladatban rögzített, megőrzendő szabályokat rendszerezi, és megadja a hozzájuk tartozó forráshelyeket és teszteket. A riport nem módosítja a játék szabályait; a „forrás” oszlop a tényleges kódból származó hivatkozás.

| Követelmény | Forrás / hol valósul meg | Kapcsolódó teszt |
| --- | --- | --- |
| Pontosan 4 kaszt | `game/data/classes.py` (`CLASS_ORDER`, `HERO_CLASSES`); a `SUBCLASSES` nem jelenik meg a választóban | `tests/test_classes_menu.py`, `tests/test_subclasses_mask.py` |
| Fegyver-/páncélfejlesztés +20-ig | `game/data/items.py` (`MAX_UPGRADE = 20`, `UPGRADE_CHANCES`, `with_upgrade`); `game/core/player.py` | `tests/test_final_polish.py`, `tests/test_upgrade_scroll.py` |
| Drop/átok +1..+3, −1..−3 | `game/data/items.py` (`UPGRADE_CHANCES`, `CURSE_CHANCE = 0.07`, `MAX_CURSE = 3`, `!curseN`); `tests/test_balance_update.py` | `tests/test_balance_update.py` |
| Succubus teleport 3–6 csempéről 10 mp-enként | `game/core/combat_engine.py` (`SUCCUBUS_BLINK_COOLDOWN = 10.0`, `_succubus_blink_spot`) | `tests/test_succubus_console.py` |
| Succubus 33% csábítás 10 mp, azon Succubus nem üthető közelharci fegyverrel | `combat_engine.py` (`SUCCUBUS_CHARM_CHANCE = 0.33`, `SUCCUBUS_CHARM_DURATION = 10.0`, `_charm_hero`, `charm_timer`); `status.py` `charm` | `tests/test_succubus_console.py` |
| Succubus megjelenés (nincs szárny/farok, kék haj, két fehér szem, szürkésebb bőr, fekete ruha, nagy mellek, karok nem mennek a mellek közé) | `game/render3d/succubus_model.py`; ellenőrző kép: `docs/succubus_voxel.png` | `tests/test_model_stage*.py`, kézi ellenőrzés |
| Lövésirány: senki ne lőjön háttal | `game/core/combat_engine.py`, `game/core/player.py`, `game/core/entities.py` (facing/aim) | `tests/test_shot_direction_ai_yog.py` |
| Ellenség-AI szakadék és átlós szakadékblokk | `game/core/combat_engine.py`, `game/core/pathfinding.py`, `game/core/world.py` | `tests/test_chasm_diamond_healing.py`, `tests/test_shot_direction_ai_yog.py` |
| Távolsági találat után követés | `game/core/combat_engine.py` (aggro/follow logika) | `tests/test_shot_direction_ai_yog.py` |
| Yog-Dzewa 0.65 skála, illesztett hitbox (26 px) | `game/config.py` (`YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS = 26`), `game/bosses/yog_dzewa.py`, `game/render3d/models.py` | `tests/test_shot_direction_ai_yog.py`, `tests/test_bosses.py` |
| Tengu-maszk (>=150 lap, nem pajzs, fekete T, fix drop Tengu halálakor, nem látszik a hősön, hátizsákból használható, végleges Gladiátor/Kensai, füst-effekt, azonnali frissítés inventory/bal oldali kiírás/mentés) | `game/data/items.py` (`tengus_mask`), `game/bosses/tengu.py`, `game/core/combat_engine.py`, `game/core/player.py`, `game/core/save_txt.py`, `game/ui/hud.py`, `game/render3d/*` | `tests/test_subclasses_mask.py`, `tests/test_final_polish.py` |
| Gladiátor 7,5 mp, `1..7`, `..X`, 3 ütésenként új kombó | `game/core/gladiator.py` (`COMBO_TIMEOUT = 7.5`, `COMBO_STEP = 3`, `COMBO_DEFS` 7 db), `game/core/player.py` (`register_combo_hit`, `reset_combo`) | `tests/test_new_systems.py`, `tests/test_final_polish.py` |
| Kensai páncél-/sisaktiltás (AC 0, piros X, figyelmeztetés) | `game/core/player.py`, `game/ui/hud.py`, `game/core/save_txt.py` | `tests/test_subclasses_mask.py`, `tests/test_shield_rules.py` |
| Kensai járatossági pontok: 2 a maszktól + 1 a 10/15/20/25/30. szinten, azonnali felugró ablak, kötelező elköltés, rangnevek Kezdő..Nagymester | `game/data/items.py` (`PROFICIENCY_LEVEL_STEPS = (10, 15, 20, 25, 30)`, `PROFICIENCY_RANKS`, `PROFICIENCY_MAX = 5`), `game/core/player.py`, `game/ui/hud.py` | `tests/test_subclasses_mask.py` |
| Kai: 10 mp aktív, 75 mp cooldown, kis pixeles ikon, vörös KAI!!!, 10 mp-es vörös fegyverizzás, fejlesztett fegyver felső sebzéshatára | `game/core/combat_engine.py` (Kai sebzésszámítás és `KAI!!!`), `game/ui/hud.py`, `game/render3d/models.py`/`melee_detail.py` | `tests/test_new_systems.py`, `helper/weapon_tilt_capture.py` (`_kai_sheet`) |
| XP-táblázatok 1 → 30. szint, ellenség XP-k, Yog-Dzewa 0 XP | `game/core/dice_and_rules.py` (`MAX_LEVEL = 30`, `LEVEL_XP_PER_LEVEL`, `LEVEL_XP`), `game/data/bestiary.py` (`ENEMY_XP`) | `tests/test_xp_kills_star.py`, `tests/test_rules.py` |
| Ölés-számláló +1 minden ellenségnél | `game/core/combat_engine.py`, `game/core/player.py`, `game/ui/hud.py` | `tests/test_xp_kills_star.py` |
| Szintlépési 5 ágú sárga csillageffekt (2 mp) | `game/core/combat_engine.py`, `game/ui/hud.py`, `game/render3d/*` | `tests/test_xp_kills_star.py` |
| BG1 Horned Helmet (>= 200 lap, kisebb szarvak, látható arc) | `game/render3d/horned_helmet_model.py` | `tests/test_horned_helmet.py` |
| Fegyverek dőlésszöge | `game/render3d/melee_detail.py`, `game/render3d/models.py`, `game/core/visual`-logika | `tests/test_weapon_grip_tilt.py` |
| Kétkezes fegyverek kétkezes fogása / nagyobb mérete | `game/data/items.py` (`_TWO_HANDED`, `_TWO_HANDED_GRIP`), `game/render3d/*`, `game/core/player.py` (pajzs pihen) | `tests/test_weapon_grip_tilt.py`, `tests/test_shield_rules.py` |
| Pirája: csak vizes blokkon, 1 blokk táv, nincs szárazra követés, sült hús drop | `game/data/bestiary.py` (`piranha`, `traits=("beast","aquatic")`, `loot=("meat",)`), `game/core/combat_engine.py` | `tests/test_piranha_water.py` |
| Szerkesztő/override kompatibilitás | `game/render3d/overrides.py`, `helper/model_editor.py`, `helper/build_exe.py`, `tests/test_overrides.py` | `tests/test_overrides.py`, `tests/test_model_stage*.py` |
| Mentés/betöltés és beállítás-izoláció | `game/core/save_txt.py`, `game/paths.py`, `game/core/keybinds.py` | `tests/test_save_txt.py`, `tests/test_final_polish.py` |

A táblázatban szereplő források részletes tartalma a III. kötetben (teljes forrás) és a IV/A–D függelékekben (RNG, számok, hash-ek, hívásgráf) ellenőrizhető.

#### 2.8.1 Megjegyzések az eltérésekről és a nyitott pontokról

- A `README.md` több helyen a játék korábbi egyensúlyi állapotát írja le (pl. a régi XP-küszöblista, a magas növényzet 30%-os értéke, a képesség-leírások egy része). A riport a **tényleges kódot** tekinti mérvadónak; a kódban a `dice_and_rules.py` Pixel Dungeon stílusú `5 + L*5` XP-lépést használ 30. szintig, és a numerikus audit a tényleges értékeket mutatja.
- Ahol egy követelmény a kódban részben vagy másképp valósul meg (pl. a magas növény rejtőzködési százaléka), a 2.3.4 és a 2.6.4 fejezet jelzi. Az ilyen pontok további finomítása a projekt saját tesztjeivel (`python -m unittest discover -s tests -t .`) ellenőrizhető.
- A 3D megjelenítés és az override-ok a `helper/*_capture.py` scriptekkel képernyőképekkel is ellenőrizhetők; ezek a `docs/` ellenőrző mappáiba írnak.
