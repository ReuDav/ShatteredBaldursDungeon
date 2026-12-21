## 0. Vezetői összefoglaló

Ez a riport a **Shattered Baldurs' Dungeon (SBD)** és a **Shattered Pixel Dungeon 3.3.8 (SPD)** közötti különbségeket írja le. A fő hangsúly a **véletlenszerűségen (RNG)** van: minden esély, százalék, súly, kockadobás, szorzó és véletlen döntés mellett ott van a másik játék megfelelője és a forráshely.

### 0.1. A két játék alapadatai

{{GEN:stats}}

### 0.2. A legfontosabb RNG-különbségek egy táblában

| Terület | Shattered Baldurs' Dungeon | Shattered Pixel Dungeon 3.3.8 |
| --- | --- | --- |
| RNG-motor | Python `random.Random`, szintenként külön seed (`derive_seed(seed, floor)` és XOR-elt dekorációs/módosító streamek) | `com.watabou.utils.Random` verem (push/pop), `Dungeon.seedForDepth(depth, branch)` = `Dungeon.seed + depth + 30*branch`, MX3 seed-keverés |
| Találati dobás | `d20 + támadóbónusz ≥ THAC0 − AC`; természetes 20 mindig talál, 1 mindig mellé | `Random.Float(attackSkill) >= Random.Float(defenseSkill)`; nincs fix 1/20 szabály |
| Találati plafon | Megjelenített esély 5%–95% közé vágva (`accuracy_pct()`) | Nincs 95%-os plafon; a `Char.hit()` nyílt intervallumú lebegőpontos dobást hasonlít össze (és `INFINITE_ACCURACY = 1_000_000`) |
| Kockák | Explicit `Dice(n, sides, bonus)` objektumok, kritikus = kockák duplázása (`crit_multiplier = 2`) | Nincs kockaobjektum; `Random.IntRange` / `Random.NormalIntRange` / `Random.Float` hívások adnak sebzést |
| Sebzésvédelem | Lapos `DR` levonás, utána ellenállás `min(0.95, …)` plafonnal | `drRoll()` = `NormalIntRange(0, Barkskin)`; százalékos szorzók külön buffokból |
| Mentődobás | `saving_throw`: `d20 + bónusz + stat_mód ≥ DC` (alap DC 13) | Nincs d20 mentődobás; státuszoknál `Random.Float()` esély vagy buff-specifikus ellenállás |
| Loot-generálás | Zónánkénti fix `ZONE_LOOT` és `GEAR_POOLS`, egy tárgy/zóna táblából, `rng.choice` egyenletes választás | Két kategória-pakli (deck) csökkenő súlyokkal, `Random.chances`, `floorSetTierProbs` szint szerinti eloszlás, `LimitedDrops` garanciák |
| Fejlesztés | `+0..+20` (`MAX_UPGRADE = 20`); véletlen előfejlesztés `+1` 10%, `+2` 3%, `+3` 1% (+ mélység-bónusz) | Nincs `+20` plafon; a fejlesztés többnyire `ScrollOfUpgrade`/`StoneOfEnchantment` útján történik |
| Átok | `CURSE_CHANCE = 0.07`, erősség `-1..-3` (`MAX_CURSE = 3`) | Logikai `cursed` kapcsoló (Weapon/Armor `random()` ágak: `Int(4)==0` majd `Int(5)==0`), nincs `-1..-3` érték |
| Ellenség-ritkaság | 2% ritka változat (`maybe_rare_variant`), fix 100% drop, HP-szorzó 1,8–2,3 | `swapMobAlts`: 1/50 (2%) exotikus változat (`RatSkull` szorzóval); `addRareMobs` 2,5% a 4./9./14./19. mélységen |
| Szörny-spawn | Zónánkénti súlytábla (`zone.monsters`), `randint` + 30 próba, elite 12% | `MobSpawner.standardMobRotation(depth)` fix forgatókönyv 1–26. mélységre, 30 próba, 8 tile látótávolság-tiltás |
| Csapdák | 3-tól 6-ig (max 2/terem), súlyozott, mélység szerint változó tábla (`weight * trend`) | `nTraps()` = `NormalIntRange(2, 3 + depth/5)` |
| Szakadék | Zónánkénti blob-szám: sewers 2–4, prison 1–2, caves 7–11, dwarven 2–3, hell 3–5, final 0 | `Chasm` feature; `heroFall` esés → `FALL` mód; `heroLand`: vérzés + `max(HP/2, NormalIntRange(HP/2, HT/4))` sebzés |
| Szörnyek száma | `_populate` zónatábla szerint; nincs `mobLimit` képlet | `mobLimit()` = 0 az 1. mélységen, különben `3 + depth%5 + Random.Int(3)` (LARGE ×1,33) |
| XP-tábla | 1→30. szint, `LEVEL_XP_PER_LEVEL = 5 + 5*szint`; Yog-Dzewa 0 XP, a `ENEMY_XP`-ben nincs kulcsa | `Hero.maxExp(lvl) = 5 + lvl*5`, `MAX_LEVEL = 30`; Yog-Dzewa `EXP = 50` |
| Kasztok | 4 alapkaszt + 2 alkaszt (Gladiátor, Kensai) a harcosból, Tengu-maszkkal | 6 alapkaszt (Warrior, Mage, Rogue, Huntress, Duelist, Cleric) + alkasztok |

### 0.3. Módszer

1. A saját játék Python-forrását AST-vel és sorszintű RNG-mintával dolgozza fel a generátor (`game/**`, `helper/**`, `tests/**`, `main.py`).
2. Az SPD 3.3.8 `core` és `SPD-classes` Java-forrását fájlonként, metódus- és sorszinten olvassa be.
3. A kézi fejezetekben minden állítás mellett ott van a fájl és a függvény/metódus neve; a függelékekben a teljes RNG-audit és a kulcsfontosságú kódrészletek szerepelnek.
4. A riport **statikus**: a két forrás adott állapotát hasonlítja össze. Futásidejű összehasonlító mérés nem készült.
