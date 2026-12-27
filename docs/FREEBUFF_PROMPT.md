# Feladat: a teljes frissítés átvétele, ellenőrzése és minden exe újraépítése

Te a **ShatteredBaldursDungeon** (Python 3 + pygame, saját szoftveres 3D megjelenítő) kódolóügynöke vagy. Repó: `ReuDav/ShatteredBaldursDungeon`. Magyarul válaszolj. A gép Windows.

Minden készen van a GitHubon, a **`feature/teljes-frissites`** ágon. Ez már a két korábbi ág összeolvasztása:

- `feature/mainmenu-weather-pixelfx` (48c1e76): a gépen készült munka,
- `feature/voxel-models-and-scenery`: új modellek, díszlet, animációk, főmenü, hátizsák.

**Ne olvaszd össze újra a két ágat, és ne írd meg újra a leírt részeket.** Zip nem kell. A dolgod: átvenni az ágat, a gépen lévő, fel nem töltött munkát beleolvasztani, ellenőrizni, hogy minden újdonság a helyén van és működik a valódi pygame-mel, kijavítani a hibákat, végül minden exe-t újraépíteni.

## 0. Szabályok

- A `main` ágat ne módosítsd, és ne pusholj rá.
- Ne használj `git push --force`-ot, `git reset --hard`-ot vagy `git clean`-t.
- Ütközésnél egész fájlra ne használj `--ours` vagy `--theirs` kapcsolót.
- A mentések formátuma ne változzon.
- Tesztet ne törölj és ne lazíts csak azért, hogy átmenjen.
- Új vagy módosított modell legyen üreges, kevés lapból, egymást metsző elemek nélkül.

## 1. Átvétel

```powershell
cd <a repó mappája>
git status
```

Ha van nem mentett vagy nem commitolt munka, commitold a **saját** ágára, és jegyezd fel az ág nevét. Utána:

```powershell
git fetch origin
git switch feature/teljes-frissites
git log --oneline -5
```

Ha a gépen van olyan commit, ami nincs a `feature/teljes-frissites` ágon, olvaszd be:

```powershell
git log --oneline feature/teljes-frissites..<saját ág>
git merge <saját ág>
```

Ütközésnél a `docs/frissites/07_OSSZEOLVASZTAS.md` írja le, melyik fájlban mi az alap.

Az `extracted_bg1_ee_gfx/` mappa nincs a Gitben, csak a gépen. **Ne töröld és ne commitold.** A régi, „classic” menüháttér és a hozzá tartozó tesztek használják.

## 2. Olvasd el, mi változott

Kezdd a `docs/frissites/00_ATTEKINTES.md` fájllal, abból nyílik a többi.

## 3. Ellenőrizd, hogy minden a helyén van

Menj végig a táblán. Ahol a bekötés hiányzik vagy egy későbbi módosítás felülírta, állítsd helyre.

| Újdonság | Fájlok | Hol kell bekötve lennie |
|---|---|---|
| Fegyverek | `game/render3d/voxel_weapons_t1.py`, `_t5.py`, `_rest.py` | `models.py` vége, `install(...)` |
| Páncélok | `game/render3d/armor_models.py` | `models.py` vége, a fegyverek után |
| Hősök és portrék | `game/render3d/hero_models.py`, `assets/portraits/` | `models.py` vége, a páncélok után |
| Italok, főzetek, elixírek | `game/render3d/potion_models.py` | `models.py` vége |
| Edzőbábuk | `game/render3d/dojo_models.py` | `models.py` vége, és a bábuk `sprite` értéke a `tools/dojo/runner.py`-ban |
| Díszlet | `game/render3d/scenery.py`, `_kit`, `_tiles`, `_props`, `_speed` | `renderer3d.py` legvégén |
| Fegyverfogás | `game/render3d/weapon_pose.py` | `renderer3d.one_handed_weapon_pose`, `helper/weapon_fit_harness.py` |
| Hősök mozdulatai | `game/render3d/hero_anim.py` | `renderer3d._begin_move`, `_append_player` |
| Ellenfelek mozdulatai | `game/render3d/enemy_anim.py` | `renderer3d._append_entity` |
| Effektek | `game/render3d/ability_fx.py` | `renderer3d.draw`, `_add_entities`; `combat_engine.add_fx`, `gladiator._show_combo` |
| Repülő dobófegyver | `renderer3d._draw_thrown_weapon` | `_draw_projectiles_3d` |
| Élő főmenü | `game/ui/menu_backdrop.py` | `main_menu._draw_living_scene`; `MainMenu.scene` alapértéke `"living"` |
| Betűk | `assets/fonts/`, `game/ui/theme.py` | minden felirat a `theme.text` / `theme.get_font` útján |
| Görgethető lista | `game/ui/item_grid.py` | `inventory_panel.py`, `hud._draw_shop`, `game._wheel_zoom` |
| Dojo | `tools/dojo/runner.py`, `helper/dojo_main.py` | `main.py --dojo`, `BUILD_TARGETS["dojo"]` |

