### 2.4 Ládák (`Chests`), zsákmány (`Loot`) és tárgygenerálás

#### 2.4.1 A halmok típusai (`Heap.Type`)

A földön lévő tárgyak `Heap` objektumokban vannak; a `Heap.Type` enum dönti el, hogyan néznek ki és hogyan nyithatók:

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Heap.java:60:145}}

A teljes `Heap.open(Hero)` metódus (láda-nyitás, zárt láda kulccsal, kristályláda, sír, csontváz, maradványok):

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Heap.java:open}}

#### 2.4.2 A szintenkénti tárgy- és ládagenerálás (`RegularLevel.createItems`)

A `RegularLevel.createItems()` a legfontosabb loot-gyökér: eldob 3/4/5 tárgyat 60%/30%/10% eséllyel (`Random.chances(new float[]{6, 3, 1})`), majd mindegyikhez sorsol egy `Heap.Type`-ot `Random.Int(20)` alapján:

- `0` → `SKELETON` (csontváz; átkozott tárgy esetén kísérteties);
- `1..4` → `CHEST`, de `MimicTooth.mimicChanceMultiplier()` mellett némi eséllyel `Mimic` (a komment szerint alap mimic esély 1/20, a láda 4/20, és minden +1x mimic-arány 25%-os mimik-esélyt ad);
- `5` → `CHEST`, de 1. mélység felett `Mimic.spawnAt`;
- egyébként → `HEAP`.

Továbbá: ha a tárgy ereklye és `Random.Int(2) == 0`, vagy fejleszthető és `Random.Int(4 - level()) == 0`, akkor 1/10 × `MimicTooth.mimicChanceMultiplier()` eséllyel **GoldenMimic** lesz, különben `LOCKED_CHEST` arany kulccsal (`GoldenKey(depth)`). A metódus ezen kívül kezeli a fáklyákat (DARK kihívás), a csontváz-maradványokat (`Bones.get()`), a `DriedRose` szirmokat, a `Cached Rations` talentet, a kalauz-oldalakat (`GuidePage`), a dokumentumokat és más speciális dropokat.

A metódus teljes forrása:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createItems}}

#### 2.4.3 Limitált dropok (`Dungeon.LimitedDrops`)

A `Dungeon.LimitedDrops` enum tartja nyilván a korlátozott számban kieső tárgyakat és forrásokat. Az enum és a hozzá tartozó segédfüggvények:

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:100:340}}

A kulcs-szabályok a segédfüggvényekből:

- `posNeeded()` — erő-potion: **2 db / 5 mélység**; a drop két szintenként történik (1–2 és 3–4), 50% eséllyel korábban.
- `souNeeded()` — fejlesztőtekercs: **3 db / 5 mélység**, esély `Random.Int(5 - floorThisSet) < souLeftThisSet`.
- `asNeeded()` — arcane stílus: **1 db / 5 mélység**, esély `Random.Int(5 - floorThisSet) < asLeftThisSet`.
- `enchStoneNeeded()` — bűbáj-kő: 2. vagy 3. fejezetben, 1/8 esély szintenként (`Random.Int(9 - floorsVisited) == 0`).
- `intStoneNeeded()` / `trinketCataNeeded()` — 1–3. mélységen, esély `Random.Int(4 - depth) == 0`.
- `labRoomNeeded()` — laboratórium szoba fejezetenként a 3. vagy 4. mélységen (fele-fele eséllyel).

#### 2.4.4 A tárgygenerátor (`Generator`)

A `Generator.Category` enum írja le a kategóriákat és a „pakli” (deck) rendszert: minden kategóriának `firstProb`/`secondProb` értéke van (két pakli, amelyek között a generátor vált), egyes kategóriáknál `defaultProbs` és `defaultProbs2` (váltakozó súlytáblák), valamint a súlyok csökkennek a kihúzott elemekkel. Az ereklyék (`ARTIFACT`) nem állnak vissza: egy futásban minden ereklye legfeljebb egyszer kerülhet elő.

{{GEN:generator_core}}

A tárgy-generálás kategóriáinak forráslistája (osztálynevek és súlyok) a `Generator.java` `static` blokkjában található; a `Category` enum és a súlytáblák teljes szövege fent olvasható. A `floorSetTierProbs` (szintcsoport szerinti tier-esélyek, 1–5. tier, a táblázat sorai a `depth / 5` szerint):

| Szintcsoport (floorSet) | T1 | T2 | T3 | T4 | T5 |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | 75 | 20 | 4 | 1 |
| 1 | 0 | 25 | 50 | 20 | 5 |
| 2 | 0 | 0 | 40 | 50 | 10 |
| 3 | 0 | 0 | 20 | 40 | 40 |
| 4 | 0 | 0 | 0 | 20 | 80 |

#### 2.4.5 Tárgytípusok, kategóriák, súlyok

A teljes tárgykatalógus (minden `items/` alatti osztály, őse és kulcsmintái):

{{GEN:item_catalog}}

A `items/` alatti fájlok kiemelt sorai (tier, ár, súly, sebzés, sebzéshatár, töltet, időtartam, RNG):

{{GEN:item_facts}}

#### 2.4.6 Tárgy-példányosítás: `Item.random()`, átok, fejlesztés, azonosítás

- Minden `Item` leszármazott felüldefiniálhatja a `random()` metódust: ez állítja be a véletlen szintet/fejlesztést, átkot (`cursed`), a fegyverek és páncélok esetében a `level`-t és a `cursed` zászlót.
- A `Generator.random()` a kategória kiválasztása után `Reflection.newInstance(itemCls).random()` hívással hozza létre a tárgyat; az egzotikus potion/tekercs átalakítást az `ExoticCrystals.consumableExoticChance()` esély vezérli.
- A fejlesztés (`upgrade`), az átok (`cursed`) és a szint (`level`) kezelése az `Item`, `EquipableItem`, `Weapon`, `Armor` osztályokban történik; a `RegularLevel.createItems()` a `toDrop.level()` értéket használja a zárt ládás esélyhez.
- Az azonosítás (`ItemStatusHandler`, `Potion.initColors()`, `Scroll.initLabels()`, `Ring.initGems()`) a `Dungeon.init()`-ben inicializálódik: minden futásnál véletlen szín/címke/ékkő-hozzárendelés történik a potionöknek, tekercseknek és gyűrűknek.

Az `Item.random()` és a fegyver/páncél alapstatisztikák forrása:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Item.java:random}}

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Item.java:cursed|upgrade\(|level\(|quantity|Random\.}}

#### 2.4.7 Ellenség-dropok, egyéb zsákmányforrások

- A szörnyek `loot()` metódusa adja a halálukkor eső tárgyat; a `Mob.loot()` és a `Mob.createLoot()` a `actors/mobs/Mob.java`-ben van.
- A `Generator.random()` (deck) mellett `Generator.randomUsingDefaults()` is létezik: ez a súlytáblákat mindig alapértékkel használja (pl. fűből kieső magoknál), hogy a szintgenerálás determinisztikus maradjon.
- A kereskedők (`ShopRoom`), a speciális szobák (`TreasuryRoom`, `StorageRoom`, `SecretHoardRoom`, `ArmoryRoom`, `CryptRoom`, `StatueRoom` stb.), a küldetések és a `Bones` (előző játékos maradványai) szintén fix vagy sorsolt lootot adnak.

A `Mob` loot-kezelése a forrásból:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Mob.java:loot|LimitedDrops|Random\.|drop\(}}
