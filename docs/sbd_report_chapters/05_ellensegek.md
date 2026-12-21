### 2.5 Ellenségek, minibossok és bossok

#### 2.5.1 A szörnyadatbázis (`game/data/bestiary.py`)

Minden ellenség egy `MonsterTemplate` (frozen dataclass): `key`, `name`, `sprite`, `hp`, `ac`, `thac0`, `speed`, `dice` (`Dice(count, sides, bonus)`), `windup`, `cooldown`, `reach`, `xp`, `color`, `damage_type`, `ranged`, `projectile_speed`, `status_key`, `traits`, `ai_kind`, `aggro_range`, `preferred_range`, `revive_delay`, `loot`, `gold`, `flat_dr`, `resist`, `fire_immune`, `scale`. A teljes tábla:

{{GEN:bestiary_table}}

A szörnyek mélység szerinti skálázása a `make_monster(key, x, y, floor, elite=False)` gyárban történik; a `Monster` osztály (`game/core/entities.py`) viszi a mozgást, ütközést, windupot és sebzést. Az ellenségek kiemelt forrássorai:

{{GREP:game/data/bestiary.py:def make_monster|floor|elite|scale|hp|xp|ENEMY_XP|RARE_VARIANTS|template}}

{{GREP:game/core/entities.py:class Monster|class Entity|windup|cooldown|aggro|elite|facing|hp|max_hp|team}}

#### 2.5.2 Spawn feltételek és esélyek

- **Zóna-súlyok:** minden zóna `monsters` listája `(kulcs, súly)` párokat tartalmaz (pl. Csatorna: rat 4, albino_rat 2, sewer_snake 3, gnoll 3, gnoll_exile 2, crab 2, hermit_crab 1, slime 3, caustic_slime 2, swarm_of_flies 2). A generátor súlyozottan választ.
- **Elit esély:** `elite=rng.random() < 0.12` (12%).
- **Ritka változatok:** `RARE_VARIANTS` (pl. `albino_rat`, `gnoll_exile`, `hermit_crab`, `caustic_slime`, `spectral_necromancer`, `armored_brute`, `dm201`, `senior_monk`, `acidic_scorpio`, `ripper` stb.).
- **Csapda-idézés:** a `summoning` csapda szörnyeket idéz.
- **Bossok:** a `BOSS_FLOORS` alapján; a bossok a `game/bosses/*.py` osztályaiban.
- **Feltámadó ghoulok:** a `ghoul` / `ghoul_dwarf` / `royal_ghoul` sablonok `traits=("undead", "ghoul", "revive")` és `revive_delay` (7–9 mp); a tetem E-vel vagy szentelt vízzel/tűzzel véglegesen megsemmisíthető.

A spawnokra és ritka változatokra vonatkozó forrásrészletek:

{{GREP:game/core/dungeon_generator.py:monster = make_monster|elite|_spawn|spawn_monster|RARE_VARIANTS|zone.monsters|weights}}
{{GREP:game/core/combat_engine.py:revive|ghoul|RARE_VARIANTS|elite|spawn_monster|make_monster}}

#### 2.5.3 Főnökök részletei

- **Goo (5. szint, 100 HP):** maró csapás; „Pump up” felfúvódó fekete test `!!!` jelzéssel, 2 csempés veszélyzóna, amely kilépéssel vagy a rálátás megszakításával megszakítható; vízben pontosan 1,25 mp-enként regenerál (2 HP/lépés); a Goo minta fekete, enyhén áttetsző (alpha 208), csak rálátással támad (max. 11 csempe). Forrás: `game/bosses/goo.py`; a `scale` és az aréna a `dungeon_generator.py`-ban.
- **Tengu (10. szint, 200 HP):** csak rálátással ébred; teleport, suriken, a 2. fázisban füstbombák és csontváz-idézés. Forrás: `game/bosses/tengu.py`. Halálakor fix drop: Tengu-maszk.
- **DM-300 (15. szint):** 4 sorrendben törhető kristály (a minimap az aktívat jelzi), a többi kristály és a mag 0 sebzést kap; omlás-körök földrengés-porttal, találatnál 2–5 mp kábultság. Forrás: `game/bosses/dm300.py`.
- **Törp Király (20. szint, 400 HP):** ghoul-idézés, a tetemek 8–9 mp után egyszer felkelnek, 4 fázis (75/50/25% HP), arénamozgás és gyorsuló csapások. Forrás: `game/bosses/dwarf_king.py`.
- **Yog-Dzewa (26. szint):** hatalmas szem a terem közepén; 3,2–6,6 mp-enként telegrapholt lézersugár (2,1 mp előrejelzés, 1→4 sugár a fázisokkal), falak blokkolják, ÜGY-mentés fél sebzést ad; 4 küszöb (75%, 50%, 25%, 15%) → Föld, Tűz, Sötétség, Éhség Ökle; amíg ököl él, a szem `damage_multiplier = 0.15`. A megőrzött követelmény szerint Yog-Dzewa **0.65-ös skálán** (`YOG_MODEL_SCALE = 0.65`) és **26 px-es illesztett hitboxszal** (`YOG_HITBOX_RADIUS = 26`) jelenik meg; XP-je 0. Forrás: `game/bosses/yog_dzewa.py`, `game/config.py`, `game/data/bestiary.py` (`ENEMY_XP`).

