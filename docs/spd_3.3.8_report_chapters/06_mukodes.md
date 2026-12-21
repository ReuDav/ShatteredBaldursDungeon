### 2.7 A teljes játék működésének áttekintése

#### 2.7.1 Fő játékhurok, körök és időkezelés

A játék körökre osztott, `Actor`-alapú. Az `actors/Actor.java` kezeli az actorok listáját, az akciópontokat (`energy`), a prioritásokat (`actPriority`) és a `TICK`-et. Minden actor a saját `act()` metódusában dönt, és `spend(idő)` hívással fogyaszt időt; a `GameScene` a renderelésért és a bemenetért felel.

Az `Actor.java` kulcsrészletei:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/Actor.java:TICK|energy|act\(|spend|PRIO|public static|process}}

A `GameScene` a fő jelenet (`scenes/GameScene.java`), amely a szintet, a sprite-okat, a HUD-ot, a hőst és a bemenetet kezeli. A `Dungeon` a globális állapot (hős, szint, mélység, ág, seed, arany, energia, kihívások, limitált dropok, küldetések).

#### 2.7.2 Harcrendszer

A `Char` osztály `attack()` metódusa (teljes forrás a 2.6.3-ban) és a `hit()` találati képlet adják a harc magját. A `Hero` felüldefiniálja az `attackSkill`, `defenseSkill`, `damageRoll`, `drRoll` metódusokat; a fegyverek (`Weapon`, `MeleeWeapon`, `MissileWeapon`), a páncélok (`Armor` és glyphjei), az enchantek és a buffok módosítják az értékeket. A távolsági fegyverek a `missiles/` alatt vannak; a lövedékek pályáját a `mechanics/Ballistica.java`, a kúp-alakú hatásokat a `mechanics/ConeAOE.java` számolja.

A `Hero.java` kiemelt sorai (támadás/védelem, szint, talentek):

{{GEN:hero_catalog}}

#### 2.7.3 Látómező, fény és térkép

- A `Level` tárolja a térképet (`Terrain[] map`), a `passable`, `losBlocking`, `solid`, `openSpace`, `flyable`, `heroFOV` tömböket.
- A `ShadowCaster` (`levels/features` / `mechanics/ShadowCaster.java`) számolja a látómezőt/árnyékot; a `Hero.viewDistance` alapértéke a szint `viewDistance`-e, fénybuffal (`Light.DISTANCE`) megnő.
- A `FogOfWar`, `DungeonTilemap`, `DungeonTerrainTilemap` és a kapcsolódó `tiles/` osztályok rajzolják a térképet.
- A `Level.Feeling` (pl. `DARK`) és a fáklyák (`items/Torch.java`) módosítják a látási viszonyokat.

A `Level.java` látómezőre/passzabilitásra vonatkozó sorai:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/Level.java:heroFOV|viewDistance|computeShadow|passable|flyable|openSpace|Terrain\.CHASM}}

#### 2.7.4 Kasztok, alkasztok, képességek, talentek

- Kasztok (`HeroClass`): Warrior, Mage, Rogue, Huntress, Duelist, Cleric (SPD 3.x). A `HeroClass` enum forrása:

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/HeroClass.java:1:220}}

- Alkasztok (`HeroSubClass`) és a hozzájuk tartozó `abilities/` (kaszt-páncélképességek) és `spells/` (Cleric-imák):

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/hero/HeroSubClass.java:1:160}}

A `HeroSubClass` és a `HeroClass` forrása mutatja a kaszt-specifikus neveket és az alkasztokat; a képesség-osztályok a `actors/hero/abilities/` alatt kasztonként külön mappában vannak (warrior, mage, rogue, huntress, duelist, cleric), a pap-imák pedig az `actors/hero/spells/` alatt.

