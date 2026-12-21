### 2.1 Szintek (`Levels`, mélységek, zónák, térképméretek)

#### 2.1.1 A fő útvonal és a mellékágak

A `Dungeon.newLevel()` metódus dönti el a `depth` és `branch` alapján, hogy melyik `Level`-leszármazott példányosul. A teljes döntési fa a forrásból:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:newLevel}}

A fő útvonal (`branch == 0`) öt ötszintes fejezetből és a záró szintből áll:

| Mélység | Régió (fejezet) | Szintosztály |
| --- | --- | --- |
| 1–4 | Szennyvízcsatorna (Sewers), 1. fejezet | `SewerLevel` |
| 5 | Szennyvízcsatorna főnök | `SewerBossLevel` (Goo) |
| 6–9 | Börtön (Prison), 2. fejezet | `PrisonLevel` |
| 10 | Börtön főnök | `PrisonBossLevel` (Tengu) |
| 11–14 | Barlangok (Caves), 3. fejezet | `CavesLevel` |
| 15 | Barlangok főnök | `CavesBossLevel` (DM-300) |
| 16–19 | Város (City), 4. fejezet | `CityLevel` |
| 20 | Város főnök | `CityBossLevel` (Dwarf King) |
| 21–24 | Csarnokok (Halls), 5. fejezet | `HallsLevel` |
| 25 | Csarnokok főnök | `HallsBossLevel` (Yog-Dzewa) |
| 26 | Utolsó szint (Amulet) | `LastLevel` |

A mellékágak (`branch == 1`):

- **Bányászatszintek** (`MiningLevel`, mélység 11–14): a Kovács küldetéséhez tartozó bányászati terület.
- **Széf-szintek** (`VaultLevel`, mélység 16–19): a Kincstárnok/tolvaj-küldetés területe.

Minden más esetben `DeadEndLevel` jön létre (és a `DeadEndLevel`, valamint a `VaultLevel` nem számít „legeneráltnak” a `generatedLevels` nyilvántartásban).

Fontos segédfüggvények a `Dungeon` osztályból:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:bossLevel:1}}

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:shopOnLevel}}

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:scalingDepth}}

Vagyis üzlet (`ShopRoom`) a 6., 11. és 16. mélységen van (`shopOnLevel()`), főnökszint pedig minden ötödik mélység (5, 10, 15, 20, 25). A `scalingDepth()` a sebzés- és hatásszámítás mélység-skálázó értéke; a felszállási kihívás (AscensionChallenge) idején 26.

#### 2.1.2 Szintérzések (`Level.Feeling`)

A szintérzés a szint generálásakor sorsolódik, és a szoba-összetételre, a tárgyakra, a csapdákra és a spawnokra hat. Az enum a `Level.java`-ben:

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/Level.java:125:160}}

A `RegularLevel` a `Feeling.LARGE` esetén több standard és speciális szobát kér (`standardRooms(true)` × 1.5 felfelé kerekítve, `specials + 1`), a `Feeling.SECRETS` esetén egy extra titkos szobát, a `DARK` kihívás esetén fáklyát dob a szintre.

#### 2.1.3 Szintosztályok és fájljaik

Az alábbi táblázat a `levels/` csomag (szobák nélküli) összes Java-fájlját és kulcsmintáit sorolja fel:

{{GEN:level_catalog}}

A `levels/` alatti fájlok kiemelt sorai (randomizáció, spawn, csapda, átjáró, méret):

{{GEN:level_facts}}

#### 2.1.4 Átjárók, lépcsők, szintváltás

- A szintre lépés, a szint változása a `Dungeon.switchLevel(level, pos)` metódusban történik; a `LevelTransition` írja le a le- és felfelé vezető átjárókat (`LevelTransition.Type`).
- A `Chasm.heroFall()` a szakadékba esést az `InterlevelScene.Mode.FALL` móddal kezeli (lásd a 2.3 fejezetet).
- A `Dungeon.saveLevel()` menti a szintet; a `Dungeon.levelHasBeenGenerated(depth, branch)` ellenőrzi, hogy egy szint már kirajzolódott-e.
- A `Dungeon.seedForDepth(depth, branch)` a seed-ből determinisztikusan származtatja az adott mélység (és ág) generátor-seedjét: `lookAhead = depth + 30 * branch`, majd a seed-generátorból ennyi `Random.Long()` hívás után kapott érték.

