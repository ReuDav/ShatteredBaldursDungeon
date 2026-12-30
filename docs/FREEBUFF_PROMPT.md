# Feladat: kasztok képességfái, Tengu és Yog-Dzewa átvétele

Te a **ShatteredBaldursDungeon** (Python 3 + pygame, saját szoftveres 3D megjelenítő) kódolóügynöke vagy. Repó: `ReuDav/ShatteredBaldursDungeon`. Magyarul válaszolj. A gép Windows.

Az új munka a **`feature/kaszt-kepessegfak`** ágon van. Az 1.4.0-s `main`-t (1b9ad27) és a teljes `feature/tengu-yog-reaktor` ágat tartalmazza, ezért elég ezt az egyet átvenni. Benne van a kód, a tesztek és a leírás. Újdonság: a Harcos, a Varázsló és a Kóborló képességfája, valamint a Nekromanta, a Warlock, a Vadőr és a Mesterlövész út. **Új zene még nincs benne**, mindenhol a régi zónazene szól. Ne pótold.

**A `feature/zene-remixek` és a `feature/eredeti-zene` ágat ne használd.** Ezek korábbi, elvetett zenei változatok. A `feature/spd-szobak-parazs-zene` és a `feature/spd-remix-zene` ág tartalma már benne van ebben.

A dolgod: az ágat ellenőrizni a valódi pygame-mel, a hibákat kijavítani, PR-t nyitni és minden exe-t újraépíteni.

## 0. Szabályok

- A `main` ágat ne módosítsd, és ne pusholj rá.
- Ne használj `git push --force`-ot, `git reset --hard`-ot vagy `git clean`-t.
- Ütközésnél egész fájlra ne használj `--ours` vagy `--theirs` kapcsolót.
- A mentések formátuma ne változzon.
- Tesztet ne törölj és ne lazíts csak azért, hogy átmenjen.
- A leírt részeket ne írd meg újra. Az `extracted_bg1_ee_gfx/` mappát ne töröld és ne commitold.

## 1. Átvétel

```powershell
git status
git fetch origin
git switch feature/kaszt-kepessegfak
```

Ha a gépen van nem commitolt munka, előbb commitold a **saját** ágára. Ha a saját ágadon olyan commit van, ami nincs a `main`-ben, olvaszd be ebbe az ágba.

Olvasd el: `docs/PALYAGENERALAS.md`, `docs/frissites/08_PORTREK_ES_HALAL.md`, `docs/frissites/09_ZENE.md`, `docs/frissites/10_TENGU_ES_YOG.md`, `docs/frissites/11_KASZTOK.md`.

## 2. Minden a helyén van?

| Újdonság | Fájlok | Hol van bekötve |
|---|---|---|
| Képességfák | `game/data/talents.py`, `game/core/class_talents.py`, `game/core/talent_state.py` | `game/core/talents.py` hívja, `combat_engine`, `player.t` |
| Új utak a maszk után | `game/data/classes.py`, `game/data/abilities.py` | `player.become_subclass`, `game._use_tengu_mask` |
| Képességek effektjei és ikonjai | `game/render3d/talent_fx.py`, `game/ui/class_icons.py` | `ability_fx.py`, `talent_icons.py` |
| Alaprajz | `game/core/spd_layout.py` | `dungeon_generator._plan_layout`, `_generate_once` |
| Kulcs és segítő ital biztosítéka | `dungeon_generator._secure_needs` | `generate()` vége |
| Parázs | `scenery_tiles.ember_tile`, `ember_look` | `scenery.py` |
| Élő portré | `game/ui/living_portrait.py`, `assets/portraits/elo.npz` | `hud._draw_portrait` |
| Vigyor és harci arc jelei | `last_strike_time`, `last_crit_time` | `combat_engine` találatkezelése |
| Halálanimáció | `game/render3d/hero_death.py` | `game._begin_death_show`, `_update_death_show`, `renderer3d._append_player`, `hud` |
| Tengu harca | `game/bosses/tengu.py`, `game/core/tengu_fight.py` | `dungeon_generator` (`attach`), `world.tengu_fight`, `game._follow_changing_floor`, `game._film_tengu`, `save_txt` 26. mező |
| Yog és az öklök | `game/bosses/yog_dzewa.py` | `combat_engine.on_projectile_hit`, `world.sight_limit` |
| Boss modellek és hatások | `game/render3d/boss_models.py`, `boss_fx.py`, `fist_fx.py` | `models.py`, `scenery.py`, `renderer3d.py` |
| Zene | `game/audio.py`, `assets/audio/zene/` | `game._update_music`, `audio.update()` minden képkockában |
| Zenei eszközök | `tools/zene/` | parancssorból |