A főnök-osztályok kiemelt forrássorai:

{{GREP:game/bosses/goo.py:class |phase|HP|damage|regener|water|pump|!!}}
{{GREP:game/bosses/tengu.py:class |phase|teleport|shuriken|smoke|skeleton|mask|ranged|LOS}}
{{GREP:game/bosses/dm300.py:class |crystal|earthquake|stun|phase|order|damage|rock}}
{{GREP:game/bosses/dwarf_king.py:class |phase|summon|ghoul|haste|charge|damage}}
{{GREP:game/bosses/yog_dzewa.py:class |phase|fist|fists|laser|beam|damage_multiplier|0\.15|telegraph|scale|0\.65|radius|26|xp}}

A `YogDzewa` osztály forrása:

{{CLASS:game/bosses/yog_dzewa.py:YogDzewa}}

#### 2.5.4 Succubus

A `Succubus` a `TEMPLATES["succubus"]` sablonból készül (66 HP, AC 3, THAC0 16, sebesség 3,1, `Dice(2, 8, 2)`, XP 12, `scale=1.0` a sablon szerint). Viselkedése a `game/core/combat_engine.py`-ban:

- **Teleportálás:** `SUCCUBUS_BLINK_COOLDOWN = 10.0` — 10 másodperces egyéni visszaszámláló; a Succubus akkor teleportál a hőshöz, ha **3–6 csempe** távolságban látja (`_succubus_blink_spot`), és a teleport után lenullázza a saját timerét.
- **Csábítás:** teleportáláskor `SUCCUBUS_CHARM_CHANCE = 0.33` (33%) eséllyel a hőst `charm` státusz éri `SUCCUBUS_CHARM_DURATION = 10.0` mp-ig; ezalatt a hős **nem tud közelharci fegyverrel sebezni az adott Succubuson** (a `charm_timer` a Succubuson van nyilvántartva, tehát csak arra az egy példányra vonatkozik); `_charm_hero()` a naplóba is ír.
- A sablon szerint a Succubus a Démoni Csarnokok (21–25. szint) zónába tartozik (súly 3).

Forrásrészletek:

{{LINES:game/core/combat_engine.py:50:65}}

{{GREP:game/core/combat_engine.py:SUCCUBUS_|blink|_charm_hero|charm_timer|succubus}}

{{GREP:game/core/status.py:charm|Charm|SUCCUBUS}}

{{GREP:game/core/player.py:charm|blocked|melee_block|charm_timer}}

- **Megjelenés:** a Succubus 3D modellje a `game/render3d/succubus_model.py`; a megőrzött követelmények szerint nincs szárnya és farka, kék haja, két fehér szeme, szürkésebb bőre, fekete ruhája van, nagy mellekkel, és a karok nem mennek a mellek közé. A modell forrása és a hozzá tartozó ellenőrző kép (`docs/succubus_voxel.png`).

{{GREP:game/render3d/succubus_model.py:def |wing|tail|hair|eye|skin|dress|cloth|breast|arm|blue|white|grey|gray|black|assert}}

#### 2.5.5 Piranha (pirája)

A `piranha` sablon: 18 HP, AC 9, THAC0 20, sebesség 3,1, `Dice(1, 4, 1)`, `status_key="bleed"`, `traits=("beast", "aquatic")`, `loot=("meat",)`, `scale=0.85`.

A megőrzött szabályok a kódban:

- **Csak vizes blokkon:** a pirája csak `WATER` csempén tartózkodhat/mozoghat.
- **1 blokk támadási táv:** a `reach` a sablonban 1,0 (a specifikáció szerint 1 blokk).
- **Nincs szárazra követés:** ha a hős kijön a vízből, a pirája nem követi a szárazföldre.
- **Sült hús drop:** a `loot=("meat",)` és a hús sütési logikája (`game/data/items.py`, `combat_engine.py`).

Forrásrészletek és teszt:

{{GREP:game/core/combat_engine.py:piranha|aquatic|WATER|water|meat|sült}}
{{GREP:game/data/bestiary.py:piranha|aquatic}}
{{LINES:tests/test_piranha_water.py:1:120}}

#### 2.5.6 Ghoul-mechanika és XP

- A ghoul-tetemek 7–9 mp után egyszer felkelnek a HP 60%-ával; az `E` interakció, a szentelt víz vagy tűzveszélyzóna véglegesíti; a másodszor megölt ghoul (`revive_count = 1`, `is_permanently_dead = True`) nem hagy új tetemet.
- **XP:** `ENEMY_XP` tábla a `game/data/bestiary.py`-ban; a Yog-Dzewa XP-je a követelmény szerint **0**. A táblázat a 2.5.1-ben látható.

{{GREP:game/core/combat_engine.py:revive_count|is_permanently_dead|revive_delay|xu|xp\b|kills|kill_count}}
