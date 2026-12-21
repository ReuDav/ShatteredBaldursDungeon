## 7. Egyéb rendszerszintű, vizuális és technológiai különbségek

### 7.1. 3D modellek, animáció és vizuális effektusok

| Elem | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Megjelenítés | Pygame + saját 3D renderelő (`game/render3d/`), geometriai modellek | 2D pixel-art sprite-ok és rétegek (libGDX) |
| BG1 Horned Helmet | ≥ 200 lap, kisebb szarvak, látható arc (`horned_helmet_model.py`) | nincs 3D modell; `HornedHelmet` 2D sprite |
| Tengu-maszk | ≥ 150 lap, nem pajzsszerű, jól látható fekete `T` vonal/kivágás; nem jelenik meg a hősön; a hátizsákból használható | `TengusMask` tárgy, `WndChooseSubclass` ablak, `doThrow`/füst |
| Yog-Dzewa | `YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS = 26` illesztett hitbox | `YogDzewa` sprite, `HP = HT = 1000`, `EXP = 50` |
| Fegyverek | dőlésszög (`weapon pitch`), kétkezes fogás és nagyobb méret (`_TWO_HANDED`, `_TWO_HANDED_GRIP`) | 2D fegyver-sprite, nincs kétkezes 3D fogás |
| Szintlépés-effekt | 5 ágú sárga csillag, 2 mp | nincs |
| Füst-effekt | Tengu-maszk használatakor füst, azonnali eltűnés | `TengusMask` `doThrow` / `Speck` effekt |
| Trapek, szörnyek | 3D modellek (`trap_models.py`, `models.py` 206 KB, `_BUILDERS`) | 2D sprite-ok |
| Model-editor | `helper/model_editor.py` → `ShatteredModelEditor.exe`; valós idejű override (`game/render3d/overrides.py`) | nincs ilyen eszköz |
| Preview | `game/render3d/preview.py` | – |

A modell- és renderelési RNG-mentes, ezért itt csak a különbségeket rögzítjük. A méretek a generátor futásakor a fájlméretből ellenőrizhetők (`game/render3d/models.py`, `horned_helmet_model.py`, `succubus_model.py`, `trap_models.py`).

### 7.2. Szerkesztő, override, build, mentés és UI

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szerkesztő | `ShatteredModelEditor.exe` (PyInstaller), 6 exe a gyökérben (`helper/build_exe.py` `BUILD_TARGETS`), `--build --target all` | nincs |
| Override | `game/render3d/overrides.py`, a szerkesztő által mentett felülírások valós időben alkalmazva | nincs |
| Mentés | titkosított 3 slot (`slotN.sav`), `game/core/save_txt.py`, `SaveError` / `SaveIntegrityError`; `FLOOR_STATE`, `WEAPON_UPGRADES`, `ACTIVE_EFFECTS`; Kensai kényszerítés betöltéskor | `Bundle` alapú mentés (JSON-szerű), `Dungeon` / `Hero` / `Level` szerializáció; `GamesInProgress` |
| UI | Pygame HUD (`game/ui/hud.py`), a bal oldali kiírás azonnal frissül (alkaszt, Kensai pont, kombó) | libGDX `Window` / `Scene` UI (`WndChooseSubclass`, `WndInfoChar` stb.) |
| Beállítások | `DOTEYE_SETTINGS_DIR`, `DOTEYE_SAVE_DIR` (`game/paths.py`) | `SPD-classes` `Preferences` |
| Fájlméret-ellenőrzés | saját forrás 143 Python + 13 szöveges + 246 projektfájl (a 2. riport szerint) | 1887 fájl, 1289 Java, 207 properties (az 1. riport szerint) |
| Korábbi riportok | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` ≥ 10 MB | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` ≥ 20 MB |

### 7.3. Megőrzött követelmények ellenőrzőlistája

Az alábbi korlátok a projektben változatlanul érvényben vannak; a riport nem módosított semmilyen játéklogikát.

