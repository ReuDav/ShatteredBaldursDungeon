## 2. Harci és támadási RNG

### 2.1. Találati dobás összehasonlítása

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Képlet | `attack_roll`: `d20 + erő_mód + jártasság + fegyver_bónusz ≥ THAC0 − effektív_AC` | `Char.hit()`: `acuRoll = Random.Float(attackSkill)`, `defRoll = Random.Float(defenseSkill)`; találat, ha `acuRoll >= defRoll` |
| Természetes 20 / 1 | `nat20_auto_hit = True`, `nat1_auto_miss = True` (`DEFAULT_RULES`) | Nincs természetes 1/20 szabály |
| Plafon | `Player.accuracy_pct()` 5%–95% közé vágja a kijelzett esélyt | Nincs 95%-os plafon; `INFINITE_ACCURACY = INFINITE_EVASION = 1_000_000`, „az infinite evasion veri az infinite accuracy-t” |
| Módosítók | THAC0-ból, STR-módból, jártasságból, fegyverbónuszból | Bless ×1,25, Hex ×0,8, Daze ×0,5, `ChampionEnemy.evasionAndAccuracyFactor()`, `AscensionChallenge`, talentek, `accMulti`, `RingOfAccuracy` / `RingOfEvasion` |
| Kritikus | `crit_multiplier = 2` (kockák duplázása); Kensai jártasság kritikus esélye az ütéskörben `min(0.5, crit_chance)` | Külön kritikus-rendszer a fegyverektől/buffoktól (pl. `Weapon` / `Char.crit()`), nem a `Char.hit()` része |

A saját találati dobás (`game/core/dice_and_rules.py`):

{{OWN:game/core/dice_and_rules.py:attack_roll}}

A jártasság és a plafon (`game/core/player.py`):

{{OWN:game/core/player.py:accuracy_pct}}
{{OWN:game/core/player.py:proficiency_crit_chance}}

Az SPD találati dobása (`Char.hit()`):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Char.java:hit}}

Az SPD sebzés- és pontosítás-számítása (`Hero.attackSkill`, `Hero.evasion`):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/Hero.java:attackSkill}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/Hero.java:defenseSkill:1}}

### 2.2. Sebzés és védelem

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapképlet | `roll_damage`: kockadobás `Dice(n, sides, bonus)` + képesség-/fegyver-bónusz; kritikusnál a kocka duplázódik | `Char.attack(enemy, dmgMulti, dmgBonus, accMulti)` és `damage()`: véletlen bázis + szorzók, majd `drRoll()` kivonás |
| Páncélvédelem | `flat_dr` lapos levonás; utána `resist` százalékos csökkentés `min(0.95, …)` plafonnal | `drRoll()` = `NormalIntRange(0, Barkskin.currentLevel(this))`; a páncélzés részben kitérés (`defenseSkill`) |
| Sebzésminimum | `max(1, …)` | `max(1, …)` a `Char.damage()`-ben |
| Felső sebzéshatár | `Kai` (10 mp aktív): felső határ = `count*sides + bonus + damage_bonus + bonus_damage + marked_bonus` | Nincs `Kai`; szorzók: Fury ×1,5, PowerOfMany ×1,25, BeamingRay ×1,3 + 0,05×talent, Weakness ×0,67, ScrollOfChallenge ×0,67, AuraOfProtection ×0,9−0,1×talent, MeditateResistance ×0,2, StoneOfAggression (boss) ×0,5, YogDzewa ×0,5, Vulnerable ×1,33 |

{{OWN:game/core/dice_and_rules.py:roll_damage}}
{{OWN:game/core/dice_and_rules.py:saving_throw}}

Az SPD `drRoll()` és `Char.attack()`:

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Char.java:drRoll}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Char.java:attack}}

### 2.3. Státuszok és debuff-esélyek

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapmódszer | `try_status(target, key, dc=13, stat="CON")` → `saving_throw(d20 + bónusz + stat_mód ≥ 13)`; mentés esetén nincs hatás | Nincs d20 mentődobás; buffok saját `Random.Float()` eséllyel vagy ellenállással (`Char.resist`, immunitás, pl. Succubus immunis `Charm`-ra) |
| Méreg-őr | `poison` ellen +5 mentésbónusz, ha `poison_ward` | – |
| Élőholt | `undead` ellen `poison`/`bleed` nem hat | – |
| Succubus csábítás | 33% (`SUCCUBUS_CHARM_CHANCE = 0.33`), 10 mp (`SUCCUBUS_CHARM_DURATION = 10.0`), csak az adott Succubus közelharci támadását tiltja | `Random.Int(3) == 0` (33,3%), `Charm.DURATION/2 = 5 mp`, `Charm.DURATION = 10f`, `ignoreNextHit = true` |
| Succubus teleport | 10 mp-es periódus (`SUCCUBUS_BLINK_COOLDOWN = 10.0`), 3–6 csempe közötti távolságból, 24 próba, 0,9–1,8 csempe sugarú helyre | `blinkCooldown = Random.IntRange(4, 6)` (kör), `Random.element(candidates)` a jelöltek közül |
| Succubus sebzés | `Dice(2, 8, 2)` | `damageRoll` = `NormalIntRange(25, 30)`; páncél `drRoll() + NormalIntRange(0, 10)` |
| Succubus HP / XP | 66 HP, AC 3, THAC0 16, XP 12 | 80 HP, XP 12 |

A saját `try_status` és a Succubus-RNG (`game/core/combat_engine.py`):

{{LINES:game/core/combat_engine.py:66:90}}
{{OWN:game/core/combat_engine.py:try_status}}
{{OWN:game/core/combat_engine.py:_update_succubi}}
{{OWN:game/core/combat_engine.py:_succubus_blink_spot}}

Az SPD Succubus teljes forrása:

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Succubus.java:30:155}}
