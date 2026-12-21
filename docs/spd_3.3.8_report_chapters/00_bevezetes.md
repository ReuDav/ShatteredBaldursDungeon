## I. kötet — Bevezetés, módszertan és forrásfa-áttekintés

### 1.1 A jelentés tárgya és hatóköre

Ez a jelentés a **Shattered Pixel Dungeon 3.3.8** teljes helyi forráskódját dolgozza fel. A forráshely:

`C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata`

A jelentés célja, hogy a **Shattered Baldurs' Dungeon** fejlesztéséhez pontos, ellenőrizhető referencia legyen: milyen szintek, szobák, szakadékok, ládák, zsákmánytáblák, ellenségek, spawn-szabályok, véletlenesemények és alapmechanikák vannak a vizsgált forrásban, hol vannak ezek deklarálva (fájl, osztály, metódus, konstans), és hogyan működnek együtt.

A feldolgozás **statikus**: a generátor (`helper/generate_spd_source_report.py`) beolvassa a forrásfa minden fájlját, kinyeri a Java-struktúrát (csomagok, importok, típusok, enumok, mezők, metódusok sorintervallumai), az RNG-hívásokat, a `.properties` szövegkulcsokat, az eszközöket és hash-eket. A játék nem lett lefuttatva, és a forrásmappában semmilyen módosítás nem történt.

### 1.2 Forrásfa-összesítés

{{GEN:inventory_summary}}

{{GEN:colors_stats}}

A forrásfa gyökere egy Gradle-projekt több modullal:

- `core/` — a játék teljes Java-forrása (`com.shatteredpixel.shatteredpixeldungeon`), valamint az `assets/` erőforrások (szövegek, képek, hangok, betűtípusok).
- `SPD-classes/` — a közös motor-réteg (`com.watabou.noosa`, `com.watabou.utils`, OpenGL-segédek).
- `desktop/` — LWJGL asztali indító.
- `android/` — Android indító és erőforrások.
- `ios/` — iOS (RoboVM/Xcode) projekt és könyvtárak.
- `services/` — szolgáltatási réteg.
- `docs/`, `gradle/`, `build.gradle`, `settings.gradle`, `gradle.properties` — dokumentáció és build-konfiguráció.

### 1.3 A jelentés felépítése

- **I. kötet (ez a fejezet):** bevezetés, módszertan, forrásfa-összesítés, fogalmak.
- **II. kötet (tematikus fejezetek):** szintek, szobák, szakadékok, ládák és loot, ellenségek és spawnok, random események és esélyek, teljes játékműködés, valamint a Shattered Baldurs' Dungeon követelményeinek illesztése. A fejezetekben a leírást forrásszövegek (idézések) és generált táblázatok támasztják alá.
- **III. kötet (fájlonkénti forráskód-dokumentáció):** minden Java-fájl külön alfejezetben: metaadatok, típusok, enumok, mezők, metódusok, RNG-sorok és a teljes, sorszámozott forráskód.
- **IV. függelékek:** A) teljes RNG-audit; B) konstans- és enum-jegyzék; C) angol szövegkulcs-katalógus; D) teljes nyelvi erőforrás-tár (minden `.properties` fájl); E) eszközkatalógus; F) teljes fájljegyzék SHA-256 hash-ekkel; G) osztálytérkép és függőségi top-lista.

### 1.4 Alapfogalmak

- **Mélység (depth):** a fő útvonal szintszáma. A `Dungeon.newLevel()` a mélység alapján választ szintosztályt; a `branch` változó jelöli a mellékágat (0 = fő útvonal, 1 = küldetés-alszintek).
- **Szintcsoport (floor set / fejezet):** öt mélységből álló blokk (`depth / 5`), amely meghatározza a régiót, az ellenségforgatókönyvet és a tárgy tier-esélyeket.
- **Feeling:** szintérzés (`Level.Feeling`), amely módosítja a szoba-összetételt és a spawnokat (pl. LARGE, SECRETS, DARK, TRAPS, CHASM, WATER, GRASS).
- **RNG:** a `com.watabou.utils.Random` osztály. A játék generátor-veremet használ (`pushGenerator` / `popGenerator`), így a seedelt szintgenerálás és a futásidejű dobások elkülöníthetők.
- **Deck-rendszer:** a `Generator.Category` kategóriák súlytáblái csökkennek a kihúzott tárgyakkal, majd nullázódás után visszaállnak (kivéve az ereklyéket, amelyek egyediek).
- **Heap:** a földön/ ládában lévő tárgyhalom; típusa (`Heap.Type`) dönti el, sima kupac, láda, zárt láda, kristályláda, sír, csontváz vagy maradvány-e.

