# Shattered Baldurs' Dungeon — Kensai 3 kategória, dekor-áthelyezés és hiányzó dekorok

**Dátum:** 2026-12-17
**Branch:** `feature/spd-boss-rooms-phases-and-decors`
**Git commit:** nem futott (minden módosítás a munkakönyvtárban van)

## 1. Fegyverek újrakategorizálása (Kensai Specál nélkül)

A `game/data/items.py` `PROFICIENCY_CATEGORIES` táblája 11 kategóriáról **3 kensai kategóriára** vált. Mind a 63 fegyver (35 közelharci, 9 nem dobható távoli, 19 dobófegyver) pontosan egy kategóriába tartozik:

| Kategória | Név | Kulcs | Fegyverek száma | Tartalom |
| --- | --- | --- | ---: | --- |
| Főfegyver | `Kensai Főfegyver` | `kensai_main` | 19 | könnyű / egykezes fegyverek: tőrök, rövid és hosszú pengék, egykezes csatabárd, lándzsa, buzogányok, vasököl, kőkesztyű, ostor |
| Nehéz | `Kensai Nehéz` | `kensai_heavy` | 16 | kétkezes / nehéz fegyverek: máguspálca, hosszúbot, fattyúkard, buzogány, hajnalcsillag, hosszúkard, csatabárd, láncos buzogány, rúnapenge, katana, pallos, nagykard, hadikalapács, alabárd, nagy csatabárd, háborús kasza |
| Távolsági | `Kensai Távolsági` | `kensai_ranged` | 28 | minden `ranged=True` fegyver: 3 számszeríj, 4 íj, parittya, szikra-pálca + mind a 19 `THROWN_WEAPONS` dobófegyver |

- A bónusz képlet változatlan: pontonként +5% találat / kritikus (THAC0 +1), 5. pont +10%, 2./4./5. pont +1 AC, max. 95% találati esély.
- Régi mentések: a `LEGACY_PROFICIENCY_KEYS` tábla a 11 régi kulcsot az új 3 kategóriába hajtja (pl. `dagger`, `short_sword`, `long_sword` → `kensai_main`; `two_handed_sword`, `blunt`, `axe` → `kensai_heavy`; `bow`, `thrown` → `kensai_ranged`), a szint a nagyobb érték marad. A `save_txt.py` `parse_save()` ezt használja, ismeretlen kulcs továbbra is figyelmeztetéssel kimarad.
- Az UI (`hud._draw_proficiency_menu`) és a pontkiosztás (`game._allocate_proficiency`) automatikusan a 3 kategóriát listázza.

## 2. Dekorok áthelyezése és a hiányzó dekorok a játékban

- **Új modul:** `game/render3d/decor_placement.py` — ide került át a dekor-elhelyezés teljes logikája (`place_boss_room_decor`, `place_sewer_barrels`, `place_region_decors`, `plan_floor_decor`, `occupied_tiles`, `BOSS_ROOM_DECOR_KEYS`, `REGION_DECOR_KEYS`). A `renderer3d.py` közvetlenül importálja és hívja a három `place_*` függvényt az `_append_arena_decor()` metódusából; külön renderer-burkolók nincsenek.
- **Áthelyezett pozíciók:**
  - `sewer_exit_v3` (5. szint) és `prison_exit_gate_v1` (10. szint): a levezető lépcső melletti szabad `FLOOR` csempére kerültek (a kijárat szélére), nem az aréna közepére a főnök mellé.
  - `yog_shrine_v2` (26. szint): az aréna északi részén, de a koponyaoszlopok és minden 8-szomszédjuk kihagyásával (a kamera elől takaró oszlop nem áll előtte).
- **Új elhelyezési szabályok:** minden dekor csak sima `FLOOR` csempére kerül; kihagyja a lépcsőket, a lépcsővel szomszédos csempéket (minden régiódekor és a csatorna-hordó), az ajtóval szomszédos csempéket, a csapdákat, ládákat, csontkupacokat, tárgyakat, trónt, talapzatokat, szobrokat, szőnyegeket, állatokat, fáklyákat, növényzetet, pilonokat, koponyaoszlopokat és a dobogót. A boss-termi dekorok csak statikus `StaticFace`-eket adnak; a régiódekorok és a csatorna-hordók szilárd padlódekorok, amelyek bekerülnek a `solid_props` listába, ezért blokkolják a mozgást és a látást.
- **A 7 hiányzó régiódekor bekötve** (`REGION_DECOR_KEYS`, `place_region_decors()`):

