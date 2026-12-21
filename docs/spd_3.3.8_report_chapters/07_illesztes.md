### 2.8 Illesztés a Shattered Baldurs' Dungeon követelményeihez

Ez a fejezet összefoglalja, hogy a jelen jelentés mely forrásrészei szolgálnak referenciaként a Shattered Baldurs' Dungeon saját szabályaihoz. A felsorolt szabályok a projekt követelményei (nem az SPD viselkedése); a forráshelyek az SPD 3.3.8-ban található viselkedést mutatják, amelyhez a projekt saját implementációja igazodik vagy attól eltér.

#### 2.8.1 Kasztok és fejlesztés

- **Pontosan 4 kaszt:** SPD-ben 6 kaszt van (`actors/hero/HeroClass.java`: Warrior, Mage, Rogue, Huntress, Duelist, Cleric); a projekt 4 kasztot tart meg, ezért a `HeroClass`, `HeroSubClass`, `Talent`, `abilities/` és `spells/` forrásai adják a teljes kaszt-rendszer térképét.
- **Fegyver- és páncélfejlesztés +20-ig:** SPD `Item.level`, `Item.upgrade()`, `Weapon.upgrade()`, `Armor.upgrade()`; a `Item.java` `level` és `upgrade` logikája mutatja az alapmechanikát, a projekt felső határa +20.
- **Drop/átokértékek +1..+3 vagy -1..-3:** a `Item.random()`, `Weapon.random()`, `Armor.random()` és a `Heap`/`RegularLevel.createItems()` átoklogikája (`setHauntedIfCursed`, `cursed` mező) mutatja, hogyan állnak össze a szint- és átokértékek; a projekt ezt a saját ±1..±3 sávjára szűkíti.

#### 2.8.2 Succubus

- SPD forrás: `actors/mobs/Succubus.java` (teleportálás, elbűvölő/char medvéje hatások), `actors/buffs/Charm.java` (elbűvölés), `sprites/SuccubusSprite.java` (megjelenés).
- Projekt-szabályok: 3–6 blokk távolságból 10 másodpercenkénti teleportálás a hőshöz; 33% esély csábítás debuff 10 másodpercig, ezalatt az adott Succubus közelharci fegyverrel nem üthető; megjelenés: nincs szárny és farok, kék haj, két fehér szem, szürkésebb bőr, fekete ruha, nagy mellek, karok nem mennek a mellek közé.
- A Succubus a `MobSpawner.standardMobRotation` szerint a Halls (21–26) régióban és ritka szörnyként a 19. mélységen jelenik meg.

#### 2.8.3 Lövésirány

- Sem a hős, sem az ellenségek ne lőjenek háttal. SPD referencia: `mechanics/Ballistica.java` (lövedékpálya), `actors/hero/Hero.java` és a `MissileWeapon`/`Wand` osztályok célzáslogikája, valamint a `Char.attackSkill`/`Char.hit` és az ellenséges távolsági szörnyek (`Shaman`, `Guard`, `DM100`, `Eye`, `Scorpio`, `Necromancer`, `Warlock` stb.) támadáskódja.

#### 2.8.4 Ellenség-AI szakadék és átlós blokk

- SPD referencia: `levels/features/Chasm.java`, `levels/Level.java` (`passable`, `flyable`, `openSpace`), `SPD-classes/.../PathFinder.java`, `actors/mobs/Mob.java` (mozgás, `getCloser`, `step`), `actors/Char.java` (`attack`).
- Projekt-szabály: az AI ne lépjen szakadékra, se átlósan két szakadék közé; távolsági találat után kövesse a hőst.

#### 2.8.5 Yog-Dzewa

- SPD forrás: `actors/mobs/YogDzewa.java`, `actors/mobs/YogFist.java`, `levels/HallsBossLevel.java`, `sprites/YogDzewaSprite.java` (ha van).
- Projekt-szabály: 0.65-ös skála és illesztett hitbox; XP 0.

#### 2.8.6 Tengu-maszk

