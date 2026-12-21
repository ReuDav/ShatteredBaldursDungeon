### 2.1 Szintek (`Levels`), mélységek, térképméretek és generálás

#### 2.1.1 A 26 szint és a hat zóna

A játék 26 szintből áll, hat zónába rendezve (`game/data/zones.py`). A zónák adatai (szintek, szobaszám, szörny-súlyok, csapdák, különleges terep):

{{GEN:zone_table}}

- A főnökszintek (`BOSS_FLOORS`): 5 → `goo`, 10 → `tengu`, 15 → `dm300`, 20 → `dwarf_king`, 26 → `yog_dzewa`. A zóna- és főnökválasztás a `zone_for(floor)` és `boss_for(floor)` függvényekkel történik.
- A zónák színei (fal, padló, akcent, víz, ambient fény, köd) a `ZoneConfig` mezőkben élnek; a renderer ezekből állítja elő a hangulatot.
- A boltoszobák a README szerint a 6., 11., 16. és 21. szinten nyílnak.

#### 2.1.2 Térképméret és szobaszám

A pályagenerátor `game/core/dungeon_generator.py`:

- `WIDTH = 60`, `HEIGHT = 44` csempe: **60 × 44 = 2640 csempe** szintenként (1 csempe = 1 világegység = `TILE = 32` px a logikai síkon).
- `ROOM_COUNT_RANGES`: zónánkénti szobaszám-tartomány; a `ROOM_COUNT_FACTOR = (1.25, 1.50)` faktor szélesíti a tartományt.
- `SPECIAL_ROOM_TYPES`: a különleges szobatípusok 18 elemű listája (a részletek a 2.2 fejezetben).
- `BOSS_ARENA_MIN`: főnök-arénák minimális méretei.

A generátor kulcsrészletei a forrásból:

{{GREP:game/core/dungeon_generator.py:^WIDTH|^HEIGHT|ROOM_COUNT_RANGES|ROOM_COUNT_FACTOR|SPECIAL_ROOM_TYPES|BOSS_ARENA_MIN|lush = |room_scale = |0\.12|0\.08|0\.01|0\.02|chance = }}

#### 2.1.3 A generálás lépései és feltételei

A szintgenerálás determinisztikus, seed-vezérelt folyamat (`DungeonGenerator`, `game/core/dungeon_generator.py`). A generátor átfogó doktrínája a modul docstringjében és a generátor függvényeiben olvasható:

{{GREP:game/core/dungeon_generator.py:^def |^    def |seed|rng\b|DungeonGenerator\(}}

A generálás fő elemei (a kódból és a README-ből):

1. **Szobák és folyosók:** `ROOM_COUNT_RANGES` által adott számú szoba, `1–2` folyosó-ajtóval; falak, padlók, oszlopok (`PILLAR`), törmelék (`RUBBLE`), lépcsők (`STAIRS`).
2. **Szintérzések / különleges szintek:** 10% „dús” (lush) szint (`rng.random() < 0.10`), 5% nagy termű szint (`rng.random() < 0.05`, `room_scale = rng.uniform(1.5, 2.0)`), 2% gyógykút-szint (`rng.random() >= 0.02` ág).
3. **Terep:** víz (`WATER`, `WATER_TILES`), láva (`LAVA`, a Démoni Csarnokokban és a Törp Metropoliszban), szakadék (`CHASM`) a szakadékos szinteken/szobákban, magas növényzet (30%-os rejtőzködés a README szerint; a kódban 20% és 45% esélyek a bokrokra).
4. **Csapdák:** zónánkénti súlyozott tábla, depth-kapuzva (`chance = weight / total weight`); a csapadtípusokat a `game/data/traps.py` adja (lásd 2.3.5).
5. **Ellenségek:** a zóna `monsters` súlytáblájából súlyozott választás; 12% eséllyel **elit** (`elite=rng.random() < 0.12`); főnök- és speciális szobák külön spawnokkal.
6. **Loot:** szoba- és ládatartalom, előre fejlesztett fegyverek (`UPGRADE_CHANCES`), a padlón biztos fejlesztési tekercs minden páratlan szinten (1., 3., 5., …), 8% esély láda-upgrade tekercsre (`rng.random() < 0.08`), **1% Mimic esély** láda helyén (`mimic=rng.random() < 0.01`), 2 Erő itala minden 5. szinten a szintkulccsal nyitható zárt ládában.
7. **Főnök-arénák:** a `BOSS_FLOORS` szerinti szinteken dedikált aréna-generálás (`_build_boss_arena`/hasonló); a boss osztályok (`game/bosses/*`) a csata során saját mechanikát futtatnak.
8. **Átjárók:** felfelé (`up`) és lefelé (`down`) vezető lépcsők; a végleges főnök (Yog-Dzewa) legyőzése után a 26. szinten a győzelem/felfelé vezető kapu logikája (`FINAL_BOSS_DEFEATED` jelző a mentésben).

A `DungeonGenerator` osztály és a generátor fő belépési pontja:

{{CLASS:game/core/dungeon_generator.py:DungeonGenerator}}

{{GREP:game/core/dungeon_generator.py:def generate|def _generate|return level|level\.seed|seed =|Level\(}}

#### 2.1.4 Átjárók, lépcsők, szintváltás

- A `Level` osztály (`game/core/world.py`) tárolja a csempéket (`STAIRS`, `DOOR`, `WATER`, `CHASM`, `LAVA` stb.), a felfedezettséget, a fáklyákat és a szint állapotát.
- A `game.py` kezeli a szintváltást: a lépcsőre lépés/ interakció (`E`) a következő szintre visz; a `FLOOR_STATE` sorok a mentésben perzisztens szintállapotot biztosítanak (megölt ellenségek, élő szörnyek HP-ja és pozíciója, kinyitott ládák, átkutatott kupacok, csapdák, ajtók, tetemek).
- A `helper/seed_map_viewer.py` a seed-alapú térképnéző eszköz (`--seed`), amely ugyanazzal a generátorral építi fel a szinteket és anomáliákat keres (`_reachable`, `find_anomalies`).

A `game/core/world.py` `Level` osztályának kiemelt részei:

{{GREP:game/core/world.py:class Level|STAIRS|CHASM|WATER|LAVA|def tile|def passable|def in_bounds|FOV|LOS|torch|floor_state|floor_key}}

A szintváltás és a mentés kapcsolódó sorai a `game.py`-ban:

{{GREP:game/game.py:floor|stairs|FLOOR_STATE|save_game|load_game|new_game|switch_floor}}