| Elem | Kiválasztott kulcs | Face | Hol jelenik meg |
| --- | --- | ---: | --- |
| Alkimiai katlan | `decor_alchemy_pot_v1` | 370 | laboratórium szoba (`level.special_rooms["laboratory"]`), max 2 |
| Csatornacső | `decor_sewer_pipe_v2` | 371 | csatorna (1–5. szint), fal mellett, max 2 |
| Barlangi cseppkő | `decor_stalagmite_v2` | 309 | barlang, max 3 |
| Bányakőzet ércerekkel | `decor_mine_boulder_v1` | 230 | barlang, max 2 |
| Lógó ketrec | `decor_hanging_cage_v1` | 346 | börtön, fal mellett, max 2 |
| Tüzes braziér | `decor_flaming_brazier_v2` | 297 | törp város / démoni csarnok / 26. szint, max 2 |
| Fali zászló / rítusjelvény | `decor_ritual_banner_v3` | 328 | törp város / démoni csarnok, fal mellett, max 2 |

  A kiválasztott variánsokon kívül mind a 7 elem mind a 3 változata megtekinthető a `decor_props.py`-ban (`decor_<elem>_v1..v3`), és a 9 boss-termi elem mind a 3 változata a `boss_decor_props.py`-ban (`boss_decor_<elem>_v1..v3`).

## 3. A 3–3 voxel változatok (>= 200 face) ellenőrzése

A meglévő modellfájlok (`decor_props.py`, `boss_decor_props.py`) **nem módosultak**. Face-ellenőrzés a `catalog()` függvényekkel:

- `decor_props.py`: 7 elem × 3 variáns = **21 modell**, face tartomány **222–479** (mind >= 200).
  - `decor_alchemy_pot_v1..v3`: 370 / 401 / 383
  - `decor_sewer_pipe_v1..v3`: 313 / 371 / 479
  - `decor_stalagmite_v1..v3`: 239 / 309 / 314
  - `decor_mine_boulder_v1..v3`: 230 / 222 / 271
  - `decor_hanging_cage_v1..v3`: 346 / 267 / 364
  - `decor_flaming_brazier_v1..v3`: 319 / 297 / 356
  - `decor_ritual_banner_v1..v3`: 278 / 258 / 328
- `boss_decor_props.py`: 9 elem × 3 variáns = **27 modell**, face tartomány **224–559** (mind >= 200).
  - `boss_decor_goo_nest_v1..v3`: 393 / 392 / 335
  - `boss_decor_sewer_exit_v1..v3`: 240 / 269 / 258
  - `boss_decor_prison_exit_gate_v1..v3`: 316 / 332 / 276
  - `boss_decor_cave_gate_v1..v3`: 243 / 329 / 224
  - `boss_decor_pylon_conduit_v1..v3`: 265 / 282 / 292
  - `boss_decor_summoning_pedestal_v1..v3`: 325 / 385 / 295
  - `boss_decor_yog_shrine_v1..v3`: 447 / 521 / 452
  - `boss_decor_candle_cluster_v1..v3`: 444 / 432 / 414
  - `boss_decor_sewer_barrel_v1..v3`: 438 / 559 / 397

## 4. Ellenőrzés