- SPD forrás: `actors/mobs/Tengu.java`, `items/TengusMask.java`, `levels/PrisonBossLevel.java`, `actors/hero/subclasses/` (Gladiator/Kensai alkasztok a `HeroSubClass.java`-ban: `GLADIATOR`, `KENSAI`).
- Projekt-szabályok: min. 150 lap, nem pajzsszerű, jól látható fekete `T` vonal/kivágás, fix drop Tengu halálakor, nem jelenik meg a hősön, hátizsákból használható, végleges Gladiátor/Kensai választás, füst-effekttel eltűnik, azonnali frissítés inventory-ban, bal oldali kiírásban és mentésfájlokban.

#### 2.8.7 Gladiátor és Kensai

- SPD forrás: `actors/hero/HeroSubClass.java` (GLADIATOR, KENSAI), `actors/hero/Talent.java`, `actors/buffs/Combo.java`, `actors/buffs/Kensai*.java`/`MonkEnergy.java`, `items/armor/`, `items/TengusMask.java`.
- Projekt-szabályok:
  - Gladiátor: 7,5 mp-es kombórendszer, `1..7` shortcut gombok, `..X` számláló, 3 sikeres ütésenként új kombó.
  - Kensai: páncél-/sisaktiltás (`AC = 0`, piros `X` és figyelmeztetés), `2` pont a maszktól + `1` pont a `10.`, `15.`, `20.`, `25.` és `30.` szinten azonnali felugró ablakkal és kötelező elköltéssel, rangnevek `Kezdő` .. `Nagymester`.
  - `Kai`: 10 mp aktív, 75 mp cooldown, kis pixeles ikon, vörös `KAI!!!` felirat, 10 mp-es vörös fegyverizzás, fejlesztett fegyver felső sebzéshatára.

#### 2.8.8 XP, ölés-számláló, szintlépési effekt

- SPD forrás: `actors/mobs/Mob.java` (`XP`, `exp`, `die`), `actors/hero/Hero.java` (`level`, `lvl`, `exp`, `EXP` táblák, `levelUp()`), `effects/Speck`/`LevelUp` effektek.
- Projekt-szabályok: XP-táblázatok 1 -> 30. szintig, ellenségek XP-je, Yog-Dzewa 0 XP; ölés-számláló +1 minden legyőzött ellenségnél; szintlépési 5 ágú sárga csillageffekt.

#### 2.8.9 Horned Helmet, fegyverek, pirája, szerkesztő

- **BG1 Horned Helmet:** SPD referencia `items/armor/` és `sprites/ItemSprite`/saját modellek; projekt-szabály: >= 200 lap, kisebb szarvak, látható arc.
- **Fegyverek dőlésszöge, kétkezes fogás/méret:** `items/weapon/melee/*` (kétkezesek: Greatsword, WarHammer, Glaive, Greataxe, Greatshield, Gauntlet, WarScythe), `melee/*.java` `DLY`, `RCH`, `tier`, `STR` értékei, valamint a projekt `game/render3d/models.py` modelljei.
- **Pirája:** SPD `actors/mobs/Piranha.java`, `actors/mobs/PhantomPiranha.java`, `levels/rooms/standard/AquariumRoom.java`, `levels/rooms/special/PoolRoom.java`; projekt-szabályok: csak vizes blokkon, 1 blokk táv, nincs szárazra követés, sült hús drop.
- **Szerkesztő/override kompatibilitás:** a projekt `ShatteredModelEditor.exe`, `ShatteredItemViewer.exe`, `ShatteredEntityViewer.exe`, `ShatteredFloorViewer.exe` és a `game/` override-rendszere; ezek a jelentés III. kötetéből nyerik az SPD-osztálynevek és mezők referenciáját.

#### 2.8.10 Hogyan használja a fejlesztő ezt a jelentést

1. Egy mechanika megértéséhez keresd meg a rendszer fejezetét a II. kötetben (2.1–2.7).
2. A pontos implementációhoz nyisd meg a megfelelő fájl alfejezetét a III. kötetben (metaadat + teljes forrás).
3. Esélyekhez és randomizációhoz használd a IV/A RNG-auditot és a 2.6 fejezetet.
4. Konstansokhoz a IV/B, szövegekhez a IV/C és IV/D, eszközökhöz a IV/E, fájljegyzékhez a IV/F, osztálytérképhez a IV/G függeléket.
