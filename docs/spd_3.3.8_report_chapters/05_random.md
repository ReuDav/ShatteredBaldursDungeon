### 2.6 Minden random esemény és esély (`RNG` / valószínűségek / súlyozott választások)

#### 2.6.1 Az RNG-mag (`com.watabou.utils.Random`)

A játék minden véletlenszám-dobása a `Random` osztályon megy keresztül (`SPD-classes/src/main/java/com/watabou/utils/Random.java`). Fontos tulajdonságai:

- **Generátor-verem:** `ArrayDeque<java.util.Random>`; a verem teteje (`peekFirst`) az aktív generátor. A verem alja (a legelső, seed nélküli generátor) sosem kerülhet ki (`popGenerator` hibaüzenetet jelent, ha az utolsót próbálnák popolni).
- **Seed-keverés:** `pushGenerator(long seed)` esetén a seed a `scrambleSeed()` (MX3, Jon Maiga, CC0) hash-en megy át, hogy a hasonló seedek kimenetei ne mutassanak mintázatot.
- **Eloszlások:** `Float()` [0,1), `Float(min,max)` [min,max), `NormalFloat(min,max)` háromszög-eloszlás, `Int()`/`Int(max)`/`Int(min,max)`/`IntRange(min,max)` zárt intervallumú egész, `NormalIntRange(min,max)` (a középérték felé sűrűbb, `(Float()+Float())/2`), `InvNormalIntRange(min,max)` (a szélek felé sűrűbb), `Long()`, `Long(max)`.
- **Súlyozott választás:** `chances(float[])` és `chances(HashMap<K,Float>)` — a negatív súly 0-nak számít; ha az összeg ≤ 0, `-1`/`null`; `value = Float(sum)` egyenletes dobás az összsúlyon.
- **Kollekciók:** `index(collection)`, `oneOf(T...)`, `element(T[])`, `element(collection)`, `shuffle(List)`, `shuffle(int[])`, `shuffle(T[])`, `shuffle(U[], V[])` (páros keverés).

A `Random.java` teljes forrása:

{{LINES:SPD-classes/src/main/java/com/watabou/utils/Random.java:1:296}}

#### 2.6.2 Hol keletkeznek a fő esélyek

A `Builder`/`Painter` szintgenerálás, a szobák, a tárgyak, a szörnyek, a csapdák, a növények, a harc és a buffok mind a `Random`-ra támaszkodnak. A teljes lista a **IV/A függelék RNG-auditjában** fájlonként, 2-2 sor kontextussal található. Az alábbi táblázat a legtöbb RNG-sort tartalmazó fájlokat mutatja:

{{GEN:rng_top_files}}

#### 2.6.3 Harci véletlenek

- **Találati esély** (`Char.hit()`): a támadó `acuRoll = Random.Float(attackSkill) * módosítók` és a védő `defRoll = Random.Float(defenseSkill) * módosítók` dobását hasonlítja össze; `acuRoll >= defRoll` találat. A `Bless` (+25% mindkét dobásra), `Hex` (-20%), `Daze` (-50%), `ChampionEnemy.evasionAndAccuracyFactor()`, `AscensionChallenge.statModifier()`, a `BLESS` talent (+1%/+3% szövetségeseknél) és a `FerretTuft.evasionMultiplier()` módosítanak.
- **Sebzés** (`Char.attack()`): `damageRoll()` érték × `dmgMulti` + `dmgBonus`; további szorzók: `Fury` ×1.5, `Berserk.damageFactor`, `PowerOfMany` ×1.25 (BeamingRay ×1.3+0.05×talent), `Weakness` ×0.67, `ScrollOfChallenge` aréna ×0.67, `AuraOfProtection` ×0.9-0.1×talent, `MeditateResistance` ×0.2, `Endure` faktorok, `StoneOfAggression` fele sebzés (Yog-Dzewa ellen még felezve).
- **Páncél**: `drRoll()` az SPD-ben `Random.NormalIntRange(0, Barkskin.currentLevel(this))` plusz a felszerelés/glyph védelme; a `Vulnerable` debuff ×1.33 a páncél levonása után.

A `Char.hit()` és `Char.attack()` teljes forrása:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Char.java:hit:1}}

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Char.java:attack:1}}

#### 2.6.4 Szint- és tárgyesélyek

- **Szintméret és elrendezés:** `RegularLevel.builder()` 50-50% `LoopBuilder` / `FigureEightBuilder`; hurok-alak paraméterek `Random.Float(0f, 0.65f)` és `Random.Float(0f, 0.50f)`, illetve `Random.Float(0.3f, 0.8f)`.
- **Szobák:** `StandardRoom.chances[Dungeon.depth]` súlytáblák (2.2 fejezet); speciális és titkos szobák súlyozott választása (`SpecialRoom`, `SecretRoom`).
- **Csapdák:** `RegularLevel.nTraps()` = `Random.NormalIntRange(2, 3 + depth/5)`; típusaik a `trapClasses()`/`trapChances()` súlyokkal.
- **Tárgyak:** `RegularLevel.createItems()` `Random.chances({6,3,1})` a 3/4/5 tárgyhoz; `Random.Int(20)` a halomtípushoz; `Generator` súlytáblák és csökkenő paklik; egzotikus átalakítás `ExoticCrystals.consumableExoticChance()`.
- **Limitált dropok:** `Dungeon.posNeeded()`, `souNeeded()`, `asNeeded()`, `enchStoneNeeded()`, `intStoneNeeded()`, `trinketCataNeeded()`, `labRoomNeeded()` (2.4.3).
- **Szörnyek:** `MobSpawner` forgatókönyv, `addRareMobs` 2,5%, `swapMobAlts` 1/50, `mobLimit()` `Random.Int(3)`, második szörny esélye `Random.Int(4) == 0`.
- **Ládák:** `RegularLevel.createItems()` 1/20 csontváz, 4/20 láda + mimic esély, 1/20 mimic (a depth>1 mellett), 1/10 golden mimic fejleszthető/ereklye tárgy esetén.
- **Növények, csapdák, bájitalok, tekercsek, pálcák, gyűrűk, ereklyék:** mind saját súlytáblával/hatással rendelkeznek; a részletek a III. kötetben és a IV/A RNG-auditban.

#### 2.6.5 Az RNG-audit használata

A IV/A függelék minden `Random.`-hívást és minden esélyre/súlyra utaló azonosítót tartalmazó sort felsorol. Példa egy audit-szakaszra a `RegularLevel.java`-ből:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:Random\.}}

A többi fájl auditja a IV/A függelékben, a 2.6.2 táblázat szerinti sorrendben olvasható.
