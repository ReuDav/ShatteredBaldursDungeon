# Feladat: pályagenerálás, parázs, élő portrék, halálanimáció és zene átvétele

Te a **ShatteredBaldursDungeon** (Python 3 + pygame, saját szoftveres 3D megjelenítő) kódolóügynöke vagy. Repó: `ReuDav/ShatteredBaldursDungeon`. Magyarul válaszolj. A gép Windows.

Az új munka két ágon van. Mindkettő a jelenlegi `main`-ből (ed38f4a) épül, az új sisakok és fegyverek is benne vannak:

| Ág | Mi van benne |
|---|---|
| `feature/spd-szobak-parazs-zene` | minden kód, teszt, leírás és a zenei eszközök |
| `feature/zene-remixek` | ugyanez, és a kész zenék is: 15 OGG a játékban (`assets/audio/remix/`), 17 tartalék (`tools/zene/tartalek/`), összesen kb. 107 MB |

A dolgod: a `feature/zene-remixek` ágat ellenőrizni a valódi pygame-mel, a hibákat kijavítani, PR-t nyitni és minden exe-t újraépíteni. Ha a gazdám a zenéket nem kéri a repóba, a másik ággal dolgozz: a játék remixek nélkül is működik.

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
git switch feature/zene-remixek
```

Ha a gépen van nem commitolt munka, előbb commitold a **saját** ágára. Ha a saját ágadon olyan commit van, ami nincs a `main`-ben, olvaszd be ebbe az ágba.

Olvasd el: `docs/PALYAGENERALAS.md`, `docs/frissites/08_PORTREK_ES_HALAL.md`, `docs/frissites/09_ZENE.md`.

## 2. Minden a helyén van?

| Újdonság | Fájlok | Hol van bekötve |
|---|---|---|
| Alaprajz | `game/core/spd_layout.py` | `dungeon_generator._plan_layout`, `_generate_once` |
| Kulcs és segítő ital biztosítéka | `dungeon_generator._secure_needs` | `generate()` vége |
| Parázs | `scenery_tiles.ember_tile`, `ember_look` | `scenery.py` |
| Élő portré | `game/ui/living_portrait.py`, `assets/portraits/elo.npz` | `hud._draw_portrait` |
| Vigyor és harci arc jelei | `last_strike_time`, `last_crit_time` | `combat_engine` találatkezelése |
| Halálanimáció | `game/render3d/hero_death.py` | `game._begin_death_show`, `_update_death_show`, `renderer3d._append_player`, `hud` |
| Zene | `game/audio.py`, `assets/audio/remix/` | `game._update_music`, `audio.update()` minden képkockában |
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
5. **Zene:** szól-e a remix, a boss-harc kezdetén vált-e a boss-zenére, és visszavált-e utána. Szünet, hangerő és némítás. Hallgasd meg egy szám végének és elejének a találkozását: nem lehet szünet vagy kattanás.
6. **FPS és memória** az 1. pont szintjein, a `../sbd-alap` mappával összevetve. Mindkét számot add meg.

## 4. Feltöltés

```powershell
git push origin feature/zene-remixek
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