A `game/ui/dojo.py` szándékosan nincs meg, ne hozd vissza. Ha a repóban vagy a gépen más régi modell-, menü- vagy dojo-kód is van, ami már sehonnan nem hívódik, sorold fel, de törlés előtt kérdezz.

## 4. Ellenőrzés valódi pygame-mel

Az összeolvasztás egy pygame-helyettesítővel lett kipróbálva, valódi pygame és ablak nélkül. Ez a lépés ezért kötelező.

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m unittest discover -s tests -t .
python main.py --smoke-test
python main.py --dojo --smoke-test
python main.py --new-floor-viewer --smoke-test
```

Ha egy teszt elbukik, futtasd az eredeti ágon is:

```powershell
git worktree add ../sbd-alap origin/feature/mainmenu-weather-pixelfx
```

Ami ott is bukik, azt jelentsd. Ami csak az új ágon bukik, annak az okát javítsd.

Utána nézd meg kézzel, és írd le, mit láttál:

1. **Főmenü:** mozog-e a háttér, jók-e az ő és ű betűk, működik-e az időjárás-kapcsoló és a csapadék-csúszka, kifér-e minden felirat ablakban és teljes képernyőn.
2. **Hősök:** mind a négy kaszt karddal, lándzsával, kétkezes fegyverrel, íjjal és számszeríjjal, állva, futva, támadva.
3. **Támadások:** minden képesség, a gladiátor hét kombója, zónánként legalább három ellenfél, és mind az öt főellenség.
4. **Dobás:** tőr vagy kunai, bumeráng, gerely, tomahawk.
5. **Hátizsák 40-nél több tárggyal:** görgetés, sáv húzása, kategóriák, tárgy helyére húzása görgetés után, eldobás a lista végéről.
6. **Bolt:** vásárlás, eladás, visszavásárlás.
7. **Dojo:** `F1`–`F8`, `R`, a bolt, a ládák, a mérés.
8. **Minitérkép:** a görgő egy lépésre egyet nagyít-e.
9. **Mentés:** egy régi mentés betöltése.
10. **FPS:** az 1., 7., 12., 17. és 22. szinten, állva és harc közben. Mérd meg ugyanezt a `../sbd-alap` mappában is, és add meg mindkét számot.

Ha valahol az új ág lassabb, először a `scenery_speed.py`-t és az `ability_fx.py`-t vizsgáld meg.

## 5. Feltöltés

```powershell
git push origin feature/teljes-frissites
```

Exe, `build/`, `dist/`, napló és `extracted_bg1_ee_gfx/` ne kerüljön bele. Nyiss pull requestet a `main` felé, de **ne olvaszd be**, azt én döntöm el.

## 6. Minden exe újraépítése

Csak akkor kezdd el, ha a 4. pont rendben van. Előtte zárd be a futó példányokat.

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

## 7. Zárójelentés

Írd le röviden: a feltöltött commit és a PR linkje, hány teszt futott és melyik bukott, az FPS-ek előtte és utána, az elkészült exe-k, mit javítottál, és mi maradt nyitva.
