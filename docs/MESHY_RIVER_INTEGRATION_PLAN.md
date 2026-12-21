# Régiós folyóvíz – integrációs terv (v3 hibák kezelése)

Dátum: 2026-12-19. **Állapot: terv, semmi nincs telepítve.** A folyó v3 patch
(`river-integration/v3/river-v3.patch`) továbbra sem része az élő forrásnak; ez a
dokumentum a telepítés feltételeit és a bizonyítási pontokat rögzíti.

Kapcsolódó fájlok: `docs/MESHY_DUNGEON_INTEGRATION.md` (6. pont: folyó v3 blokkolt),
`game/core/dungeon_generator.py`, `game/core/world.py`, `game/core/save_txt.py`,
`game/render3d/renderer3d.py`, `game/render3d/meshy_sewers_wall.py`
(`build_water` jelölt, szintén nem telepítve).

## 1. A v3 ismert hibái és a terv döntései

| v3 hiba | Terv döntés |
|---|---|
| Oldalsó csatorna harc közben: v3 `WALL→WATER`-t vág a boss-szoba határába, és `can_stand`-nel elzárja úgy, hogy a víz átlátszó és nem szilárd (`is_solid_px` hamis). A boss harca közben a nyílás rálátást és lövedékutat változtat. | **Alapértelmezésben nincs oldalsó csatorna.** A folyó csak meglévő `FLOOR` csempét alakít `WATER`-ré; falat nem tör át. Ha 8 összefüggő jelölt csempe nincs, az adott szinten nincs folyó (fallback), nem kivétel és nem falba vésett víz. Az oldalsó csatorna külön, alapértelmezetten kikapcsolt opció; csak akkor telepíthető, ha a 4. pont teljes „locked-cell egyenértékűség” mátrixa zöld. Ha bármelyik eset eltér, az opció véglegesen kikapcsolva marad. |
| Lövedékút / FOV: új lyuk a falban megváltoztatja a `blocks_sight`, `has_los`, `raycast`, `is_solid_px` eredményt; a víz `OPAQUE`-ban nincs benne, `WALKABLE`-ben igen. | A folyó csak `FLOOR→WATER` cserét végez. Ilyenkor az átláthatósági halmaz (`OPAQUE`, `blocks_sight`, `is_solid_px`, `raycast`, `has_los`) **változatlan**; ezt szintenként, csempénként és mintavételezett pixelutakon gépi teszt ellenőrzi. A szándékos változás csak a mozgás (vízlassítás) és a vízhez kötött játékhatások; ezért a 4. pont ezeket is méri. `unlock_exit`-kor `_last_fov_pos = None`, és a renderer a `boss_alive` változásra statikus geometriát épít. |
| Régi mentések: a szint seedből újragenerálódik, ezért az új generátor más terepet adhat; a v3 mentésben nincs geometriaverzió; a `RuntimeError` régi mentés betöltését is megakaszthatja. | A `FLOOR_STATE` új, 19. mezője hordozza a folyó geometriáját (`verzió` + csempelista). Régi mentés (17–18 mező, nincs 19.) esetén a folyó **nincs** a szinten: a betöltött terep pontosan a régi játéké. A 19. mezős mentés betöltésekor a generátor folyó nélkül épít, majd a mentett csempozíciókat `WATER`-re állítja; így a generátor későbbi változása sem módosítja a mentett terepet. Hibás 19. mező esetén figyelmeztetés és folyó nélküli (legacy) betöltés, összeomlás nélkül. |

A v3 `place_river` `RuntimeError`-ját a terv **nem** viszi át: a generálás mindig
sikeres, a folyó eredménye `placed` vagy `skipped(reason)`.

## 2. Kapcsoló és feltételes fallback

- Egyetlen kapcsoló: `RIVER_ENABLED` (javasolt hely: `game/config.py`, környezeti
  felülírás `SBD_RIVER=1`), alapértéke **hamis**. Kikapcsolt állapotban a generátor
  bájtazonosan a mostani (folyó nélküli) pályát adja, a víz renderelése a jelenlegi
  lapos, animált víz marad.
- Bekapcsolva is **szintenként** dönt a generátor:
  1. jelöltek: `FLOOR`, nem védett, nem boss-szoba, 26. szinten az arénán belül és a
     középső 9 csempe széles megközelítési sávon kívül;
  2. a leghosszabb 4-szomszédos összefüggő lánc ≥ 8 csempe;
  3. ha (2) nem teljesül: `skipped("no_candidate")`, a szint az alap pálya marad.
- Boss-szoba védelem: `arena_room`, `stairs_room` és minden boss-pozíciót tartalmazó
  szoba uniója; `arena_room is None` esetén nem hiba, hanem a többi szoba és a boss
  pozíciója alapján véd (a 26. szint kivétel: hiányzó aréna-metaadat → `skipped`).