## 3. Ellenőrzés valódi pygame-mel

Ez a munka egy pygame-helyettesítővel lett kipróbálva, ablak és hangkártya nélkül. Ez a lépés ezért kötelező.

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m unittest discover -s tests -t .
python main.py --smoke-test
python main.py --dojo --smoke-test
python main.py --new-floor-viewer --smoke-test
```

Ha egy teszt elbukik, futtasd a `main` ágon is (`git worktree add ../sbd-alap origin/main`). Ami ott is bukik, azt jelentsd. Ami csak itt bukik, annak az okát javítsd.

Kézzel nézd meg, és írd le, mit láttál:

1. **Szobák:** az 1., 7., 12., 17. és 22. szint alaprajza. Faltól falig álló szobák, ajtók a közös falban, körbejárható út.
2. **Parázs:** a csatornában és még két régióban a padló illik-e a környezethez.
3. **Portrék:** mind a négy hőssel állva, harcban, kritikus találatnál, mérgezve, lángolva, vízzel eloltva, fagyottan, 50% és 25% élet alatt.
4. **Halál:** mind a négy hőssel, nyílt téren és szűk folyosón is. A „Meghaltál” képernyő kb. 5 másodperc után jön, kattintásra azonnal. Új játéknál visszaáll a nagyítás.
5. **Zene:** szólnak-e a régi zónazenék (új zene még nincs). Szünet, hangerő és némítás. Hallgasd meg egy szám végének és elejének a találkozását: nem lehet szünet vagy kattanás.
6. **Tengu:** a cellában minden sebzés után új csapdák, és mindig van szabad út hozzá. 100 életnél bomba, fehér villanás, nyitott cella, aztán a nagy tér. Mentsd és töltsd be a harcot a cellában, az arénában és a győzelem után is.
7. **Yog:** játssz végig egy harcot. Egy harcban csak három ököl jön, ezért több maggal nézd meg mind a hatot, az effektjeikkel együtt. A szem színe fázisonként zöld, narancs, lila, 100 életnél vörös, és mindig a hőst nézi.
8. **Kasztok:** töltsd be a felhasználó varázslós mentését (**másolaton** dolgozz). Nyisd meg a `K` ablakot, oszd el a pontokat, használd el a Tengu maszkját, és próbáld ki a Nekromantát és a Warlockot is. Utána új játékban a Harcos és a Kóborló fáját és mind a négy útját. Minden aktív képességnek legyen látható effektje és ikonja. Mentés és betöltés után a fokozatok maradjanak meg.
9. **FPS és memória** az 1. pont szintjein, a 10. és a 26. szinten, valamint három csontvázzal, a `../sbd-alap` mappával összevetve. Mindkét számot add meg.

## 4. Feltöltés

```powershell
git push origin feature/kaszt-kepessegfak
```

Exe, `build/`, `dist/` és napló ne kerüljön bele. Nyiss pull requestet a `main` felé, de **ne olvaszd be**, azt én döntöm el.

## 5. Minden exe újraépítése

Csak akkor kezdd el, ha a 3. pont rendben van. Előtte zárd be a futó példányokat.

```powershell
python helper/build_exe.py --check
python helper/build_exe.py --build --target all
```

| Cél | Exe |
|---|---|
| `game` | `ShatteredBaldursDungeon` |
| `floor` | `ShatteredFloorViewer` |
| `new_floor` | `ShatteredNewFloorViewer` |
| `item` | `ShatteredItemViewer` |
| `entity` | `ShatteredEntityViewer` |
| `icon` | `icon_viewer` |
| `weapon_fit` | `weapon_fit_harness` |
| `editor` | `ShatteredModelEditor` |
| `spawn_audit` | `SBD_SpawnAudit` |
| `dojo` | `SBD_Dojo` |

- Ha a gépen más, itt nem szereplő exe is van, azt is építsd újra, és vedd fel a `BUILD_TARGETS` közé.
- Ellenőrizd mindegyik módosítási idejét, és indítsd el mindet egyszer.
- A játékban és a dojóban nézd meg az új betűket. Ha rendszerbetű látszik, az `assets/fonts` nem került a csomagba.
- Hiba esetén a `build.log` és az `error.log` alapján javíts, majd építsd újra az adott célt.

## 6. Zárójelentés

Írd le röviden: a feltöltött commit és a PR linkje, hány teszt futott és melyik bukott, az FPS-ek előtte és utána, az elkészült exe-k, mit javítottál, és mi maradt nyitva.