### 1.5 Megőrzött játékbeli követelmények (Shattered Baldurs' Dungeon)

A forrásfeldolgozás nem módosítja a projekt saját szabályait; a jelentés referenciaként használja őket, és a II.8 fejezet felsorolja, mely SPD-forráspontok kapcsolódnak hozzájuk:

- pontosan 4 kaszt; fegyver- és páncélfejlesztés legfeljebb +20-ig; drop/átokértékek +1..+3 vagy -1..-3;
- Succubus viselkedés és megjelenés (3–6 blokk távolságból 10 másodpercenkénti teleportálás a hőshöz, 33% csábítás debuff 10 másodpercig, ezalatt az adott Succubus közelharci fegyverrel nem üthető; nincs szárny és farok, kék haj, két fehér szem, szürkésebb bőr, fekete ruha, nagy mellek, karok nem mennek a mellek közé);
- lövésirány-szabály: sem a hős, sem az ellenségek ne lőjenek háttal;
- ellenség AI szakadék- és átlós szakadékblokk-kezelése, valamint távolsági találatra történő követése;
- Yog-Dzewa 0.65-ös skála és illesztett hitbox;
- Tengu-maszk viselkedése (min. 150 lap, nem pajzsszerű, jól látható fekete T vonal/kivágás, fix drop Tengu halálakor, nem jelenik meg a hősön, hátizsákból használható, végleges Gladiátor/Kensai választás, füst-effekttel eltűnik, azonnali frissítés inventory-ban, bal oldali kiírásban és mentésfájlokban);
- Gladiátor 7,5 mp-es kombórendszer (`1..7` shortcut gombok, `..X` számláló, 3 sikeres ütésenként új kombó);
- Kensai páncél-/sisaktiltás (`AC = 0`, piros `X` és figyelmeztetés, `2` pont a maszktól + `1` pont a `10.`, `15.`, `20.`, `25.` és `30.` szinten azonnali felugró ablakkal és kötelező elköltéssel, rangnevek `Kezdő` .. `Nagymester`);
- `Kai` képesség (10 mp aktív, 75 mp cooldown, kis pixeles ikon, vörös `KAI!!!` felirat, 10 mp-es vörös fegyverizzás, fejlesztett fegyver felső sebzéshatára);
- XP-táblázatok (1 -> 30. szint, ellenségek XP-je, Yog-Dzewa 0 XP), ölés-számláló +1 minden legyőzött ellenségnél, szintlépési 5 ágú sárga csillageffekt;
- finomított BG1 Horned Helmet (>= 200 lap, kisebb szarvak, látható arc);
- fegyverek dőlésszöge, kétkezes fegyverek kétkezes fogása/nagyobb mérete;
- pirája szabályai (csak vizes blokkon, 1 blokk táv, nincs szárazra követés, sült hús drop);
- szerkesztő/override kompatibilitás.

### 1.6 Jelölések a jelentésben

- A forráshivatkozások forrásmappához viszonyított útvonalak, például `core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/features/Chasm.java`.
- A `L123` alakú jelölés a fájl 123. sorát jelenti.
- A kódblokkok a forrás változtatás nélküli részletei; a sorokat a bal szélen sorszám követi (`1234| ...`).
- A táblázatokban a `–` azt jelenti, hogy a forrásban nincs ilyen érték; a hosszú kifejezések rövidítve jelenhetnek meg, a teljes szöveg a III. kötetben vagy a IV. függelékben megtalálható.

---

## II. kötet — Tematikus fejezetek
