## 6. XP, szintlépés, ölés-számláló és kasztok

### 6.1. XP-táblázat és szintlépés

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Maximum szint | `MAX_LEVEL = 30` | `Hero.MAX_LEVEL = 30` |
| Következő szint XP-igénye | `LEVEL_XP_PER_LEVEL = tuple(5 + level*5 for level in range(1, 30))`, azaz 10, 15, …, 155; kumulált `LEVEL_XP` tábla | `Hero.maxExp(lvl) = 5 + lvl * 5` |
| Ellenség XP | fix `ENEMY_XP` tábla, szorzó nélkül (pl. rat 1, gnoll 2, crab 3, piranha 3, skeleton 5, dm200 8, bat 9, succubus 12, scorpio 14, mimic 5) | `Mob.EXP` konstans (pl. Succubus 12, Tengu 20, Yog-Dzewa 50, YogFist 5, Piranha 0) |
| Yog-Dzewa | **0 XP**, nincs kulcsa az `ENEMY_XP`-ben | `EXP = 50` |
| Ölés-számláló | minden legyőzött ellenségnél `total_kills += 1` (`kills` property) | nincs ilyen számláló |
| Szintlépés-effekt | 5 ágú sárga csillag, 2 mp (`game/core/combat_engine.py` 233. sor körül) | ⟨SPD-nek nincs ilyen effektje⟩ |
| Kensai bónusz-pont | `2` pont a maszktól + `1` pont a 10/15/20/25/30. szinten (`PROFICIENCY_LEVEL_STEPS`), azonnali felugró ablakkal, kötelező elköltéssel | – (nincs Kensai alkaszt; SPD-ben „Kensai” csak Duelist altípusként létezik, más mechanikával) |

A saját szintlépés és az ölés-számláló (`game/core/player.py`, `game/core/combat_engine.py`):

{{GREP:game/core/player.py:LEVEL_XP_PER_LEVEL|PROFICIENCY_LEVEL_STEPS|total_kills|def level_up|def add_xp|def gain_xp}}
{{GREP:game/core/combat_engine.py:total_kills|def kills|star|level_up|LEVEL_XP}}

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/Hero.java:MAX_LEVEL|maxExp|earnExp|exp}}

### 6.2. Kasztok és alkasztok

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapkasztok | 4: harcos, koborlo, varazslo, zsivany (`HERO_CLASSES`, `CLASS_ORDER`, `DEFAULT_CLASS = "harcos"`) | 6: Warrior, Mage, Rogue, Huntress, Duelist, Cleric (`HeroClass`) |
| Alkasztok | 2, csak a harcosból: `gladiator`, `kensai` (`SUBCLASSES`, `parent = "harcos"`) | `HeroSubClass`: Gladiator, Berserker, Kensai, Freerunner, Assassin, Sniper, Warden, Warlock, Battlemage, Champion, Monk, Priest stb. |
| Alkaszt-választás | Tengu-maszk (10. szint, fix drop); végleges választás; füst-effekt; azonnali frissítés inventory-ban, bal oldali kiírásban és mentésben | `TengusMask.choose(HeroSubClass way)` → `Talent.initSubclassTalents(curUser)`, `GLog.p(Messages.get(this, "used"))` |
| Gladiátor kombó | `COMBO_STEP = 3`, `COMBO_TIMEOUT = 7.5` mp, 7 kombó (cleave, clobber, slam, parry, shockwave, crush, execution), `1..7` gombok, `..X` számláló, 3 sikeres ütésenként új kombó | nincs 7,5 mp-es kombórendszer |
| Kensai | páncél/sisak tiltva (`AC = 0`), piros `X` és figyelmeztetés, 2 pont a maszktól + 1 pont a 10/15/20/25/30. szinten, `Kezdő`..`Nagymester` rangok, kötelező azonnali elköltés | `Kensai` alkaszt más mechanikával (fegyver-tulajdonságok, talentek) |
| Kai képesség | `10 mp` aktív, `75 mp` CD, `windup = 0.10`, vörös `KAI!!!` felirat, vörös fegyverizzás, fegyver felső sebzéshatára | nincs `Kai` képesség |
| Képességek | `ABILITIES` 13 képesség; `CLASS_ABILITIES` kasztonként | kaszt-specifikus talentek és tárgyak |

A saját kaszt- és alkaszt-definíciók (`game/data/classes.py`, `game/data/items.py`, `game/core/player.py`):

{{GREP:game/data/classes.py:.+}}
{{LINES:game/data/items.py:540:575}}
{{LINES:game/core/gladiator.py:1:90}}

A Kensai és Kai részletei (`game/core/player.py`, `game/data/abilities.py`, `game/core/combat_engine.py`):

{{OWN:game/core/player.py:ac_eff}}
{{OWN:game/core/player.py:proficiency_bonus}}
{{GREP:game/data/abilities.py:".*kai.*":?|status_duration|cooldown}}
{{GREP:game/core/combat_engine.py:KAI|kai|has\("kai"\)}}

Az SPD Tengu-maszk és kasztrendszer:

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/TengusMask.java:1:130}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/HeroClass.java:enum HeroClass|Warrior|Mage|Rogue|Huntress|Duelist|Cleric}}

### 6.3. Ölés-számláló és szintlépési effekt

| Elem | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Ölés-számláló | `total_kills`, minden ellenségnél +1 (`kills` property, `combat_engine.py`) | nincs |
| Szintlépési csillag | 5 ágú sárga csillag, 2 mp | nincs |

{{LINES:game/core/combat_engine.py:228:270}}