#### 2.1.5 A szintgenerálás fázisai

A `RegularLevel` `build()` → `createMobs()` → `createItems()` → `createTraps()` fázisai, valamint a `Level.create()` hívási rendje adja a generálás rendjét. A `RegularLevel.initRooms()` állítja össze a szobák listáját:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:initRooms}}

- `standardRooms(feeling == LARGE)` és `specialRooms(...)` a régió-specifikus szintekben (`SewerLevel`, `PrisonLevel`, `CavesLevel`, `CityLevel`, `HallsLevel`) vannak felüldefiniálva.
- A `builder()` véletlenül `LoopBuilder` vagy `FigureEightBuilder` `Room` elrendezést választ (a `RegularLevel.builder()` forrása a 2.2 fejezetben).
- A csapdák száma: `nTraps() = Random.NormalIntRange(2, 3 + depth/5)`, a csapadtípusokat a szint osztálya adja meg (`trapClasses()` / `trapChances()`).
- A szörnyek száma: `mobLimit()`: 1. mélységen 0 (vagy 10, ha az Amulett megszerzése után), egyébként `3 + depth % 5 + Random.Int(3)`, `Feeling.LARGE` esetén ×1.33 felfelé kerekítve.
- Az 1. mélységen 8 előre meghatározott szörny jelenik meg (`createMobs()`).

---

### 2.2 Szobák (`Rooms`)

#### 2.2.1 A szobapakettek és öröklődés

A `levels/rooms/` alatt a szobák hat csoportba rendeződnek:

- `standard/` — standard szobák (több szoba, köztük az `entrance/` és `exit/` változatokkal).
- `connection/` — összekötő szobák (folyosó, hurok, labirintus, híd, járda, perem).
- `special/` — speciális szobák (üzlet, kincsestár, könyvtár, laboratórium, csapdás, mérgező gázas, szobor, áldozat stb.).
- `secret/` — titkos szobák (RatKing, kincs, kert, méhkas, fegyvertár, könyvtár, laboratórium stb.).
- `quest/` — küldetés-szobák (Kovács, Imp, MassGrave, RotGarden, RitualSite, Mine*).
- `sewerboss/` — a Goo főnök arénája (DiamondGooRoom, ThickPillarsGooRoom, ThinPillarsGooRoom, WalledGooRoom stb.).

A teljes katalógus méretekkel és kulcsmintákkal:

{{GEN:room_catalog}}

#### 2.2.2 A standard szoba típusának sorsolása

A `StandardRoom.createRoom()` a `chances[Dungeon.depth]` súlytáblából választ egy szobatípust, majd a `Room.setSizeCat()` a szoba méretkategóriáját állítja be. A `chances` tábla forrásból:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/standard/StandardRoom.java:createRoom}}

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/standard/StandardRoom.java:chances\[|new float\[\]\{|rooms\.put|static \{}}

#### 2.2.3 A `RegularLevel` szobaválasztási és elrendezési szabályai

- `initRooms()`: bejárat (`EntranceRoom.createEntrance()`) és kijárat (`ExitRoom.createExit()`); standard szobák darabszáma `standardRooms(Feeling.LARGE)`; nagy szinten ×1.5; speciális szobák `specialRooms(...)`, nagy szinten +1; a `PitRoom` speciális szobát a kód egy extra speciális szobával díjazza (`if (s instanceof PitRoom) specials++`).
- Titkos szobák: `SecretRoom.secretsForFloor(depth)`, `Feeling.SECRETS` esetén +1.
- `builder()`: 50-50% eséllyel `LoopBuilder` vagy `FigureEightBuilder`; a `LoopBuilder.setLoopShape(2, Random.Float(0f, 0.65f), Random.Float(0f, 0.50f))`, a `FigureEightBuilder.setLoopShape(2, Random.Float(0.3f, 0.8f), 0f)` paraméterekkel.
- Ha a builder `null`-t ad vissza, a ciklus újrapróbálja az elrendezést (`do { ... } while (rooms == null)`).

A `RegularLevel.builder()` forrása:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:builder}}

A speciális és titkos szobák kiválasztása:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/special/SpecialRoom.java:createRoom|chances|probs|initForRun|initForFloor|Store|restore}}

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/secret/SecretRoom.java:secretsForFloor|createRoom|chances|probs|initForRun|Random}}

#### 2.2.4 Szobák kiemelt forrássorai

{{GEN:room_facts}}
