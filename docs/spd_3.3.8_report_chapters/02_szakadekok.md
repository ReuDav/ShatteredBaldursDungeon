### 2.3 Szakadékok (`Chasms`) és környezeti akadályok

#### 2.3.1 A szakadék mint tereptípus és mint osztály

A szakadék a `Terrain.CHASM` tereptípus (a `levels/Terrain.java`-ben deklarálva), a viselkedését a `levels/features/Chasm.java` osztály írja le. A `Chasm` valósítja meg a `Hero.Doom` interfészt (a halál okának szövegéhez). A teljes osztály forrása:

{{LINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/features/Chasm.java:1:177}}

Fő viselkedési elemek:

- **`heroJump(hero)`**: megerősítő ablakot (`WndOptions`) mutat („Ugrás a szakadékba?”), csak 0,2 másodperc után fogadja el a választ; ha a hős közben elmozdult (`Dungeon.hero.pos != heroPos`), nem történik ugrás.
- **`heroFall(pos)`**: `jumpConfirmed = false`, zuhanás hang (`Assets.Sounds.FALLING`), `Level.beforeTransition()`, majd `InterlevelScene.mode = FALL` és váltás az `InterlevelScene`-re. Ha a szakadék egy `WeakFloorRoom` szobában van, `InterlevelScene.fallIntoPit = true` és a `DISTANT_WELL` landmark törlődik.
- **`heroLand()`**: ha a hősnek `ElixirOfFeatherFall.FeatherBuff`-je van, a `processFall()` kezeli (nincs sebzés). Egyébként: `PixelScene.shake(4, 1f)`, `Cripple.DURATION` hosszú bénítás, majd a **vérzés és azonnali sebzés képlete**:
  - `Bleeding.set(Math.round(hero.HT / (6f + (6f * (hero.HP / (float) hero.HT)))), Chasm.class)` — a vérzés erőssége a hős maximális HP-jából és aktuális HP-arányából számol.
  - `hero.damage(Math.max(hero.HP / 2, Random.NormalIntRange(hero.HP / 2, hero.HT / 4)), new Chasm())` — a zuhanási sebzés legalább az aktuális HP fele, és a `NormalIntRange(HP/2, HT/4)` normál-eloszlású értékkel nő.
  - A forrás kommentje szerint: a hős 66% HP-nál 50% eséllyel vérzik el, és 25% HP alatt kezd azonnali halálveszély fennállni.
- **`mobFall(mob)`**: ha a szörny él, `Trap.HazardAssistTracker` buffot kap, majd `mob.die(Chasm.class)`; a sprite `fall()` animációt játszik.
- **`Falling`** (belső Buff, `VFX_PRIO`): a következő `act()`-ben meghívja a `heroLand()`-t.
- **`onDeath()`**: `Badges.validateDeathFromFalling()` és `Dungeon.fail(Chasm.class)`; a halálüzenet a `Messages.get(Chasm.class, "ondeath")`.

#### 2.3.2 Szakadék a szoba-generálásban

A szakadékos szobák és speciális esetek forrásfájljai:

- `levels/rooms/standard/ChasmRoom.java`, `ChasmBridgeRoom.java`, valamint `entrance/ChasmEntranceRoom.java`, `ChasmBridgeEntranceRoom.java`, `exit/ChasmExitRoom.java`, `ChasmBridgeExitRoom.java` — standard szakadékos szobák és hídváltozataik.
- `levels/rooms/special/WeakFloorRoom.java` — gyenge padló (a `WeakFloorRoom` alatt szakadék nyílik; a `Chasm.heroFall` ezt ismeri fel).
- `levels/rooms/special/PitRoom.java` — akna-szoba; a `RegularLevel.initRooms()` külön kezeli (`specials++`).
- `levels/rooms/secret/SecretChestChasmRoom.java` — titkos láda-szakadék szoba.
- `levels/rooms/bossroom?` — a főnöki arénák (pl. Goo boss zóna, Tengu, DM-300, Dwarf King, Yog-Dzewa) saját `Terrain.CHASM` mintázattal rendelkeznek.
- `Level.Feeling.CHASM` — a szakadékos szintérzés; a `Level` osztály és egyes régió-szintek módosítják a csapdák/terepek eloszlását ehhez.

A szakadékra hivatkozó összes Java-fájl és a találatok:

{{GEN:chasm_refs}}

#### 2.3.3 Átkelés, lebegés, teleportálás, ellenség-AI

- **Lebegés:** a `PotionOfLevitation` (`items/potions/PotionOfLevitation.java`) és a hozzá tartozó `Levitation` buff (`actors/buffs/Levitation.java`) teszi képessé a karaktert szakadék fölé lépni; a `ElixirOfFeatherFall` (`items/potions/elixirs/ElixirOfFeatherFall.java`) a zuhanás sebzésétől véd (`FeatherBuff.processFall()`).
- **Átkelés:** a `ChasmBridgeRoom`-ok és a `bridge`/`chasm` terepépítés (`levels/builders/`, `levels/painters/`) hidakat építenek a szakadék fölé.
- **Lökés/ teleportálás:** a szakadékba lökés (`Mob`/`Char` knockback, `WandOfBlastWave`, stb.) a `Chasm.mobFall` útvonalat használja; a teleportálás (`Teleportation`, `Blink`, `WandOfBlastWave`) nem célozhat szakadékba (a `Level` passable/flyable logikája szerint).
- **AI-elkerülés:** a szörnyek mozgatása a `PathFinder`-en és a `Mob.getCloser()`/`step` logikán keresztül történik; a `Char.Property.FLYING` (pl. denevérek, szellemek) a `flyable` tömb szerint léphetnek szakadékra, a nem repülő szörnyek nem. A `Level.passable`, `losBlocking`, `solid`, `openSpace` tömbök határozzák meg a mozgást.

A szint és a játékos látótere, valamint a terep-passzabilitás forrásrészletei:

{{GREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/Level.java:CHASM|passable\[|flyable|openSpace|solid\[|losBlocking|viewDistance}}

A `PathFinder` (mozgás, szomszédság) forrásrészletei:

{{GREP:SPD-classes/src/main/java/com/watabou/utils/PathFinder.java:NEIGHBOURS|public static|buildDistanceMap|distance|blocked|step}}

#### 2.3.4 Kapcsolódó projekt-szabályok

A Shattered Baldurs' Dungeon saját szabályai (a 2.8 fejezetben részletezve) az ellenség-AI-nál előírják a szakadék és az **átlós szakadékblokk** kezelését, valamint azt, hogy távolsági találat után az ellenség kövesse a hőst. A jelentés ehhez az SPD `PathFinder`, `Mob`, `Level` és `Chasm` forrásait adja referenciaként; a konkrét AI-szabályokat a projekt kódja valósítja meg.
