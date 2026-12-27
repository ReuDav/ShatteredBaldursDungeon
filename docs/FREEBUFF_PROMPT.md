# Feladat: a „teljes frissítés” beolvasztása, ellenőrzése, feltöltése és minden exe újraépítése

Te a **ShatteredBaldursDungeon** (Python 3 + pygame, saját szoftveres 3D megjelenítő) kódolóügynöke vagy. A repó: `ReuDav/ShatteredBaldursDungeon`. Magyarul válaszolj. A gép Windows, az exe-ket is itt kell megépíteni.

A frissítés készen van, és fent van a GitHubon a `feature/voxel-models-and-scenery` ágon. Zip nem kell hozzá, ne keresd. **Ne írd újra a leírt részeket.** A dolgod: összeolvasztani a gépen lévő újabb munkával, a valódi pygame-mel ellenőrizni, az esetleges hibákat kijavítani, feltölteni, és minden exe-t újraépíteni.

## 0. Szabályok

- A `main` ágat **ne módosítsd**, ne pusholj rá, és ne olvassz bele semmit. Minden a `feature/teljes-frissites` ágra megy.
- Ne használj `git push --force`-ot, `git reset --hard`-ot vagy `git clean`-t. Ha van nem mentett helyi munka, előbb commitold egy külön ágra, és szólj róla.
- **Figyelem:** a `feature/voxel-models-and-scenery` alapja a `main` 4e6b49b commitja. A `feature/mainmenu-weather-pixelfx` ágon (48c1e76) 7 újabb commit van, amit ez az ág **nem** tartalmaz: főellenségek, térképkészítés, minitérkép, renderelő-gyorsítások, időjárásos menü, eredeti dojo. Ezek nem veszhetnek el.
- A mentések formátuma ne változzon.
- Modell módosításakor számít a sebesség: a játék korábban 7–30 FPS-sel futott. Kevés lap, üreges modellek, egymást metsző elemek nélkül.

## 1. Összeolvasztás

```powershell
cd <a repó mappája>
git status                       # nem mentett munka: előbb commit a saját ágára
git fetch origin
git switch -c feature/teljes-frissites origin/feature/mainmenu-weather-pixelfx
git merge origin/feature/voxel-models-and-scenery
```

Kilenc fájlban lesz ütközés: `game/core/combat_engine.py`, `game/game.py`, `game/render3d/renderer3d.py`, `game/ui/hud.py`, `game/ui/main_menu.py`, `helper/build_exe.py`, `helper/dojo_main.py`, `tests/test_dojo.py`, `tests/test_full_update.py`. Kézzel oldd fel őket. Egész fájlra **ne** használj `--ours` vagy `--theirs` kapcsolót, mert azzal az egyik oldal munkája elveszik.

- `renderer3d.py`: a gyorsítások és a 25. szint a weather ágról maradjanak. A voxel ágról kell: a modul végi `install(...)` hívások, a fegyverpózok, `_draw_thrown_weapon`, valamint a `hero_anim`, `enemy_anim` és `ability_fx` bekötése. A `scenery_speed.py` a statikus rajzolást cseréli le: ha ütközik a weather ág gyorsításával, mérd meg mindkettőt, és a gyorsabb maradjon.
- `combat_engine.py`: a weather ág szabályai maradjanak. A voxel ágról az `add_fx`, `play_attack_anim`, `hurt_time`, `attack_facing` és a hozzájuk tartozó hívások kellenek.
- `hud.py`, `game.py`: a görgethető, kategóriás hátizsák és bolt marad, a weather ág új funkcióival együtt (például `inventory_panel.py`, minitérkép).
- Az ütközés nélkül összeolvadt fájlokat is nézd át: ugyanaz a dolog kétszer is bekerülhetett.

## 2. Ami két változatban is megvan

- **Főmenü háttere**: `game/ui/mainmenu_weather.py` (weather ág) és `game/ui/menu_backdrop.py` (voxel ág).
- **Dojo**: `tools/dojo/runner.py` (weather ág) és `game/ui/dojo.py` (voxel ág).

Mindkettőből egy maradjon. Mielőtt választanál, készíts képet mindkét változatról, írd le, melyik mit tud, és **kérdezd meg a felhasználót**, melyik legyen az alap. A másikból a hasznos részeket vidd át, és csak utána töröld.

## 3. Mi változott