- Védett csempék: prop_grid, fáklyák, szőnyegek, növényblokkok, gombablokkok, entitások,
  tárgyak, ládák, csontkupacok, csapdák, kút, démonportál, valamint a bejárat, fel- és
  lelépcső és a boss 5×5-ös környezete (v3 szabályai változatlanul).
- A folyó nem használ RNG-t, nem módosítja a generátor seedfolyamát, és nem hív
  más generálási lépést.

## 3. Adatmodell és mentés

- `Level` új mezői: `river_version: int = 0`, `river_kind: str = "none"`
  (`"none" | "floor" | "side_channel"`), `river_path: tuple[(x, y), ...] = ()`,
  `river_attachment: (x, y) | None = None`, `river_locked_cells: frozenset = frozenset()`.
- `river_locked_cells` csak a kikapcsolt oldalsó csatorna opcióhoz tartozik; állapota
  a `boss_defeated`-ből származik (nem külön mentett mező). `can_stand` ellenőrzi:
  zárt cella és nem `boss_defeated` → nem járható. `unlock_exit` a `boss_defeated`-et
  állítja és érvényteleníti a FOV cache-t.
- `snapshot_state()` új kulcsa `"river": (river_version, [(x, y), ...])`; a
  `FLOOR_STATE` 19. mezője: `ver:@x:y;x:y;...` (üres lista is érvényes). A 17. és 18.
  mező helye és jelentése nem változik; a régi dekóder 17/18 mezőig kompatibilis.
- `apply_state()` a mentett folyócellákat `WATER`-re állítja, miután a generátor
  folyó nélkül felépítette a szintet. Ellenőrzi: minden cella pályán belül van és
  az alap generálás szerint `FLOOR` vagy már `WATER`. Ha nem, az egész mentett folyó
  kimarad (legacy szint) és figyelmeztetés naplózódik; félkész folyó nem áll vissza.
- Ha a játék a folyóval mentett szintet kikapcsolt `RIVER_ENABLED` mellett tölt be, a
  mentett folyó akkor is visszaáll (a térkép nem változhat a játékos alatt). A
  kapcsoló csak **új szintek generálását** vezérli.
- Régi (19. mező nélküli) mentés: nincs folyó, nincs újragenerált víz, a `RuntimeError`
  hiánya miatt a betöltés nem áll meg.

## 4. Ellenőrzési terv (minden pont gépi, a játék `DungeonGenerator`-ével)

Minden összehasonlítás az azonos seed/emelet folyó nélküli (jelenlegi) generátorára
készül. Minta-seedek: `0, 1, 42, 1234, 4242, 7, 987654, 17, 314159`, mind a 26 szint
(234 szint). Az eredmény JSON-ba kerül (`sbd_analysis_output/river_plan/`).

1. **RNG és determinizmus:** globális `random` állapot változatlan; ugyanaz a seed
   kétszer ugyanazt a szintet adja.
2. **Geometria:** a két szint csempéi közti különbség pontosan `FLOOR→WATER` a
   `river_path`-on; a lánc 4-szomszédosan összefügg, hossza ≥ 8; más csempe nem
   változik; védett csempe, lépcső, ajtó, láva, szakadék, prop-cellák nem érintettek.
3. **Átláthatóság / lövedékút:** az `OPAQUE` és szilárd halmaz azonos; minden
   csempére `blocks_sight` és `is_solid_px` egyezik; `has_los` és `raycast` minta-
   párokra és szögekre (0°, 30°, …, 330°) egyezik; 10 csempés FOV mellett minden
   mintapozícióra a látható csempék halmaza egyezik. (Ez a `FLOOR→WATER` cserénél
   elvárhatóan mindig igaz; ha nem, a folyó nem telepíthető.)
4. **Járhatóság:** `can_stand` a feljárótól a lejáróig eléri-e ugyanazokat a
   csempéket (11 px sugár, 4-szomszédos lépés, köztes mintapontokkal), mint az alap;
   a folyó saját csempéi járhatók. A v3 baseline-jelenségeket (seed 7/21: a lépcső
   az alapban is elérhetetlen; 987654/10: `arena_room` hiánya) külön listázni kell,
   nem a folyó hibájaként.
5. **Vízhatások:** a `WATER`/`is_water` összes hívása egyeztetve (lassítás, fürdő,
   Goo-regeneráció, vízi lények, mocsok); a folyócellákon a szándékos lassítás mérve
   van, és nincs váratlan hatás (pl. üres járhatóság, piranha-spawn a folyóba).
