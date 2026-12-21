### 2.6 Minden random esemény és esély (`RNG`, százalékok, súlyozások, dobások)

#### 2.6.1 A véletlengenerátor és a kockadobás motorgája

A szabályok és a kockadobások a `game/core/dice_and_rules.py`-ban vannak. A `DiceRoller` seedelhető, minden dobás bekerül a `Combat Logba` (`history`, legfeljebb 400 bejegyzés, 200 felett fele levágva), és a `d20`, `roll(count, sides, bonus)`, `roll_dice(Dice)`, `roll_notation("NdM+K")`, `chance(probability)` metódusokat kínálja. A `chance(p)` `rng.random() < p`.

A teljes `dice_and_rules.py` fő részei (fejléc, kocka, szabályok):

{{LINES:game/core/dice_and_rules.py:1:120}}

{{CLASS:game/core/dice_and_rules.py:DiceRoller}}

#### 2.6.2 Szabályképletek és esélyek

- **Statmód:** `ability_mod(S) = floor((S − 10) / 2)`.
- **AC (AD&D, kisebb a jobb):** `effective_ac(base=10, armor_mod, dex_bonus, misc) = base + armor_mod − dex_bonus + misc`.
- **Támadásdobás:** `natural = d20`; `total = natural + STR_hit_mod + prof_bonus + misc_bonus`; THAC0 módban `threshold = THAC0 − AC`, „ascending” módban `threshold = 20 − AC`; `hit = total >= threshold`; `crit = natural == 20`; `fumble = natural == 1`; `nat20_auto_hit` és `nat1_auto_miss` a `DEFAULT_RULES`-ból.
- **Sebzés:** `roll_damage(roller, dice, str_mod, weapon_mod, buff_mod, crit, crit_multiplier=2, flat_dr, resist_pct, min_damage=1)`:
  - `count = dice.count * (crit ? crit_multiplier : 1)` (kritikusnál a kockák duplázódnak),
  - `raw = max(min_damage, kockadobás + str_mod + weapon_mod + buff_mod)`,
  - `after_dr = max(0, raw − flat_dr)`,
  - `resist = clamp(resist_pct, 0.0, 0.95)`,
  - `final = max(0, floor(after_dr * (1 − resist)))`.
- **Mentődobás:** `saving_throw(dc, save_bonus, stat_mod)`: `total = d20 + save_bonus + stat_mod`, siker ha `total >= dc`.

A teljes szabálykód a `dice_and_rules.py`-ban olvasható (III. kötet); a fő konstansok:

{{GREP:game/core/dice_and_rules.py:^MAX_LEVEL|^LEVEL_XP|^STAT_KEYS|^DEFAULT_STATS|^BASE_AC|^def ability_mod|^def effective_ac|^def attack_roll|^def roll_damage|^def saving_throw|^def xp_for_next_level|^def level_for_xp}}

#### 2.6.3 Harci esélyek a gyakorlatban

- **Kritikus találat:** `natural == 20` esetén; a sebzéskockák duplázódnak (`crit_multiplier = 2`).
- **Természetes 1:** automatikus mellé (`nat1_auto_miss`).
- **Képességek garantált kritikussal:** Harcos „Erőteljes csapás”, Zsivány „Orvtámadás”, Gladiátor „Zúzás”/„Kivégzés” (`force_crit=True`).
- **Képesség-találatok:** Varázsló „Varázslövedék” sosem téveszt; a Kóborló „Célzott lövés”, a Vadászjel +3 AC a célpontnak.
- **Mentődobásos fél sebzés:** Láncvillám (ÜGY), Yog-Dzewa lézer (ÜGY), csapdák/telegraphok.

A harci motor kiemelt esély- és sebzésszámítási sorai:

{{GREP:game/core/combat_engine.py:effective_ac|attack_roll|roll_damage|saving_throw|crit|chance|rng\.random|rng\.uniform|rng\.choice|try_status|damage_multiplier}}

#### 2.6.4 A játék saját esélykonstansai

| Esemény | Konstans / forrás | Érték |
| --- | --- | --- |
| Fejlesztett fegyver loot esélye | `items.UPGRADE_CHANCES` | +1: 10%, +2: 3,0%, +3: 1,0% (mélység-bónusszal) |
| Átok esély | `items.CURSE_CHANCE` | 7% (0,07) |
| Átok plafon | `items.MAX_CURSE` | 3 (`!curse1..3`) |
| Fejlesztési plafon | `items.MAX_UPGRADE` | 20 |
| Mimic-láda | `dungeon_generator.py` | 1% (`rng.random() < 0.01`) |
| Elit szörny | `dungeon_generator.py` | 12% (`rng.random() < 0.12`) |
| Láda upgrade tekercs | `dungeon_generator.py` | 8% (`rng.random() < 0.08`) |
| Dús szint | `dungeon_generator.py` | 10% |
| Nagy termű szint | `dungeon_generator.py` | 5% (`room_scale` 1,5–2,0) |
| Gyógykút-szint | `dungeon_generator.py` | 2% |
| Magas növény rejtőzködés | README / `world.py` | 20% (a README 30%-ot említ; a kód szerinti érték a 2.3.4-ben) |
| Csontkupac wraith | README / `combat_engine.py` | 18% |
| Succubus teleport | `combat_engine.SUCCUBUS_BLINK_COOLDOWN` | 10 mp, 3–6 csempe |
| Succubus csábítás | `combat_engine.SUCCUBUS_CHARM_CHANCE` / `_DURATION` | 33%, 10 mp |
| Gladiátor kombó-ablak | `gladiator.COMBO_TIMEOUT` / `COMBO_STEP` | 7,5 mp / 3 találat |
| Kai időtartam / CD | `player.py` / `combat_engine.py` | 10 mp aktív, 75 mp cooldown |
| Boltoszintek | README / `game.py` | 6., 11., 16., 21. |
| Potion-súlyok | `items.POTION_SPAWN_WEIGHTS` | alap 8, felülírt kulcsokkal |
| Szín-loot táblák | `items.ZONE_LOOT`, `items.GEAR_POOLS` | lásd 2.4 |
| Zóna szörny-súlyok | `zones.ZONES[i].monsters` | lásd 2.1.1 |
| Nyelvi/seedly generálás | `dungeon_generator.py` `rng` | seedelt `random.Random` |

#### 2.6.5 Teljes RNG-audit

A IV/A függelék minden fájl minden RNG-jellegű sorát felsorolja 2 sor kontextussal. A legtöbb RNG-hívást tartalmazó fájlok:

{{GEN:rng_top_files}}

A `dungeon_generator.py` RNG-hívásai:

{{GREP:game/core/dungeon_generator.py:rng\.(random|uniform|choice|randint|shuffle|randrange)|chance}}

A `combat_engine.py` RNG-hívásai:

{{GREP:game/core/combat_engine.py:rng\.(random|uniform|choice|randint|shuffle|randrange)|chance|roll\(|d20}}