### Modellek (`game/render3d/`)
- **Fegyverek**: `voxel_weapons_t1.py`, `voxel_weapons_t5.py`, `voxel_weapons_rest.py`. Új voxel modell minden szinthez, az ívelt pengék simák, az orgyilkos penge hullámos, a katana markolata fekete-fehér. A láncos buzogány, az ostor és a rúnapenge szándékosan az eredeti.
- **Páncélok és hősök**: `armor_models.py`, `hero_models.py`. Négy új kaszt, a varázsló nő. Új pixeles portrék: `assets/portraits/`.
- **Díszlet**: `scenery.py`, `scenery_kit.py`, `scenery_tiles.py`, `scenery_props.py`, `scenery_speed.py`. Shattered Pixel Dungeon stílusú falak, padlók, díszek. Öt foltos csatornapadló, száradt vérfoltok a börtönben és a törp városban. Az iszap nem lassít (`SLUDGE_SPEED_FACTOR = 1.0`).
- **Italok**: `potion_models.py`. Új fiolák, továbbá 6 főzet és 8 elixír modellje a későbbi alkimista üsthöz. Az utóbbiak még csak modellek, tárgyként nem léteznek. Egy `brew_…` vagy `elixir_…` kulcsú új tárgy magától megtalálja a modelljét.
- **Dojo-bábuk**: `dojo_models.py`.
- A modulok a `models.py` és a `renderer3d.py` végén, `install(...)` hívással kapcsolódnak be. Ezt a sorrendet hagyd meg.

### Fegyverfogás és támadás
- `weapon_pose.py`: a `_HOLD` tábla családonként három kulcspózt ad (tartás, lendítés, ütés), a `_TWIST` előre fordítja a fegyver élét.
- `renderer3d.one_handed_weapon_pose` számolja a kart és a fegyvert. A fegyver mindig pontosan a tenyérben van, szúráskor sem válik el tőle. A számszeríjat két kéz tartja, az íjnál a másik kéz húzza az ideget.
- A `helper/weapon_fit_harness.py` ugyanezt a függvényt használja. Mind a 63 fegyvernek ütközés nélkül kell átmennie.

### Támadási animációk
- `hero_anim.py`: minden képességnek (12 és a kai), mind a 7 gladiátor-kombónak és a dobásnak saját mozdulata van. A sima ütések sorozatban váltakoznak.
- `enemy_anim.py`: a `RIGS` táblában minden ellenfél saját harcmodort kap (szúr, vág, karmol, ráugrik, csípővel vagy farokkal támad, varázsol, dübörög). A meglévő modell részeit mozgatja, új modellt nem tölt be. Új ellenfél modelljéhez itt kell egy sor.
- `ability_fx.py`: suhintási csíkok, padlórepedés, jégtüskék, villám, füst, csapda, becsapódás. A motor az `engine.add_fx(...)` hívással kéri.
- Mindez csak látvány. A sebzés, a találat és az időzítés szabályai nem változtak, az ütés a sebzés pillanatában ér célba.

### Dobófegyverek
- `renderer3d._draw_thrown_weapon`: nincs többé gömb, a fegyver saját modellje repül. A `weapon_pose.flight_style` dönti el, hogyan: heggyel előre (`point`), laposan pörögve (`spin`) vagy bukfencezve (`tumble`).

### Főmenü (`game/ui/menu_backdrop.py`)
- 320×180-as pixeles, élő háttér a gép órája szerint: napszak, évszak, valódi holdfázis, kétóránként változó időjárás (derült, felhős, eső, zivatar, hó, köd).
- Ünnepek: szilveszter és újév, Mikulás, karácsony, Valentin-nap, március 15., húsvét, május 1., augusztus 20., október 23., halloween, mindenszentek.
- Próba más időpontra: `MenuBackdrop(clock=lambda: datetime(2026, 7, 10, 15), weather="storm")`.