- `python -m unittest tests.test_subclasses_mask tests.test_save_txt` → **46 teszt, OK**.
- `python -m unittest tests.test_render3d tests.test_dressing_rules tests.test_boss_arenas` → **26 teszt, OK**.
- Fegyver-besorolás: `WEAPONS` = 63 → `kensai_main` 19, `kensai_heavy` 16, `kensai_ranged` 28; minden `ranged=True` fegyver és mind a 19 `THROWN_WEAPONS` a `kensai_ranged`-ban； nincs átsorolt téves elem.
- Renderer (seed 42 és 4242, `_build_static()`):
  - 5. szint: goo_nest + sewer_exit (a lépcső melletti csempén: (48,8) vs stairs (49,8), illetve (30,10) vs (31,11)); 10. szint: prison_exit_gate a lépcső mellett ((49,29) vs (50,30), illetve (44,18) vs (45,19)); 15. szint: 4 pylon_conduit; 20. szint: 4 summoning_pedestal; 26. szint: yog_shrine a (29,7) csempén, egyetlen koponyaoszloptól sem 1 csempén belül + 4 candle_cluster.
  - Egyik dekor sem került lépcsőre vagy ajtóval szomszédos csempére (`bad = []`).
  - Régiódekorok: 1–4. szinten sewer_pipe 2 + sewer_barrel 4, laboratóriumi szinten alchemy_pot 2; 6–7. szinten hanging_cage 2; 11–12. szinten stalagmite 3 + mine_boulder 2; 16. szinten flaming_brazier 2 + ritual_banner 2 (+ alchemy_pot 2 laborban); 21. szinten flaming_brazier 2 + ritual_banner 2.
- `git branch --show-current` → `feature/spd-boss-rooms-phases-and-decors`; `git commit` nem futott.
- Módosult fájlok: `game/data/items.py`, `game/core/save_txt.py`, `game/render3d/renderer3d.py`, `tests/test_subclasses_mask.py`, `docs/SPD_BOSS_TERMEK_FAZISOK_YOG_DZEWA_ELEMZES.md`; új: `game/render3d/decor_placement.py`, ez a dokumentum. `models.py`, `decor_props.py`, `boss_decor_props.py` érintetlen.

## 5. Takarítás utáni viselkedésváltozások (2026-12-19.)

**Branch:** `feature/spd-decor-props-and-rooms-analysis`. A 2026-12-19-i takarítás után két viselkedésváltozás maradt szándékosan; nem visszaállítás, hanem tudatos szabálypontosítás történt. A teljes 1000-seedes export már ezekkel a szabályokkal készült.

1. **A csatorna-hordók kerülik a lépcső melletti csempéket.** A közös `_pick_tiles()` minden fajta régiódekorra és a csatorna-hordóra is alkalmazza a `_near_stairs()` szűrést, így egy hordó sem kerül a felfelé vagy lefelé vezető lépcső 4 szomszédos csempéjére. Ez ugyanaz az elv, mint a régiódekoroknál: a szilárd hordó nem szűkíti a lépcső megközelítését. A hordók száma és a v1/v3 váltakozása nem változott (szintenként legfeljebb 4 db).
2. **A trón szilárd dekorációnak számít a loot-elhelyezésnél.** A `_solid_decor_tiles()` a `level.solid_props`, `skull_pillars`, `pylons`, `barricades` mellett a `level.throne` csempét is tartalmazza. Ezért a `_scatter_consumable()`, a `_prop_spot()` (láda és csontkupac) és a `_relocate_sealed_objects()` is kihagyja a trón csempéjét: sem láda, sem csontkupac, sem szabad tárgy nem kerülhet a trónra. A trón továbbra is `FLOOR` csempe a rácson, de szilárd akadály a mozgásban, a látásban és a loot-elhelyezésben.

### Egyeztetés az exporttal

- `python helper/audit_1000_seeds.py --seeds 1000 --workers 10` (2026-12-19.): **1000 seed, 26 000 padló, 26 000 újraírt kép, 0 szabálysértés, 0 munkahiba**. Az összefoglaló: `sbd_analysis_output/audit_summary.txt`.
- `sbd_analysis_output/maps/<seed>/depth_XX.png`: mind az 1000 seed könyvtár és mind a 26 000 kép létezik és nem üres (1–1000 seed, 01–26. szint).
- Teljes generátor-ellenőrzés 1000 seeden: 5000 csatorna-padlón 13 811 hordó van, ebből **0** áll lépcső melletti csempén; a 20. szinten 983 seednek van trónja, ezeken **0** láda, csontkupac vagy szabad tárgy van a trón csempéjén, és a trón minden esetben szerepel a `solid_props` listában.
- Mintavételes pixel-egyeztetés: seed 42, 777 és 1000 mind a 26 padlója (78 kép) pixelre egyezik a jelenlegi generátor friss renderelésével; eltérés nem volt.