- A talentek a `actors/hero/Talent.java`-ben vannak deklarálva (Talent-ek kasztonként és közös talentek, `CACHED_RATIONS`, `BLESS`, `BOUNTY_HUNTER`, stb.).
- A hős képességeit és a `Kai`-hoz hasonló egyedi mechanikákat a projekt saját kódja valósítja meg; az SPD referencia a `Hero`, `HeroSubClass`, `Talent`, `abilities/` és `buffs/` osztályaiban található.

#### 2.7.5 Buffok és állapotok

A `actors/buffs/` könyvtárban lévő összes buff (87 fájl):

{{GEN:buff_list}}

A buffok a `Buff.affect(char, Buff.class)` / `Buff.prolong(...)` hívásokkal kerülnek a karakterre, és a saját `act()`-jükben számolják az időtartamot (`spend(TICK)`), majd `detach()`-csal lejárnak. A `Char` a `buffs` kollekciójában tárolja őket, és a sebzés-, találat-, sebesség- és ellenállás-számításokban lekérdezi őket.

#### 2.7.6 Mentés és betöltés

A `Dungeon.saveGame(save)` és `Dungeon.saveLevel(save)` menti a teljes játékállapotot `Bundle`-be, majd a `FileUtils.bundleToFile()`-val fájlba. A mentés tartalmazza a seedet, a mélységet, az ágat, a hőst, a limitált dropokat, a küldetések állapotát, a special/secret szoba állapotát, a statisztikát, a jegyzeteket, a `Generator` paklikat, a generált szinteket, a potion/scroll/ring azonosítási állapotot, a következő actor-azonosítót és a jelvényeket.

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:saveGame}}

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:saveLevel}}

#### 2.7.7 Egyéb rendszerek (fájlonkénti áttekintés)

- **Főnökök és különleges szintek:** `levels/*BossLevel.java`, `levels/LastLevel.java`, `levels/LastShopLevel.java`, `levels/DeadEndLevel.java`.
- **Küldetések:** `actors/mobs/npcs/` (Ghost, Wandmaker, Blacksmith, Imp, RatKing), `levels/rooms/quest/`, `items/quest/`.
- **Csapdák:** `levels/traps/`; **növények:** `plants/`; **bájitalok:** `items/potions/` (brews, elixirs, exotic); **tekercsek:** `items/scrolls/` (exotic); **pálcák:** `items/wands/`; **gyűrűk:** `items/rings/`; **ereklyék:** `items/artifacts/`; **kövek:** `items/stones/`; **talizmánok:** `items/trinkets/`; **bombák:** `items/bombs/`; **élelmiszer:** `items/food/`; **táskák:** `items/bags/`; **kulcsok:** `items/keys/`; **spellek:** `items/spells/`; **fegyverek:** `items/weapon/` (melee, missiles, enchantments, curses); **páncélok:** `items/armor/` (glyphs, curses).
- **Journal / Bestiary / Notes / Badges / Statistics / Rankings:** a `journal/` csomag és a gyökér `Badges.java`, `Statistics.java`, `Rankings.java`, `GamesInProgress.java`.
- **UI:** `ui/`, `windows/`, `sprites/`, `effects/`, `scenes/`.
- **Kihívások:** `Challenges.java` (bitmaszkok: NO_FOOD, NO_ARMOR, NO_HEALING, NO_HERBALISM, NO_BLADES, NO_SCROLLS, DARKNESS, PHARMACOPHOBIA, BARBARIAN, SWARM_INTELLIGENCE, FAITH_IS_MY_SHIELD, FORBIDDEN_RUNES, HOSTILE_CHAMPIONS, ASCENSION stb. — a pontos maszkok a `Challenges.java`-ben).
- **Seed / napi játék:** `utils/DungeonSeed.java` (`TOTAL_SEEDS`), `Dungeon.daily`, `dailyReplay`, `SPDSettings` (beállítások).

A `Challenges.java` és a `Dungeon.LimitedDrops` teljes forrása a III. kötetben, illetve a 2.4.3-ban olvasható.
