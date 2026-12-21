### 2.2 Szobák (`Rooms`) és belső elrendezés

#### 2.2.1 Szobatípusok és generálás

A szobák a `game/core/dungeon_generator.py`-ban épülnek fel. A különleges szobák típuslistája (`SPECIAL_ROOM_TYPES`) 18 elemből áll; a README „A 18 különleges szobatípus” fejezete és a teszt (`tests/test_special_rooms.py`) ugyanezt a készletet fedi le. A generátor forrása szerint a speciális szobatípusok mélység szerinti ablakban jelennek meg:

{{GREP:game/core/dungeon_generator.py:SPECIAL_ROOM_TYPES|special_room|_place_special|window|_build_special|def _room|room_type=}}

A speciális szobák generálásának docstringje és ablaka a forrásból:

{{LINES:game/core/dungeon_generator.py:45:75}}

{{GREP:game/core/dungeon_generator.py:The type window walks|SPECIAL_ROOM_TYPES\[}}

#### 2.2.2 A szobaépítés szabályai

- **Szobaszám:** zónánként `ROOM_COUNT_RANGES[zone.key]` (1.25–1.50 faktorral kiszélesítve), zónánként 9–13 szoba (`ZoneConfig.room_count`: sewers 9, prison 10, caves 11, dwarven 11, hell 13, final 5).
- **Elrendezés:** téglalap alakú szobák a 60×44-es rácson, folyosókkal összekötve; a generátor több „compact” méretaránnyal próbálkozik (`for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48)`), amíg a szobák elférnek.
- **Ajtók:** szobánként 1–2 folyosó-ajtó (`DOOR`); az ajtók nyithatók/csukhatók (`game/core/world.py`, `game.py`), csukva elzárják a látóteret.
- **Oszlopok:** `PILLAR` csempék zóna-konfiguráció szerint (`ZoneConfig.pillars`), a drow/dwarven és final zónákban kiemelten.
- **Speciális tartalom:** boltoszoba (6., 11., 16., 21. szint), kút, szobrok, könyvtár, csapdás szobák, kincsesláda-szobák, szakadékos szobák, Mimic-láda (1%), gyógykút-szint (2%).
- **Börtön-specialitás:** a 6–10. szinten csontvázak és különleges pályák (a README „Börtön (6–10. szint) és különleges pályák” szakasza, `tests/test_balance_update.py`, `tests/test_special_rooms.py`).
- **Törp Város (16–20. szint):** szőnyegek, szobrok, könyvtár és tűz (`tests/test_seed_dwarven_garden.py`).
- **Díszítés:** fáklyák, indák, vízesések, alga/moha, törmelék; a magas növényzet rejtőzködést ad (`tests/test_dressing_rules.py`).

A barkácsolás és a díszítés, valamint a speciális szobák segédfüggvényei:

{{GREP:game/core/dungeon_generator.py:def _build_|def _place_|def _fill_|def _decorate|def _carve|def _connect|def _door|def _room_loot|def _populate}}

A dungeon-generátor teljes függvény- és osztálylistája:

{{GEN:function_index}}

#### 2.2.3 Szobák és a főnök-arénák

- **Goo (5. szint):** a `game/bosses/goo.py`; a méreg/Goo-minta és a veszélyzóna a boss-osztályban.
- **Tengu (10. szint):** `game/bosses/tengu.py`; teleport, suriken, füstbombák, csontváz-idézés.
- **DM-300 (15. szint):** `game/bosses/dm300.py`; 4 kristály sorrendben, omlás-körök.
- **Törp Király (20. szint):** `game/bosses/dwarf_king.py`; ghoul-idézés, 4 fázis.
- **Yog-Dzewa (26. szint):** `game/bosses/yog_dzewa.py`; lézer telegraph, 4 ököl.

A `tests/test_boss_arenas.py` és `tests/test_bosses.py` ellenőrzik az arénákat és a fázisokat.