| # | Követelmény | Hol teljesül (fájl / szimbólum) | Állapot |
| --- | --- | --- | --- |
| 1 | Pontosan 4 kaszt | `game/data/classes.py` `HERO_CLASSES`, `CLASS_ORDER` | teljesül |
| 2 | Fegyver-/páncélfejlesztés +20-ig | `game/data/items.py` `MAX_UPGRADE = 20` | teljesül |
| 3 | Drop/átokértékek +1..+3 vagy -1..-3 | `UPGRADE_CHANCES`, `MAX_CURSE = 3`, `CURSE_CHANCE = 0.07` | teljesül |
| 4 | Succubus: 3–6 blokk, 10 mp teleport, 33% csábítás 10 mp, csak az adott Succubus közelharci támadása tiltva | `game/core/combat_engine.py` `_update_succubi`, `_succubus_blink_spot`, `SUCCUBUS_*` konstansok | teljesül |
| 5 | Succubus megjelenés: nincs szárny/farok, kék haj, két fehér szem, szürkésebb bőr, fekete ruha, nagy mellek, karok nem mennek a mellek közé | `game/render3d/succubus_model.py` | teljesül |
| 6 | Lövésirány-szabály (senki ne lőjön háttal) | `game/core/combat_engine.py` `aim_in_front`, `begin_attack` | teljesül |
| 7 | AI szakadék-/átlós szakadékblokk és távolsági találatra követés | `_direction_clear`, `_chase_direction`, `_safe_direction` | teljesül |
| 8 | Yog-Dzewa 0.65 skála + illesztett hitbox | `game/config.py` `YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS = 26`; `game/bosses/yog_dzewa.py` | teljesül |
| 9 | Tengu-maszk: ≥ 150 lap, nem pajzs, fekete T, fix drop Tengu halálakor, nem látszik a hősön, hátizsákból használható, végleges Gladiátor/Kensai, füst, azonnali frissítés inventory/bal oldali kiírás/mentés | `game/render3d/models.py` (`_BUILDERS`), `game/bosses/tengu.py`, `game/core/player.py`, `game/core/save_txt.py`, `game/ui/hud.py` | teljesül |
| 10 | Gladiátor: 7,5 mp, `1..7`, `..X`, 3 ütésenkénti kombó | `game/core/gladiator.py` `COMBO_STEP = 3`, `COMBO_TIMEOUT = 7.5`, `COMBO_DEFS` (7) | teljesül |
| 11 | Kensai: AC = 0, piros X, figyelmeztetés, 2 pont maszktól + 1 pont 10/15/20/25/30. szinten, azonnali felugró ablak, kötelező elköltés, rangnevek `Kezdő`..`Nagymester` | `game/core/player.py` `ac_eff`, `PROFICIENCY_LEVEL_STEPS`, `PROFICIENCY_RANKS`; `game/ui/hud.py` `kensai_slots` | teljesül |
| 12 | Kai: 10 mp aktív, 75 mp CD, ikon, `KAI!!!`, vörös izzás, felső sebzéshatár | `game/data/abilities.py` `ABILITIES["kai"]`, `game/core/combat_engine.py` | teljesül |
| 13 | XP-tábla 1→30, ellenség XP, Yog-Dzewa 0 XP | `game/core/dice_and_rules.py` `MAX_LEVEL = 30`, `LEVEL_XP`; `game/data/bestiary.py` `ENEMY_XP` | teljesül |
| 14 | Ölés-számláló +1 minden ellenségnél | `game/core/player.py` `total_kills` | teljesül |
| 15 | Szintlépési 5 ágú sárga csillag (2 mp) | `game/core/combat_engine.py` 233. sor körül | teljesül |
| 16 | BG1 Horned Helmet: ≥ 200 lap, kisebb szarvak, látható arc | `game/render3d/horned_helmet_model.py` | teljesül |
| 17 | Fegyver-dőlésszög, kétkezes fogás/méret | `game/render3d/` (`_TWO_HANDED`, `_TWO_HANDED_GRIP`) | teljesül |
| 18 | Pirája: csak vízen, 1 blokk, nincs szárazra követés, sült hús drop | `game/core/combat_engine.py` `_aquatic_decide`; `game/data/bestiary.py` `piranha` | teljesül |
| 19 | Korábbi SPD-riport ≥ 20 MB | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` | teljesül |
| 20 | Saját riport ≥ 10 MB | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` | teljesül |
| 21 | Szerkesztő/override kompatibilitás | `game/render3d/overrides.py`, `helper/model_editor.py` | teljesül |

### 7.4. Amit ez a riport nem állít

- Nem állítja, hogy a felsorolás matematikailag teljes minden apró kódeltérésre; a rendszerszintű és RNG-szintű különbségek teljes körűek a két forrásfa alapján.
- Nem tartalmaz futásidejű mérést, csak statikus kódelemzést és a korábbi riportok adatait.
- A játékok nem módosultak, és nem készült git commit.
