### 2.3 Szakadékok (`Chasms`) és környezeti elemek / akadályok

#### 2.3.1 A szakadék tereptípus és kezelése

A szakadék a `CHASM` csempetípus (`game/core/dungeon_generator.py` importja a `world.py`-ból: `WALL, FLOOR, DOOR, WATER, WATER_TILES, STAIRS, PILLAR, RUBBLE, LAVA, CHASM`). A rá vonatkozó játéklogika több helyen oszlik el:

- **Pályagenerálás:** szakadékos szobák/minták a generátorban; a `ChasmRoom`-szerű logika a `game/core/dungeon_generator.py`-ban; a `ZoneConfig`-ban víz/láva van jelölve, a szakadék a zóna- és szoba-generálás része.
- **Mozgás / átesés:** a `game/core/entities.py` és a `game/core/combat_engine.py` kezeli; a hős szakadékba lépését a `chasm`-kezelés és a `levitation` státusz befolyásolja (lásd `tests/test_chasm_diamond_healing.py`).
- **Levitation:** a `Levitation` ital 20 mp-ig engedi átkelni a szakadék csempéken; ha a hatás szakadék fölött jár le, a hős fixen `0.5 * max_hp` sebzést kap, és a legközelebbi járható peremre kerül (God Mode / Ankh esetén nincs sebzés) — README „Italok” szakasz és `tests/test_levitation_mind_vision.py`.
- **Gyémántkamra / zuhanás:** a `tests/test_chasm_diamond_healing.py` a szakadék/zuhanás, gyémántkamra és ital-skálázás viselkedését rögzíti.

A szakadékra utaló kódsorok a forrásból:

{{GREP:game/core/dungeon_generator.py:CHASM|chasm}}
{{GREP:game/core/combat_engine.py:chasm|CHASM|levitat|fall}}
{{GREP:game/core/world.py:CHASM|chasm|CHASM_TILES|pit}}
{{GREP:game/core/entities.py:chasm|CHASM|levitat|movement_blocked|blocked}}

#### 2.3.2 Átlós szakadékblokk és az ellenség-AI

A megőrzött követelmények szerint az ellenség-AI nem léphet szakadékra, és **átlósan két szakadék közé sem** („átlós szakadékblokk”), továbbá távolsági találat után követnie kell a hőst. A vonatkozó kódrészletek:

{{GREP:game/core/combat_engine.py:diagonal|diag|chasm|CHASM|follow|pursu|last_hit|aggro|path}}
{{GREP:game/core/pathfinding.py:def }}

A `pathfinding.py` teljes forrása (A* útvonalkeresés a kattintásos mozgáshoz és az AI-hoz):

{{LINES:game/core/pathfinding.py:1:160}}

A kapcsolódó teszt:

{{LINES:tests/test_shot_direction_ai_yog.py:1:120}}

#### 2.3.3 Lövésirány-szabály

Sem a hős, sem az ellenségek nem lőhetnek háttal. A lövésirány és a célzás ellenőrzése a harci motorban és a játékos-irányításban történik; a szabályt a `tests/test_shot_direction_ai_yog.py` teszteli. A kapcsolódó kód:

{{GREP:game/core/combat_engine.py:shot_direction|facing|back|behind|lövedék|projectile|ranged|aim}}
{{GREP:game/core/player.py:facing|aim|ranged|shot|direction}}
{{GREP:game/core/entities.py:facing|aim|direction|facing_dir}}

#### 2.3.4 Környezeti elemek és akadályok

- **Víz:** `WATER` csempék; a víz lemossa a maró nyálkát és eloltja az égést; a pirája csak vizes blokkon él (lásd 2.5.5).
- **Láva:** `LAVA` a Démoni Csarnokokban és a Törp Metropoliszban; sebzés/égés a rálépőknek.
- **Magas növényzet:** rejtőzködés (20%/30% a README és a kód szerint), a csempe típusa és a `hiding`/észlelés logikája a `world.py`-ban és a `combat_engine.py`-ban.
- **Ajtók:** `DOOR`; nyitás/zárás (`E` vagy rálépés), csukva blokkolja a látóteret; a 3D modell 90 fokkal fordul a sarokpánt körül.
- **Csapdák:** a csempéken elhelyezett csapdatípusok (`game/data/traps.py`), a csapdák kiváltása, hatása és a mentődobások a `combat_engine.py`-ban.

A környezeti elemek és csapdák kiemelt kódsorai:

{{GREP:game/core/world.py:WATER|LAVA|DOOR|HIGH_GRASS|TALL_GRASS|trap|hazard|hiding}}
{{GREP:game/core/combat_engine.py:trap|TRAP|hazard|lava|WATER|water|campfire|pitfall}}