### Betűtípusok (`assets/fonts/`, `game/ui/theme.py`)
- Címek: Uncial Antiqua (a Baldur's Gate címfeliratának hangulatában). Minden más: Jersey 10/15/20 pixeles betű, néhány hozzárajzolt nyíllal és jellel. Mindkettő SIL OFL licencű, a licencfájlok maradjanak a mappában.
- A `theme.text(..., title=True)` kéri a címbetűt.

### Hátizsák, bolt, játékmenü
- `game/ui/item_grid.py`: görgethető lista lapozás helyett, kategóriákkal: fejlesztett, fegyver, dobófegyver, páncél, ital, tekercs, étel, egyéb. Ezt használja a hátizsák és a boltos pultjának mindkét oldala.
- Kezelés: görgő, húzható görgetősáv, a hátizsákban `Tab`, `PageUp/PageDown`, `Home/End`, fel/le nyíl is.
- Javított hiba: a pygame 2 egy görgőlépést gombként és `MOUSEWHEEL`-ként is elküld, ezért eddig minden lista kettőt lépett. Már csak a `MOUSEWHEEL` számít.
- A 0 aranyas áru alatt „Ingyen” áll.

### Dojo (`game/ui/dojo.py`, `helper/dojo_main.py`)
- Sérthetetlen szalma- és páncélos bábuk, álló és mozgó céltábla, ingyenes és kifogyhatatlan bolt, sebzésmérő tábla.
- Billentyűk: `B` bolt, `V` kasztváltás, `U` fegyver +1, `N` bábuk páncélja, `R` mérés újra, `X` tábla ki/be.
- Indítás: `python main.py --dojo`. Új exe-cél: `dojo` → `ShatteredDojo`.

## 4. Ellenőrzés a valódi pygame-mel

A csomag készítésekor nem volt elérhető valódi pygame, csak egy helyettesítő. Ezért ez a lépés kötelező.

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m unittest discover -s tests -t .
python main.py --smoke-test
python main.py --dojo --smoke-test
python main.py --new-floor-viewer --smoke-test
```

Ha egy teszt elbukik, futtasd az összeolvasztás előtti ágon is (`git worktree add ../sbd-alap origin/feature/mainmenu-weather-pixelfx`). Ami ott is bukik, azt jelentsd, de ne tedd hallgatólagosan rendbe. Ami csak az új ágon bukik, annak az okát javítsd. Tesztet ne törölj és ne lazíts csak azért, hogy átmenjen.

Utána nézd meg kézzel, és írd le, mit láttál:
1. Főmenü: mozog-e a háttér, olvashatók-e a feliratok, jók-e az ő és ű betűk.
2. Mind a négy kaszt egy karddal, lándzsával, kétkezes fegyverrel, íjjal és számszeríjjal: állva, futva, támadva.
3. Dobj el egy tőrt vagy kunait, bumerángot, gerelyt és tomahawkot.
4. Támadási animációk: minden kaszt képességei, a gladiátor kombói, és szintenként legalább három ellenfél meg egy főellenség.
5. Hátizsák 40-nél több tárggyal: görgetés, sáv húzása, minden kategória, használat és eldobás a lista végén.
6. Bolt vásárlással és eladással, valamint a dojo ingyenes boltja.
7. FPS harc közben is, az 1., a 12. és a 22. szinten. Az összeolvasztás előtti ágat is mérd meg ugyanott, és add meg mindkét számot.

## 5. Feltöltés GitHubra

```powershell
git push -u origin feature/teljes-frissites
```

Exe-t, `build/` és `dist/` mappát, naplót ne commitolj. Nyiss pull requestet a `main` felé a fenti változáslistával, de **ne olvaszd be**, azt én döntöm el.

## 6. Minden exe újraépítése

Csak akkor kezdd el, ha a 4. pont rendben van.

```powershell
python helper/build_exe.py --check
python helper/build_exe.py --build --target all
```

Ennek mind a kilenc célt meg kell építenie:

| Cél | Exe |
|---|---|
| `game` | `ShatteredBaldursDungeon` |
| `floor` | `ShatteredFloorViewer` |
| `new_floor` | `ShatteredNewFloorViewer` |
| `dojo` | `ShatteredDojo` |
| `item` | `ShatteredItemViewer` |
| `entity` | `ShatteredEntityViewer` |
| `icon` | `icon_viewer` |
| `weapon_fit` | `weapon_fit_harness` |
| `editor` | `ShatteredModelEditor` |

- Ha a gépen más, a listában nem szereplő exe is van (például régi dojo), azt is építsd újra, és vedd fel a `BUILD_TARGETS` közé.
- Építés előtt zárd be a futó példányokat, különben a Windows nem engedi felülírni a fájlt.
- Ellenőrizd minden exe módosítási idejét, és indítsd el mindegyiket egyszer.
- A `ShatteredBaldursDungeon.exe`-ben és a `ShatteredDojo.exe`-ben nézd meg, hogy az új betűk jelennek-e meg. Ha rendszerbetű látszik, az `assets/fonts` nem került a csomagba.
- Hiba esetén a `build.log` és az `error.log` alapján javíts, majd építsd újra az adott célt.

## 7. Zárójelentés

Írd le röviden: melyik ágra mi ment fel (commit és PR linkje), hány teszt futott és melyik bukott, a mért FPS-ek előtte és utána, az elkészült exe-k listája, mit javítottál az összeolvasztás során, és mi maradt nyitva.