6. **Oldalsó csatorna opció (alapból ki):** ha a flags be van kapcsolva, a zárt
   cellák a boss élő állapotában pontosan `WALL`-ként viselkednek mind a négy
   ellenőrzésben (`can_stand` beleértve a lebegést, `blocks_sight`, `is_solid_px`,
   `has_los`/`raycast`), és `boss_defeated` után `WATER`-ként nyílnak; a `boss_alive`
   váltásra a renderer statikus geometriát épít; a `_last_fov_pos` frissül. A 987654/10
   szinten a v3 „172 304 reprezentatív tartományteszt” újrafuttatva, a v2/v3 26. szint
   kompatibilitás ellenőrizve. Ha ez a pont nem zöld: az opció nem installálható.
7. **Mentés / régi mentés:** 17., 18. és 19. mezős `FLOOR_STATE` dekódolása; 19. mező
   nélküli mentés betöltése a mostani térképet adja (nincs új víz); új mentés
   round-trip (snapshot → encode → decode → apply) után a csempekép, a folyó és a
   `boss_defeated` állapot azonos; boss legyőzése utáni mentés/betöltés nyitott vízzel
   jön vissza; sérült 19. mező → legacy betöltés, nincs kivétel.
8. **Fallback:** olyan szint, ahol nincs ≥8 jelölt: `skipped`, a szint bájtazonos az
   alap generálttal; `_ = RuntimeError` sehol nem száll el; kapcsoló ki → minden
   szint azonos az alap generálttal.
9. **Renderelés (1. lépcső):** a folyó a jelenlegi lapos, animált víz (`kind="water"`)
   rendereléssel jelenik meg; headless `Game.draw()` a minta-szinteken floor 1, 6,
   11, 16, 21, 26: a folyó csempéin van víz-face, a szomszédos fal/látvány nem
   változik. **2. lépcső (külön kapcsoló):** régiós folyófelület
   (`meshy_sewers_wall.build_water`, ≥ 50 Face, sötét paletta, illeszkedés a
   partoknál, statikus cache érvénytelenítése), csak külön zöld ellenőrzés után.
10. **Teljesítmény és regresszió:** hideg szintépítés és idle/forgó kamera medián a
    hat mintaszinten a `MESHY_DUNGEON_INTEGRATION.md` 4. pont táblázata szerint mérve;
    a célzott `tests/test_meshy_asset_integration.py` és az új
    `tests/test_river_integration.py` zöld; teljes `pytest` változatlanul zöld.
11. **Kézi ellenőrzés (csak engedélyezés előtt):** 1–2 szint végigjátszása a folyóval
    (mozgás, harc, mentés, le- és feljutás) és legalább egy bossharc a folyó mellett;
    enélkül a kapcsoló alapértéke nem állítható igazra.

## 5. Telepítési lépések és belépési kapu

1. `game/core/river_prototype.py` új, tiszta változata: `place_river(level) -> RiverResult`,
   kivétel nélkül, csak `FLOOR→WATER`; oldalsó ág külön függvény és külön flag mögött.
2. `dungeon_generator.py`: a `_fill_prop_grid` után `if RIVER_ENABLED: place_river(level)`.
3. `world.py`: folyómezők, `can_stand` zár (csak oldalsó ág), `unlock_exit` FOV-frissítés.
4. `save_txt.py`: a 19. mező írása/olvasása; `world.py` `snapshot_state`/`apply_state`.
5. `renderer3d.py`: először nincs szükséges módosítás (lapos víz); a 2. lépcső felület
   csak külön kapcsolóval.
6. `tests/test_river_integration.py`: a 4. pont 1–8 tesztjei, saját headless futtatással.

**Telepítés csak akkor engedélyezett, ha:** a 4. pont 1–10 mind zöld a fenti
seed-mátrixon; a 11. kézi ellenőrzés megtörtént; az oldalsó csatorna opció a 6. pont
szerint zöld (különben véglegesen kikapcsolva); és a 19. mezős mentés visszafelé
kompatibilis. Bármely feltétel bukása esetén a `RIVER_ENABLED` hamis marad, és a
jelenlegi lapos víz + folyó nélküli generálás az éles viselkedés. Visszaállítás:
a kapcsoló kikapcsolása; a már mentett folyócellák a mentésből továbbra is betöltenek.

## 6. Ami ezzel a tervvel sem állítható

- A terv önmagában nem bizonyítja a folyó kész voltát; a fenti tesztek és a kézi
  végigjátszás nélkül semmi nem tekinthető igazoltnak.
- Nem garantált minden lehetséges seed; ahol nincs biztonságos jelölt, ott a folyó
  egyszerűen elmarad (ez a tervezett fallback).
- A boss-harcok teljes egyensúlya és a régi mentések minden példánya külön kézi
  ellenőrzést igényel; a terv csak a mérhető invariánsokat és a betöltési szabályokat
  rögzíti.
