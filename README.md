# Shattered Baldurs' Dungeon

Natív, cross-platform (Linux + Windows) valós idejű 3D akció-RPG / dungeon
crawler 26 szinttel, öt főellenséggel, aktív szünettel (RTwP) és D&D / AD&D 2e
ihletésű kockadobásos harccal. A játék **valódi 3D térben** fut: perspektív,
felülnézetes követő kamera, részletes low-poly modellek, dinamikus
fáklyafény, vetett árnyékok és köd – GPU/OpenGL és külső motor nélkül. A
kőkeretes főmenü kasztválasztást, 3 mentési slotot és átállítható
billentyűkiosztást kínál. A játékban kattintásos mozgás (zöld kereszttel),
kattintásos loot/láda/csontkupac, felfelé és lefelé vezető 3D lépcsők,
valamint HUD- és játékmenü-mentés van.

![Shattered Baldurs' Dungeon – játék közben](docs/screenshot.png)

> **26 szint · 5 főellenség · 4 kaszt · valós 3D · Pygame · Python 3.10+**

## Tartalomjegyzék

1. [Futtatás](#1-futtatás)
2. [Irányítás](#2-irányítás)
3. [Architektúra](#3-architektúra)
4. [Főmenü, kasztok és mentés](#4-főmenü-kasztok-és-txt-mentés)
5. [Szabályok és képletek](#5-szabályok-és-képletek)
6. [Zónák, szintek és főellenségek](#6-zónák-szintek-és-főellenségek)
7. [Tesztek](#7-tesztek)
8. [Ismert korlátok / következő lépések](#8-ismert-korlátok--következő-lépések)

---

## 1. Futtatás

### Letöltés

Kész program Windowsra és Linuxra: [Releases](https://github.com/ReuDav/ShatteredBaldursDungeon/releases/latest).
Egyetlen fájl, benne a játék és minden eszköz; indításkor menüből lehet választani.
A változások a [CHANGELOG.md](CHANGELOG.md) fájlban vannak.

### Követelmények

* Python **3.10+** (tesztelt: 3.13.14)
* `pygame >= 2.5` és `numpy >= 1.24` (a `requirements.txt` tartalmazza)
* Linux vagy Windows, egér + billentyűzet

### Telepítés és indítás

**Windows** (Git Bash, PowerShell vagy cmd):

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

vagy egyszerűen: `run.bat`

**Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 main.py
# vagy: bash run.sh
```

Egyből a játék, menü nélkül: `python main.py --play`. Egy eszköz: `python main.py --tool items`
(`dojo`, `new-floor`, `floor`, `items`, `entities`, `icons`, `editor`, `weapon-fit`, `spawn-audit`).

Determinisztikus pálya: `python main.py --seed 4242`

Headless füstteszt (ablak nélkül): `python main.py --smoke-test`

### Exportálás natív futtatható fájlba (PyInstaller)

A játék **nem igényel szervert vagy böngészőt**; a PyInstaller a Pygame-et is
belecsomagolja. A buildet mindig azon az OS-en futtasd, amire szánod (nincs
cross-compile).

**Beépített GUI builder (ajánlott):**

```bash
python -m pip install pyinstaller
python helper/build_exe.py           # Tkinter felület
python helper/build_exe.py --check   # eszközök ellenőrzése
python helper/build_exe.py --build   # a közös program: játék + minden eszköz (ez a kiadás)
# Külön exék fejlesztéshez:
python helper/build_exe.py --build --target floor     # ShatteredFloorViewer
python helper/build_exe.py --build --target new_floor # ShatteredNewFloorViewer
python helper/build_exe.py --build --target dojo      # ShatteredDojo
python helper/build_exe.py --build --target weapon_fit # weapon_fit_harness
python helper/build_exe.py --build --target item      # ShatteredItemViewer
python helper/build_exe.py --build --target entity    # ShatteredEntityViewer
python helper/build_exe.py --build --target icon      # icon_viewer
python helper/build_exe.py --build --target editor    # ShatteredModelEditor
python helper/build_exe.py --build --target all       # minden exe (a new_floor is része)
python main.py --build-exe           # a játék belépési pontjáról
python main.py --build-viewers       # minden exe (target all)
```

Linuxos kiadás bármilyen rendszerről, Dockerrel (Linux Mint 20+, Ubuntu 20.04+):

```bash
bash helper/build_linux.sh            # ShatteredBaldursDungeon-linux.tar.gz
```

A futtatható fájlok mindig a **projekt gyökerébe** kerülnek:
`ShatteredBaldursDungeon(.exe)`, `ShatteredFloorViewer(.exe)`,
`ShatteredNewFloorViewer(.exe)`, `ShatteredItemViewer(.exe)`,
`ShatteredEntityViewer(.exe)`, `icon_viewer(.exe)`,
`weapon_fit_harness(.exe)` és `ShatteredModelEditor(.exe)`. A játék és a
szintnéző `build.log`/`error.log`,
a többi néző és az editor a saját `build_<név>.log` / `error_<név>.log` fájlját írja.

A builder **egyfájlos** futtathatót ír a **projekt gyökerébe**
(`ShatteredBaldursDungeon.exe`, Linuxon `ShatteredBaldursDungeon`), a teljes
`assets/` mappával és minden modullal együtt. A részletes, időbélyeges
PyInstaller-kimenet a `build.log`-ba, a külön hibajelentés (parancs, kilépési
kód, utolsó kimenet) az `error.log`-ba kerül; sikeres build után az
`error.log` törlődik. A GUI-n beállítható a fájlnév, az egyfájlos/one-dir mód
és a konzolablak. A builder futásidőben is helyesen oldja fel a projekt
gyökerét (`sys.frozen` / `sys.executable`), és PyInstaller hiányában
érthető hibaüzenetet ad a telepítési paranccsal.

**Windows (kézi parancs):**

```bat
pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name ShatteredBaldursDungeon ^
  --add-data "assets;assets" main.py
:: eredmény: dist\ShatteredBaldursDungeon\ShatteredBaldursDungeon.exe
```

Egyfájlos változat: `--onefile` (indulás lassabb, de egy `.exe`). A builder
ezt használja, és a `dist/` helyett a gyökérbe teszi a fájlt.

**Linux:**

```bash
python3 -m pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name ShatteredBaldursDungeon \
  --add-data "assets:assets" main.py
chmod +x dist/ShatteredBaldursDungeon/ShatteredBaldursDungeon
./dist/ShatteredBaldursDungeon/ShatteredBaldursDungeon
```

A PyInstaller a `pygame` hidden importokat automatikusan felismeri; a 3D
mesh-ek kódból épülnek. A teljes `assets/` mappa (portrék **és** a
`assets/audio/menu_theme.mp3` főmenü-zene) bekerül a buildbe a fenti
`--add-data` kapcsolóval. Kényelmesebb, platformfüggetlen buildhez ott van a
`build.spec`:

```bash
pyinstaller --noconfirm --clean build.spec
```

A spec `datas=[("assets", "assets")]` bejegyzése gondoskodik arról, hogy a
zene és a portrék Windows és Linux exportban is elérhetők legyenek; a játék
futásidőben a `sys._MEIPASS` alatt keresi őket. Portré vagy MP3 nélkül is
elindul: ilyenkor a procedurális portré, illetve néma főmenü jelenik meg.

**Build módok:** a kiadási (release) build a `python helper/build_exe.py --build`
parancs: egyfájlos, ablakos (`--windowed`), `--clean --noconfirm`, a `tkinter`
és az `unittest` modulok kizárva, a teljes `assets/` mappával. Hibakereséshez a
`python helper/build_exe.py --build --console` konzolablakos változatot készít.
A kimenet mindig a gyökér `ShatteredBaldursDungeon.exe`; a részletek a
`build.log`-ban vannak, és a build nem hagy teszt- vagy átmeneti fájlokat a
projektben (a PyInstaller munkakönyvtára a `build/pyinstaller/` alatt van).

### Külön 26 szintes néző, tárgynéző, ellenségnéző és ikonnéző (`helper/`)

- **`ShatteredFloorViewer`** (`helper/seed_map_viewer.py`,
  `helper/floor_viewer_main.py`): a meglévő valódi 3D spectator külön
  futtathatóként; mind az **1–26. szint** bejárható, szabad kamerával, élő
  ellenségmozgással és `Space` szünettel. Indítás forrásból:
  `python main.py --floor-viewer` vagy `python helper/seed_map_viewer.py`.
- **`ShatteredNewFloorViewer`** (`helper/new_floor_viewer_main.py`,
  `game/ui/new_floor_viewer.py`): interaktív, mind a **26 szintet** bejáró
  néző irányítható hőssel. A hős a normál játék gombjaival mozog, a lépcsőn
  és kattintással is közlekedik. A néző végtelen staminát és teljes
  sebezhetetlenséget ad (szörnyek, csapdák, grim csapda, szakadék, méreg és
  éhség ellen). Szintváltás: `[` / `]` (előző / következő), `Home` / `End`
  (1. / 26. szint), `J` + szint száma + `Enter` (ugrás), `H` (súgó), `Esc`
  (menü). Indítás forrásból:
  `python main.py --new-floor-viewer --seed 4242 --depth 12`; headless
  füstteszt: `python main.py --new-floor-viewer --smoke-test` vagy
  `ShatteredNewFloorViewer.exe --smoke-test --seed 4242 --depth 12`. Build:
  `python helper/build_exe.py --build --target new_floor`.
- **`ShatteredDojo`** (`helper/dojo_main.py`, `game/ui/dojo.py`):
  gyakorlóterem sérthetetlen szalma- és páncélos bábukkal, álló és mozgó
  céltáblával, mindent ingyen adó boltossal és sebzésmérő táblával.
  Billentyűk: `B` bolt, `V` kasztváltás, `U` fegyver +1, `N` bábuk páncélja,
  `R` mérés újra, `X` tábla ki/be. Forrásból: `python main.py --dojo`.
- **`ShatteredItemViewer`** (`helper/item_viewer.py`): **minden tárgy**
  (fegyverek, páncélok, pajzsok, dobófegyverek, italok, tekercsek, kulcsok,
  ételek, csapdák) valódi 3D mesh-e, középre igazítva. Bal egérgomb + húzás:
  forgatás bármely szögből; görgő: nagyítás; `←`/`→`: tárgy; `↑`/`↓`:
  kategória; **Automatikus forgatás** checkbox vagy `T`; `R`: alaphelyzet;
  `Esc`: kilépés. Indítás: `python main.py --item-viewer` vagy
  `python helper/item_viewer.py`; headless audit:
  `python helper/item_viewer.py --check`.
- **`ShatteredEntityViewer`** (`helper/entity_viewer.py`): **minden ellenség
  és NPC** valódi 3D mesh-e: az 5 boss (Goo, Tengu, DM-300, Törp Király,
  Yog-Dzewa), a boss-részek (négy ököl, kristály), a bestiárium összes
  szörnye és a boltos. Kategória- és entitásválasztó; bal egérgomb + húzás:
  forgatás bármely szögből; görgő: nagyítás; `←`/`→`: entitás; `↑`/`↓`:
  kategória; `1`–`5`: nézetek (elöl, oldal, hátul, 3/4, felül); `P`: talapzat;
  `B`: árnyék; `H`: hitbox; `G`: rács; `T`: automatikus forgatás; `R`:
  alaphelyzet; `Esc`: kilépés. Build:
  `python helper/build_exe.py --build --target entity`; headless audit:
  `python helper/entity_viewer.py --check` vagy
  `ShatteredEntityViewer.exe --check`.
- **`icon_viewer`** (`helper/icon_viewer.py`): **minden tárgy** (fegyverek,
  páncélok, pajzsok, dobófegyverek, bájitalok, tekercsek, ételek, kulcsok)
  `1–6` gyorssáv- és inventory-ikonja a játék saját
  `resolve_shortcut_icon` feloldójával, rácsvall. Kategóriaszűrő, keresősáv,
  `1/N` lapozás (csak a létező irányba mutató nyíllal), valamint a hiányzó
  vagy fallback ikonok piros figyelmeztető kerete. Egy tárgyra kattintva a
  nagyított előnézet mellett 48/32/24 px-es ikonméretek és állapot-tesztek
  láthatók (`+0..+20`, `-1..-3` átok, mennyiség, 30 s káosz narancssárga
  jelzés). Indítás: `python main.py --icon-viewer` vagy
  `python helper/icon_viewer.py`; headless audit:
  `python helper/icon_viewer.py --check`.

### Valódi 3D seed-nézegető (`helper/seed_map_viewer.py`)

```bash
python helper/seed_map_viewer.py --seed 4242
python helper/seed_map_viewer.py --check --seed 4242   # headless audit
python main.py --seed-viewer
```

- **Valódi 3D spectator:** a játék saját `Renderer3D`-jét és mesh-eit használja,
  a teljes 1–26. szintet élő szimulációval mutatja. A kamera szellem módban jár:
  bal húzás mozgat (falakon át), jobb húzás forgat, görgő zoomol, `WASD` a
  fókusz. `Space` bármikor megállítja/indítja az ellenségek mozgását.
- **Szintváltás és galéria:** `F`/`B` (vagy `←`/`→`) lapoz a 26 szint között,
  `G` kétoldalas (13+13) mini-térkép galériát nyit, kattintásra 3D nézet.
  `TAB` a seed beírása, `R` véletlen seed, `C` középre, `F12` kép mentése.
- **Minden elem:** valódi falak, ajtók/kapuk, szakadékok, gombacsokrok,
  aranyércek, szőnyegek, törp szobrok, könyvespolcok, állandó növényzet,
  láda/csonthalom, csapdák, fáklyák, boltos és élő ellenségek.
- **Gyanús helyek:** piros karikával és listával jelöli a lépcsőre került
  díszítést/treasure-t, a négy nyitott oldalú (rossz tájolású) ajtót, a keret
  nélküli ajtót, az ajtó előtti szobrot, az elérhetetlen lejáratot/blokkolt
  ajtót és az egymásra került tárgyakat. A `--check` mind a 26 szintet
  legenerálja és kiírja a találatokat.
- **Képernyőkép:** `F12` a `helper/screenshots/` mappába menti az aktuális
  nézetet (seed + szint a fájlnévben).

A mentések a játék melletti **`saves/`** mappába kerülnek (a projekt gyökere
forrásból, illetve az `.exe` mappája PyInstaller buildnél), így a mentés
hordozható a játékkal együtt:

* Windows: `C:\...\ShatteredBaldursDungeon\saves\slot1.sav` … `slot3.sav`
  (ha a játék `C:` meghajtón van, az útvonal `C:\`-vel kezdődik)
* Linux: `<játék mappa>/saves/slot1.sav` … `slot3.sav`
* Csak olvasható telepítésnél a program a felhasználói adatkönyvtár
  `saves/` mappájára vált vissza; mentéskor a teljes útvonal megjelenik a
  naplóban és a képernyő-üzenetben is.
* A `DOTEYE_SAVE_DIR` környezeti változó felülírja ezt a mappát; a fejlesztői
  tesztcsomag ideiglenes könyvtárra állítja, így nem migrál és nem töröl
  éles mentést.

A mentés **titkosított és aláírt konténer** (`SBDSAV=2` fejléc): a tartalmat
slotonként és nonce-onként levezetett kulcs (HMAC-SHA256 a játék mesterkulcsából)
rejti, a ciphertextet külön
HMAC-SHA256 aláírás védi. A fájlt csak a játék betöltési logikája tudja
visszafejteni. Ha egy `slotN.sav` sérült, csonkolt vagy kézzel átírt (az
aláírás nem egyezik), a rendszer **korruptként törli**, és egyértelmű üzenetet
ad a menüben, a naplóban és a képernyőn. A régi, nyílt `slot_N.txt` mentéseket
az első indítás egyszer automatikusan átemeli a titkosított formátumba.
`0 HP`-s (halott vagy haldokló) hőst nem lehet menteni, és ilyen mentés nem is
tölthető be.

### Platformfüggetlenségi szabályok betartása

* Minden fájl- és modulnév kisbetűs, az importok pontos kis/nagybetűvel
  egyeznek (Linuxon kritikus).
* Nincs `C:\...` vagy `/home/...` hardcode. A beállítások a platformkonvenciók
  szerint mentődnek:
  * Windows: `%APPDATA%\DungeonOfTheEye\settings.json`
  * Linux: `$XDG_DATA_HOME/dungeon-of-the-eye/settings.json`
    (alapból `~/.local/share/dungeon-of-the-eye/settings.json`)
  * A `DOTEYE_SETTINGS_DIR` környezeti változó másik mappába irányítja a
    `settings.json`-t; a fejlesztői tesztcsomag ideiglenes mappára állítja,
    így nem olvassa és nem írja felül a fejlesztői beállításokat.
* Nincs Windows-only API, `.exe`-függőség vagy külső szerver.
* Csak `pygame` + Python standard könyvtár.

---

## 2. Irányítás

| Bemenet | Művelet |
|---|---|
| `WASD` (átállítható) | folyamatos, ütközéskezelt mozgás |
| `Shift` (tartva, WASD mellett vagy kattintásos séta közben) | **futás**: 1,65× sebesség, fogyó staminával; kifulladva visszaáll sétára, gyalog/állva újratöltődik |
| `godmode` begépelve (játékmenetben) | **God Mode** be/ki: sebezhetetlenség, végtelen stamina, 999 sebzés |
| Bal/jobb egér a talajon | **kattintásos mozgás** A* útvonallal; a célon zöld kereszt |
| Jobb / középső egér **húzása** | 3D kamera forgatása: jobbra húzás jobbra (CW), balra húzás balra (CCW) (a rövid kattintás továbbra is mozgat/támad) |
| `Shift` + egérhúzás | a kamera eltolása a játékostól (pásztázás) |
| `V` (átállítható) vagy HUD `Követő`/`Szabad` gomb | kamera mód váltása egy gombbal, ugrásmentesen (a `yaw`, `pitch` és zoom megmarad) |
| dupla középső klikk | kamera gyors visszaállítása az alap-profilra (zoom, dőlésszög, nézőszög) |
| Kattintás ellenségre | közelről támadás, távolról odamegy és támad |
| Kattintás tárgyra / ládára / csontkupacra | odamegy, majd felveszi / kinyitja / átkutatja |
| `E` (átállítható) | közeli interakció: láda, csontkupac, tárgy, ghoul-tetem, valamint **ajtó nyitása/becsukása** (a bezárt ajtó újra elzárja a rálátást) |
| `F` (átállítható) | **célzás/támadás billentyűzetről**: a látott célpontra támad (szakadék közelében sem kattint félre); ha nincs célpont, eldobott tárgyat vesz fel – eldobott holmit kizárólag ez a gomb vesz fel |
| `G` (átállítható) | **tárgy eldobása** a hátizsákból a karakter elé a 3D pályára (a kurzor alatti tárgy, saját 3D modellel) |
| Kattintás a **minimapra** | **séta** a már felderített, fizikailag járható cellára; a célpont zöld keresztet kap a minimapon és a talajon is (nincs teleport; fekete vagy nem járható pontra nem indul el). **Elmevízió alatt** az élő ellenségek és a lépcsők akkor is megjelennek a minimapon, ha a csempéjüket még nem tártad fel (a lejárat a boss legyőzéséig rejtett marad); ez csak a jelöléseket tárja fel, a kattintásos séta továbbra is csak felderített, járható cellára indul. |
| Kamera | **követő módban** csillapított követés a hősre, mozgás- és harcirányú look-aheaddel, küszöbös holtzónával; **szabad módban** a játékos által húzott helyen marad, pályahatárral ütközés-ellenőrizve, és a hős 6 csempénél távolabbi elmozdulásakor visszatér követésbe |
| `Esc` → játékmenü | kamera mód, dőlésszög, zoom, egérérzékenység, zene és **minden billentyű átállítása** játék közben is |
| `1` | alap támadás a kurzor irányába |
| `2` | **1. kaszt-képesség** (Harcos: Erőteljes csapás; Kóborló: Célzott lövés; Varázsló: Varázslövedék; Zsivány: Orvtámadás) |
| `3` | **2. kaszt-képesség** (Pajzslökés / Csapda / Fagyhullám / Füstbomba) |
| `4` | gyógyital (a `max_hp` 45%-a, mélységgel enyhén csökkenő hatás; elállítja a vérzést) |
| `5` | **3. kaszt-képesség** (Csatakiáltás / Vadászjel / Láncvillám / Árnyéklépés) |
| `6` | szentelt víz (3d6 élőholtak ellen, ghoul-tetemek elpusztítása) |
| `7` | **ellenméreg ital** (méreg + maró nyálka eltávolítása, 30 mp védelem) |
| `Space` | **aktív szünet** (RTwP) |
| szünetben kattintás / 1–7 | parancs rögzítése; feloldáskor végrehajtás |
| `Q` | fegyvercsere (a hátizsákban lévő fegyverek között) |
| `E` | ghoul-tetem végleges megsemmisítése / közeli interakció |
| `I` | felszerelés / hátizsák ablak: forgatható hősmodell, 7 felszerelési slot, jobb oldali 5×6-os (5×30-as) rács drag-and-drop-pal; `G` eldobás |
| `K` | képességfa: szintlépésenként 1 pont (a Zsiványnál kész, lásd `docs/kepessegek/`) |
| `R` vagy HUD `Keresés` | keresés: két csempén belül (Zsivány: három) minden rejtett csapda és titkos ajtó előkerül; 2 mp és egy kis éhség az ára |
| `J` vagy HUD `Almanach` | almanach: a felfedezett tárgyak és a szintenkénti leletek |
| `L` | harci napló szűrője (Mind / Harc / Sebzés / Mágia / Boss / Zsákmány / Rendszer) |
| egérgörgő | 3D kamera sima zoom (min/max között) |
| `Ctrl` + egérgörgő | harci napló görgetése |
| kurzor a képernyő szélén | **képernyőszéli tolás**: bal/jobb a kamera jobb vektorán, fel/le az előre vektorán, pályahatáron belül |
| `F1` | súgó (képletekkel) |
| `F2` | debug overlay |
| `,` / `.` | 3D kamera forgatása balra (CCW) / jobbra (CW) — a `WASD`/nyilak a kamera nézetéhez igazodnak |
| `PageUp` / `PageDown` | 3D kamera zoom ki / be (kézi zoom azonnal érvényesül) |
| `Home` | sima visszatérés a játékosra és az alap-profilra (forgatás, dőlésszög, zoom) |
| HUD `Mentés` / `Menü` gomb | mentési slot választó (1–3, felülíráskor megerősítés) / játékmenü |
| `Esc` | játékmenü (folytatás, mentési slot választó, főmenü, kilépés), illetve overlay bezárása |
| `Esc` → `Kilépés a játékból`, vagy az ablak **X** gombja | megerősítő ablak minden módban: **Mégse / Játék mentése / Kilépés** (a mentés slotválasztót nyit, majd kilép) |
| Inventory jobb klikk | a kiválasztott tárgy eldobása a 3D pályára (visszavétel: `F`) |
| Beállítások → Billentyűkiosztás | minden fenti akció (mozgás, szünet, interakció, képességek, kamera, menü) átköthető és mentődik |

### Kamera-rendszer

- **Adaptív profilok menü nélkül:** szűk folyosón közelebb és laposabb dőlésszöggel, nagy/nyílt csarnokban és arénában finom távolodással és meredekebb felülnézettel; harcban finom fókusz a hős és az aktív célpont körül. A kamera `yaw` és `pitch` értéke külön van korlátozva (pitch 20–70°).
- **Kézi felülbírálás:** görgő, `PageUp`/`PageDown`, illetve egér- és billentyűs forgatás azonnal érvényesül; a kézi zoom, dőlésszög és érzékenység a munkamenet alatt és a beállításokban megmarad.
- **Szoba- és FOV-kímélő frissítés:** a láthatósági maszk csak a ténylegesen változó cellákra frissül, a statikus geometria és a szobák kontextusa csak szükség esetén számolódik újra; teleportnál, lépcsőnél és szintváltásnál a kamera azonnal az új pozícióra vág.
- **Átlátszó lények:** a Tükörkép-másolatok és a Goo egy kis, újrahasznált átlátszó rétegen blendelődnek, így nem terhelik a teljes képernyős kompozitálást.

### Debug / fejlesztői eszközök (`F2` bekapcsolása után)

| Billentyű | Hatás |
|---|---|
| `F3` | teljes gyógyítás |
| `F4` | +500 XP (szintlépés tesztelése) |
| `F5` | ugrás az **1.** szintre |
| `F6` | ugrás az **5.** szintre (Goo) |
| `F7` | ugrás a **10.** szintre (Tengu) |
| `F8` | ugrás a **15.** szintre (DM-300) |
| `F9` | ugrás a **20.** szintre (Törp Király) |
| `F10` | ugrás a **26.** szintre (Yog-Dzewa) |
| `F11` | THAC0 ↔ klasszikus Attack Bonus mód váltása |
| `F12` | teszt-felszerelés (Szikra-pálca, lemezvért, sárkánypajzs, italok) |

### Éhség, ajtók és eldobott tárgyak

- **5–5–5 perces éhségciklus** valós játékidőben (szünetben nem telik): az első
  5 perc *Jóllakott* → **10–15 mp-enként +1 HP**, a következő 5 perc *Éhes* →
  **30–45 mp-enként +1 HP**, utána *Éhező* → **15–20 mp-enként −1 HP**, amíg a
  hős nem eszik. A HUD színes chipen mutatja az állapotot és a hátralévő időt.
  Az étel (`Úti élelem` 5 perc, `Kennyér` **30 mp / darab**, `Sült hús`
  **2 perc / 120 mp**, `Erdei gyümölcs` **1 perc / 60 mp**) gyógyít és
  **halmozódó** jóllakottságot ad: 10 kenyér = 10 × 30 = **300 mp**, a
  jóllakottság pedig legfeljebb **5:00** (300 mp) lehet (a többlet elvész);
  minden szinten 3 garantált étel, a ládák 80%-a is tartalmaz ételt, és a
  zsákmánytáblákban is gyakoribb.
- **Ajtók megmaradnak:** kinyitás után a 3D ajtókeret és a nyitva álló ajtószárny
  a helyén marad (nyitott, átjárható állapotban); zárt ajtón át nincs rálátás a
  mögötte lévő szobára, lényekre, fáklyákra vagy jelzésekre.
- **Eldobott tárgy:** az inventoryban **jobb klikkel** (vagy a `G` gombbal a
  kijelölt soron) kivett tárgy a karakter elé kerül a saját 3D modelljével.
  Séta közben nem vehető fel, csak a beállítható **`F` felvétel** gombbal. A
  ghoulok legfeljebb egyszer kelnek fel, a második halál végleges.

### Stamina és futás

- A HUD HP-sávja alatt **Stamina Bar** fut (színe: friss / lélegzetvétel /
  KIFÁRADT, felirata `ST 42/60`). Minden kaszt alap maximuma **50**, a
  **Zsiványé 75**; minden szintlépés **+10** maximum staminát ad
  (`max_stamina += 10`), és feltölti a sávot.
- **Futás (alapból `Shift`):** a futás saját, a billentyűkiosztásban
  **átállítható** akció (`Futás (tartva)`); a bal és a jobb Shift is futásra
  vált. A pygame 2.6.1 a `get_pressed()` állapotot a lenyomott billentyű
  **konstansával** indexeli (a `ScancodeWrapper` scancode-dá alakítja), ezért a
  Shift-konstans közvetlenül olvasható, és nincs szükség `get_mods()`
  tartalékra. A **kattintásos útvonalon is
  sprintel**, amíg a futás gombja tartva van. Futás közben a hős 1,65× sebességgel mozog, a stamina **16/s**-mal
  fogy, a lábak/karok futó ütemre váltanak. Ha elfogy, a hős **kifullad** és
  normál sétára vált, amíg a sáv 20 pontra vissza nem töltődik; állva/gyalog
  0,7 mp szünet után **11/s**-mal regenerálódik. A HUD kiírja a `FUTÁS` /
  `KIFÁRADT` állapotot. God Mode alatt a sáv nem fogy.
- **God Mode (`godmode` begépelve):** játékmenet közben, szövegmező és modal
  nélkül beírva a `godmode` szót a hős sebezhetetlenné válik (HP nem csökken,
  méreg/éhség/csapda sem sebzi), a staminája a maximumon marad, és minden
  általa bevitt ütés, képesség és lövedék pontosan **999** sebzést okoz. A
  Combat Log és egy rövid képernyő-üzenet jelzi a be- és kikapcsolást.
- **Lábak:** a rig lábai csak tényleges helyváltozáskor animálódnak. Álló,
  szünetelt, párbeszédes vagy menüből visszatérő hősnél a lábak rögzített
  nyugalmi pózban maradnak; a 180°-os előre-irány és a karokhoz szinkronizált
  fegyvermozgás változatlan.

### Erő italok, előre fejlesztett fegyverek és a kibővített fegyvertár

- **Erő ital (Potion of Strength):** minden 5. szinten (5., 10., 15., 20.,
  25.) **3 darab** található: **2 a szintkulccsal nyitható zárt ládában**, 1 a
  nyílt pályán. A zárt láda kulcsa a pálya túloldalán van, és a lépcső felé
  vezető út kulcs nélkül is járható.
- **Előre fejlesztett fegyverek:** a fegyverzsákmány ritkán már `+1` (≈10%),
  `+2` (≈3%) vagy `+3` (≈1%) szinttel jelenik meg. A jelzés a névben
  (`Hosszúkard +2`), a 3D tooltipben (zöld `+N`) és a hátizsák sorában is
  látszik; a felvétel a fegyver saját fejlesztési szintjébe olvad
  (`WEAPON_UPGRADES`), és sosem csökkenti a már meglévő szintet.
- **Zsákmány-balansz:** az általános tárgyhalmok száma 1–2/re szint (korábban
  2–3), miközben az élelem bőséges (szintenként 3 garantált étel, a ládák 80%-a
  ételt is ad, a táblákban pedig a kenyér/hús/gyümölcs dominál), és minden
  szinten garantáltan található **gyógyital** és **ellenméreg ital** is.
- **Fegyvertár (67 fegyver), többek között:** *Kopott rövidkard*, *Tőr*, *Mérgezett tőr*
  (stackelhető), *Tőrkard*, *Bunkó*, *Máguspálca*, *Rövidkard*, *Kézicsatak*,
  *Lándzsa*, *Tőrkés*, *Hosszúbot*, *Kard*, *Buzogány*, *Szablya*, *Ostor*,
  *Hosszúkard*, *Csatabárd*, *Láncos buzogány*, *Rúnapenge*, *Számszeríj*,
  *Katana*, *Nagykard*, *Hadikalapács*, *Alabárd* (bárdfej, döfőhegy, kampó),
  *Nagy csatabárd*, *Harci kalapács* (egykezes), *Vakizasi*, *Nindzsató*,
  *Mérgezett hajítókés*,
  *Háborús kasza*, *Vadász íj* (újratervezett 3D modell), *Szikra-pálca*,
  *Pallos*. Mindegyik saját procedurális, több alkatrészes mesh-t kapott
  (penge/hüvely/tok, fejsze-/pörölyfej, lánc, íjtest, nyílvessző).
  A hosszú fegyverek (rúdfegyverek, kétkezesek, hosszú íjak) a hős kezében
  legalább a magassága kétharmadát elérik.
- **Páncélok (6 lépcső, STR-követelménnyel):** *Vászonvért* (0 AC),
  *Keményített bőrvért* (−2), *Szegecselt bőrvért* (−3, STR 11), *Láncing*
  (−4, STR 12), *Pikkelyvért* (−5, STR 13), *Törp lemezvért* (−6, STR 15).
  A hiányzó STR minden pontja +1 AC-t ront (max +4), és a karakter 3D
  modelljén a viselt páncélréteg (vászon/szegecs/pikkely) is megjelenik.
- **Sisakok (11 féle, mind 1 védelem, erőigény nélkül):** *Szarvas sisak*,
  *Egyszerű acélsisak*, *Nyitott acélsisak*, *Taréjos sisak*, *Taréjos őrsisak*,
  *Szárnyas katonasisak*, *Vörös szárnyú sisak*, *Törp szárnyas sisak*,
  *Csöbörsisak*, *Tollforgós zárt sisak*, *Szárnyas díszsisak*. Csak a kinézetük
  és az áruk más; a szarvas a legolcsóbb. A boltos mindig legalább három félét
  árul, köztük a szarvast. Modellek: `game/render3d/helmet_models.py`.
- **Pajzsok:** *Kis pajzs* (−1), *Kerek pajzs* (−2, STR 10), *Sárkánypajzs*
  (−2, STR 12), *Nagy pajzs* (−4, STR 15).

### Fegyver kézpozíciók és támadási animációk

- **Közös kéz-konvenció:** minden fegyver markolata a hős jobb tenyérének
  középpontjában ül (`PALM_ANCHOR = (0, 0, 0)` a kéz-térben), a penge/hegy a
  helyi `+Z` tengelyen felfelé mutat, és a kéz gyenge előre (`-Y`) valamint
  kifelé (`+X`) döntéssel tartja, így nem fordul el 90/180 fokkal és nem vág
  a törzsbe. A kétkezes fegyverek alsó markolatpontja a bal tenyérben van (IK).
- **Családonkénti kalibráció** (`game/render3d/weapon_pose.py`): `whip`,
  `dagger`, `sword`, `two_handed_sword`, `axe`, `blunt`, `fist`,
  `polearm`, `sweep_polearm`, `staff`, `thrown`, `bow`, `crossbow`, `unarmed`.
  A tartási dőlés, a helyreállási idő és a támadás ívei családonként eltérnek.
- **Négyfázisú támadás:** minden fegyver `windup` → `snap/release` →
  `follow-through` (rövid `hit-stop`-pal) → `recovery` fázisokon megy át.
  A `pending` támadás a windup + snap ideje alatt fut (a találat a snap
  végén történik), a follow-through és a recovery a találat után is
  lejátszódik; minden póz előre kiszámolt érték, nem hoz létre Mesh-et.
  - *Ostor (A – Fonott bőr ostor):* markolat-pivot + 7 szegmensű lánc,
    fáziseltolt hullám, ostorcsattanás a snap végén, visszahullámzó recovery.
  - *Tőr/kés:* gyors, alacsony döfés előre, minimális recovery.
  - *Egykezes kard:* széles átlós vágás csuklófordítással a végén.
  - *Kétkezes kard/pallos:* magasabb windup, nehéz ív, kifejezett
    follow-through és hosszabb, súlyozott recovery.
  - *Fejsze:* magasra emelt él, lefelé irányuló, súlypont-vezérelt vágás.
  - *Buzogány/kalapács:* hátra-felfelé húzás, rövid vertikális ütés
    impact-visszarúgással.
  - *Lándzsa:* lineáris döfés; *alabárd/hosszúbot:* söprő félköríves vágás.
  - *Dobófegyverek:* fül mellé húzás, éles előre-csapás, kéz-visszacsapás.
  - *Íj/számszeríj:* húrfeszítés + célzás, kioldás enyhe visszarúgással.
  - *Varázspálca/bot:* felemelés és csukló-körzés, majd irányított lökés.
  - *Puszta kéz/vasököl:* rövid váll-rotáció, gyors egyenes/horogütés.
- **Ellenőrző nézet:** `python helper/render_weapon_pose_sheet.py` – mind a 63
  fegyverhez öt pózt (idle, windup, strike, follow, recovery) renderel a
  `docs/weapon_pose/sheet_1.png` … `sheet_4.png` lapokra, és a
  `docs/weapon_pose/grip_report.txt` fájlba írja a családot, anchor-t,
  tengelyt, dőlést, recovery-időt és a kéz-térbeli Z-tartományt.
- **Ostor variánsok:** az alapértelmezett a **Variáns A – Fonott bőr ostor**
  (`WHIP_VARIANT = "A"` a `game/config.py`-ban, vagy `SBD_WHIP_VARIANT` env,
  illetve `whip_settings.set_whip_variant("A"/"B"/"C")`). A váltás egyszerre
  frissíti az inventory/bolt/Fejlesztés tekercs/gyorssáv ikonját, a kézben
  tartott modellt, a földi lootot, a tooltipet és a BG illusztrációt.

### Fegyver-illesztés teszt (`weapon_fit_harness`)

Külön teszt-futtatható a fegyverek kézbe illesztésének és támadásainak
automatizált és vizuális ellenőrzésére. Nem nyitja meg és nem írja felül a
normál játék mentéseit vagy profiljait; a valódi fegyver-modelleket, a közös
`weapon_pose` kalibrációt, a négyfázisú animációkat és az alapértelmezett
**1. ostor-variánst (A – Fonott bőr ostor)** használja.

- **Build:** `python helper/build_exe.py --build --target weapon_fit` →
  `weapon_fit_harness.exe` a projekt gyökerében. Forrásból:
  `python helper/weapon_fit_harness.py --gui` vagy `python main.py --weapon-fit`.
- **Módok:** `weapon_fit_harness.exe` (GUI), `--analyze` (teljes riport),
  `--smoke-test` (headless ellenőrzés), `--gui --weapon whip --variant A`,
  `--capture kép.png --weapon whip --phase snap`.
- **Nyél-annotáció** (`game/render3d/weapon_pose.py`): minden fegyverhez
  explicit `grip_bounds` (`z_min`, `z_max`, `tolerance`, `whole`) és
  `hilt_segments` (`palm_body` / `handle` / `main_grip` + `off_hand_grip` /
  `bow_grip`) tartozik a kézben tartott modell helyi `+Z` tengelye mentén,
  valamint `anchor`, `axis`, `forward`, `tilt`, `carry_arm_pitch` és
  `off_hand_grip_z`. A markolat fölötti kéz-ujj sáv (8 cm) és a
  `GRIP_WRAP_M` (3,5 cm) ráhagyás része a nyél-zónának; a lapos dobóeszközök,
  az ökölfegyverek és a hosszúbot teljes teste tenyér-érintkező (`whole`).
- **Metszésdetektor** (`helper/weapon_fit_harness.py`): a teszt-bábu valódi
  kar/kéz modelljéhez tartozó kapszula- és gömb-kolliderek (alkar, csukló,
  kéz, váll) ellen vizsgálja a fegyver sűrű felületi mintáit (csúcsok,
  felosztott élek, lapközéppontok) az `idle` és a teljes támadásidővonal
  (`windup → snap/release → hit-stop → follow-through → recovery`) minden
  fázisában, az ostornál a lánc minden szegmensével. Ha egy nyél-zónán kívüli
  pont `GRIP_TOLERANCE_M = 12 mm`-nél mélyebben hatol a kolliderbe, az
  önsebzés: a bábu teszt-HP-je csökken, és a napló rögzíti a `weapon_id`,
  `variant`, `phase`, `t_norm`, `penetration_depth`, `contact_point`,
  `contact_normal`, `hand_bone` mezőket.
- **Vizuális debug nézet:** zöld henger = nyél-zóna, kék gyűrűk = kolliderek,
  piros pont + nyíl = nem-nyél metszés és kontakt-normál, piros villanás +
  csökkenő HP-sáv. Kezelés: `Space` szünet, `N`/`P` következő/előző fegyver,
  `R` újrafuttatás, `1` idle, `2` windup, `3` snap/release, `4` follow-through,
  `V` ostor variáns (A/B/C), `F5` riport, egérhúzás forgatás, görgő nagyítás.
- **Riport:** `weapon_fit_report.json`, `weapon_fit_report.csv` és
  `weapon_fit_report.txt` a futtatható fájl (forrásból a projekt gyökér)
  mellé; a JSON az összes fegyver sorát, a `collisions` naplót és az
  előtte/utána értékeket tartalmazza (a kiinduló kalibráció mérése a
  `BASELINE_BEFORE` táblában van rögzítve).

### Boltoszoba (6., 11., 16. és 21. szint)

- A feljárat lépcsőjéhez **közvetlenül kapcsolódó külön szoba** épül: a
  generátor a belépő terem mellé vájja (szükség esetén kisebb méretben, illetve
  rövid folyosóval), és a szoba közepén áll a hoodos, lámpás **boltos**. A
  szoba padlója, fáklyái és bejárata a generálás része, a talapzatok mind a
  szobán belül helyezkednek el.
- **Kínálat:** Ankh, élelem, gyógyital, ellenméreg, szentelt víz, azonosító,
  átoktörő és térképező tekercs, valamint a zóna fegyverei, páncéljai és
  pajzsai. Minden áru **sima, átokmentes és azonosított**: fejlesztett vagy
  bűvölt tárgyat a boltos nem árul.
- **Vételár:** a boltos annyit ad egy tárgyért, amennyit te tudsz róla. Az
  ismeretlen, fejlesztett vagy átkozott darab ára ugyanannyi, mint a simáé.
- A boltoshoz érve **automatikusan felugrik a vásárló/eladó ablak**: bal oldalon
  a készlet árával (aranyhiány esetén piros ár), jobb oldalon a hátizsák
  eladható tárgyai a kapott arany mennyiségével. A viselt felszerelés egyetlen
  példánya nem adható el. Az eladott készlet a perzisztens szintállapotban
  megmarad.
- **Kilépés:** `Esc`, a jobb felső **Bezárás (Esc)** gomb, a háttérre kattintás
  vagy egy mozgásgomb mind bezárja az ablakot. Bezárás után a pult **nem
  nyílik újra azonnal** ugyanazon a helyen (a játékos szabadon elsétálhat); a
  bolt csak akkor köszön újra, ha a hős kiment a hatósugárból és visszatért.

### Börtön (6–10. szint) és különleges pályák

- A börtön szintjein **kevesebb növényzet és inda** van, a terek nyitottabbak
  (szélesebb termek, nincs extra hurokfolyosó), a falakon **fejjel lefelé lógó,
  megbilincselt csontvázak** díszítik a termeket, a fáklyák pedig kisebbek.
- **Különleges szintek:** 10% eséllyel **dús, vizes szint** (több tó, alga,
  inda és vízesés), 5% eséllyel **1,5–2× nagyobb termek**, 2% eséllyel külön
  teremben **gyógyító kút**. A szintkulcs a pálya túloldalán van, és csak az
  adott szint zárt ládáját nyitja.

### Szakadékok, gyémántkamra és gyógyital-skálázás

- **Szakadék (`CHASM`):** normál hősnek nem járható, de nem takarja a
  rálátást; **levitáció alatt viszont át lehet kelni fölötte**. A sűrűsége
  zónánként változik: csatorna (kevés), börtön (kevesebb), **barlangok (sok)**, törp
  város (kevés), démoni csarnok (kicsit kevesebb, mint a barlangok). A
  boss-mentes szintek több és nagyobb szobát kapnak. A szakadék fölött apró
  szürke kockák emelkednek, halványulnak, majd a plafonnál eltűnnek.
- **Ugrás-megerősítés:** normál hősnél szakadékra lépéskor (WASD, útvonal vagy
  kattintás) azonnal megjelenik a **„Szakadék”** ablak **„Biztos le akarsz
  ugrani?”** szöveggel és **Igen / Mégse** gombokkal. Levitáció alatt nincs
  megerősítő ablak: a hős átsiklik a szakadék fölött.
- **Zuhanás:** **90%** eséllyel az alatta lévő szint egy járható mezőjére esik a
  hős; **10%** eséllyel a gyémántkamrába. A sebzés D&D kockadobásból jön, a
  `max_hp` **1/3–1/2** sávjában, és **5–10 mp vérzést** + **sántulást**
  (`Crippled`, lassabb mozgás) okoz. Bármely gyógyital elállítja a vérzést.
- **Levitáció lejárata szakadék fölött:** ha a 20 mp-es levitáció pontosan egy
  szakadékcsempe fölött ér véget, a hős a mélybe zuhan, és **fixen a maximum
  életerő fele (`0.5 * max_hp`) sebzést** kap, majd a legközelebbi járható
  peremre kerül. Ez nem a szándékos ugrás D&D-dobása. **God Mode** és az
  **Ankh invulnerabilitási ablaka** ezt a zuhanást is kivédi: ilyenkor nincs
  HP-vesztés, de a hős akkor is elkerül a szakadék fölé.
- **Gyémántkamra:** a szintkulcsos ládánál **kétszer ritkábban** (a nem-boss
  szintek felén) épül egy külön, fallal körbevett, zsanéros ajtós kamra. A
  **gyémántzáras kincsesláda** ebben a kamrában áll, a **gyémántkulcs** pedig
  egy **másik szobában**, a szintkulcstól és a szintkulcsos ládától is távol,
  egy csonthalomban lapul – a kulcs és a láda soha nem kerül ugyanabba a
  szobába. A kamra jutalma gazdagabb: két Fejlesztési tekercs, Erő itala, két
  nagy gyógyital, mélyebb tierű felszerelés és több arany. A kulcs kizárólag
  ezt a ládát nyitja, a kamra ajtaját nem – így a 10%-os zuhanás soha nem zárja
  csapdába a játékost.
- **Gyógyitalok:** a `max_hp` százalékában gyógyítanak, a mélységgel enyhén
  csökkenő hatással: **Kis gyógyital 25%** (15% azonnal + 10% tíz mp alatt,
  `+5/+3/+2` részletekben), **Gyógyital 45%**, **Nagy gyógyital 80%**. Mind
  azonnal elállítja a vérzést, és piros `+` jeleket rajzol a hős köré.

### Régiók, boss-arénák és démoni csarnok

- **Csatorna:** nedves kő, vízfoltok, moha. **Börtön:** kőcellák, rácsok,
  kevesebb növényzet, kisebb fáklyák, falon lógó csontvázak. **Barlangok:**
  nyers sziklafalak, barlangi padló, sok szakadék, aranyércek a falakban, zöld
  gombák, cseppkövek. **Törp Metropolisz:** kő- és aranyépítészet, oszlopok,
  rúnák, kevesebb szakadék. **Démoni Csarnok:** sötét, korrupt falak,
  emberi-repedések, kevesebb szakadék, tűzimmunis ellenfelek.
- **Boss-arénák:** a boss-szintek tágas, oszlopos/fedezékes termek; a Törp
  Király 400 HP-val és négy fázissal (75/50/25% HP-nál) küzd, a Yog-Dzewa pedig
  látható, 2,1 mp-es töltés után tüzelő lézerekkel, amelyek oszlop mögé bújva
  kivédhetők.
- **Démoni immunitás:** a démoni csarnok lényei (demon, blood demon, hellhound,
  pit fiend, abyss mage) **teljesen immunisak a tűz- és égéssebzésre**; csak
  fizikai, nekrotikus vagy hideg sebzés fog rajtuk.
- **Spawner:** minden démoni szinten van egy vörös portálos szoba, amely
  **30–45 mp-enként** egy vörös démoni harcost szül, legfeljebb **3 élő**
  példányt tartva. A mágusok falmentő kormányzást kapnak, így nem ragadnak a
  sarkokba.
- **Feljáró-refuge:** normál szinteken a feljáró lépcső szobájába a nem-boss
  ellenfelek nem lépnek be és oda nem támadnak, így egy rövid pihenés nem
  jelent azonnali halált.

### Szintkulcs, mimicek, kutak és pályadíszítés

- **Ajtók:** szintenként legfeljebb **két doorway** épül. Minden ajtó
  **pontosan egy csempe széles**: a kétsávos folyosó egyik sávját fal zárja
  el, a másik lesz az ajtó. Széles (két- vagy többsávos) átjáróba nem kerül
  ajtó, és két ajtószárny soha nem áll egymás mellett. Ehhez jön a
  gyémántkamra külön, zsanéros ajtaja, illetve a boltoszoba **egyetlen**
  bejárata. Minden ajtó a falnyílásban ül, 90°-kal fordul a sarokpánt körül,
  és nyitva/csukva is a helyén marad; a becsukott ajtó azonnal újraszámolja a
  FOV/LOS-t, így mögötte minden rejtve marad.
- **Szintkulcs / zárt láda:** minden szinten pontosan egy **zárt láda** van,
  a kulcsa a pálya **túloldalán**, a legtávolabbi teremben. A `floor_key` csak
  **azon a szinten** nyitja a ládát (a szintszám a kulcson és a zárban is
  rögzített, a perzisztens szintállapot menti); a láda jutalma jobb (2–3 tárgy
  + garantált **Fejlesztési tekercs** + arany). A lépcső felé vezető út kulcs
  nélkül is járható – a zárt láda opcionális jutalom, nem kapu.
- **Zárt ládák:** az aranyzáras (szintkulcs) sötét mahagóni, hordófedéllel,
  arany pántokkal és kerek zárral; a gyémántzáras (gyémántkulcs) kék kő, ezüst
  élekkel és világító kristályokkal. Nyitva mindkettő mutatja a kincsét.
- **Mimic:** a faládák **5%-a**, a zárt ládák **10%-a** mimic (az 1. szinten a
  zártak között nincs). Az álca egy árnyalattal melegebb színű, a fedél nem
  zárul egészen. A lény a láda pontos helyén kel életre, kulcs nem kell hozzá.

  | Mimic | Életerő | Sebzés | Zsákmány a láda tartalmán felül |
  | --- | --- | --- | --- |
  | sima | `40 + 8×szint` | `2d6 + 2 + szint/5` | felszerelés, nagy gyógyital, ellenméreg |
  | arany | 1,5× | +1 és szintenként +0,2 | átokmentes `+1`/`+2` felszerelés, ritka tekercs, 3× arany |
  | gyémánt | 2× | +2 és szintenként +0,35 | átokmentes `+2`/`+3` felszerelés, ritka tekercs, varázspálca, tapasztalat itala, 4× arany |

  Az arany és a gyémánt mimic a lenyelt felszerelésről leveszi az átkot, és egy
  szinttel javítja. Fejlesztési tekercset és Erő italt mimic sosem rejt.
- **Gyógyító kút:** szintenként **2%** eséllyel egy teremben kis kút áll,
  amelyből **piros `+` jelek** szállnak fel. Rálépve a hős **max HP-ra
  gyógyul**, minden debuff eltűnik, a stamina feltöltődik.
- **Azonosító kút:** ugyancsak **2%** eséllyel; kék vizéből **`?` jelek**
  szállnak fel. Rálépve a hősnél lévő minden tárgy azonosított lesz, és a szint
  összes rejtett csapdája és titkos ajtaja előkerül. Ilyenkor nagy kék kérdőjel
  lebeg a hős fölött, a víz pedig 5 másodperc alatt elszivárog. A kút-termekben fele-fele
  arányban áll a kétféle kút. Mindkettő egyszer használható.
- **Növényzet / indák / vízesések:** több moha- és alga csomó a padlón,
  falakon lelógó indák, a nedves (csatorna / börtön / barlang) zónákban apró
  falivízesések. A dekoráció 10 csempén belül rajzolódik, így a 40+ FPS
  megmarad.

### Pályagenerátor: seed, szobaszám, foglaltság

- **Mélység-specifikus seed:** minden `(seed, szint)` pár saját, kevert
  véletlen szekvenciát kap (`derive_seed`), így a 4242-es és a 4243-as futás
  minden szinten más elrendezést ad, ugyanaz a pár viszont mindig ugyanazt.
- **Szobaszám:** a mélységenként kimért alap **1,75–2×**-e (seed szerint).
  Ha a normál szobaméret mellett nem fér be a cél, a generátor kisebb szobákkal
  tölti ki a 72×54 csempés térképet.
- **Szobaformák:** 34 forma, régiónként öt saját és tíz bárhol előforduló
  (csatornacső, cellablokk, barlangszoba, könyvtárcsarnok, romok …), továbbá
  öt folyosó-csomópont. A formák a `game/core/room_shapes.py` fájlban vannak.
- **Zsákmány 1,25×, ellenfél 1,35×, visszatérés 1,5×** a kimért alaphoz képest;
  mindhárom a `game/core/map_profiles.py` elején állítható.
- **Titkos szobák:** a 2. szinttől szintenként átlag 0,72. Az ajtó falnak
  látszik; a közelben sétálva, `R`-rel keresve vagy a Varázslatos térképezés
  tekercsével kerül elő.
- Részletes leírás: [docs/PALYAGENERALAS.md](docs/PALYAGENERALAS.md).
- **Közös foglaltsági nyilvántartás:** a `Level.prop_grid` csempénként
  megmondja, mi áll ott (`TORCH`, `STATUE`, `PYLON`, `BOOKSHELF`, …). A fáklya
  mindig utolsóként íródik a nyilvántartásba, és minden későbbi dekorációs
  lépés kihagyja a fáklyás csempét, és fordítva.
- **Ajtó-ellenőrzés:** a generálás végén egy ellenőrző lépés minden ajtót
  megvizsgál. Csak az marad `DOOR`, amely pontosan 1 csempe széles
  falnyílásban ül, mindkét oldalán szemközti fallal, és nincs szomszédos
  ajtószárnya; a többi sima padlóvá válik.
- **Elszigetelt zugok:** ha a boltos kamra lezárása elvágna egy folyosót, a
  generátor a legolcsóbb 1 csempés útvonalat vágja vissza a feljárathoz, így
  egyetlen ajtó és egyetlen terem sem marad elérhetetlenül.
- **Boss-spawn:** a boss a díszítés **után** jelenik meg, és a legközelebbi
  szabad 5×5 zónát kapja; ha nincs ilyen, a központ körüli omladékot és
  oszlopot padlóvá alakítja, így helyhiány miatt soha nem marad el.

### A 18 különleges szobatípus

- A szobák kb. **22%-a** különleges; boss-szinten legfeljebb egy, a 26. szinten
  egy sem. A kezdőszoba, a feljáró szobája, a boltos, a gyémántkamra, a törp
  könyvtár és a démoni spawner kimarad a jelöltek közül. Egy szobát a generátor
  csak akkor fogad el, ha a díszítése elfér benne.
- **A sorrendet a seed keveri meg.** A 18 típus sorban fogy, ezért egy
  végigjátszásban mindegyik előkerül. A labor régiónként pontosan egy, a régió
  3. vagy 4. szintjén.
- **A seed dönt a részletekről.** A szint seedje keveri meg a szabad szobákat,
  és ugyanabból a seedből jön minden láda, csapda, fáklya, növény, bútor és
  ellenfél. Ugyanaz a `(seed, szint)` pár mindig ugyanazt a szobát adja, két
  különböző seed viszont más elrendezést.
- **A típusok:**
  1. **library (könyvtár)** – falra szerelt könyvespolcok, néha egy már ég.
  2. **storage (raktár)** – ládák, barikádok és egy készletláda.
  3. **crypt (kripta)** – csonthalmok és falon lógó, megbilincselt csontvázak.
  4. **pool (medence)** – piráják úsznak a bejárat és a láda között.
  5. **trap_run (csapdafolyosó)** – csapdasor vagy verem a láda előtt.
  6. **statue (élő szobor)** – megelevenedik, legyőzve fegyvert hagy.
  7. **chest_room (kincses szoba)** – 2–3 láda egy helyen.
  8. **garden (kert)** – kis tó és magas növényzet.
  9. **wells (kút)** – gyógyító kút és két lámpa.
  10. **altar (oltár)** – emelt szentély, izzó oltárkővel.
  11. **laboratory (labor)** – alkímiai üst, polcok, kőasztalok és italok.
  12. **larder (éléskamra)** – ládák és 3–5 étel a padlón.
  13. **summoning (idézőkör)** – idézőcsapda és koponyaoszlopok (6. szinttől).
  14. **hoard (kincseshalom)** – 2–3 gazdag láda.
  15. **honeypot (mézesbödön)** – 2–3 láda és egy rejtett csapda.
  16. **sentry (őrszem)** – lövő őrszem figyeli az utat a kincsig.
  17. **weak_floor (gyenge padló)** – beszakad, az alsó szintre zuhansz.
  18. **island (sziget)** – tekercsek szakadék közepén, egy pallóval.
- A medencéhez, a csapdafolyosóhoz és az őrszemhez segítő ital is kerül a
  szintre.

### Varázspálcák, növények, alkímia

- **13 varázspálca** saját modellel és hatással:
  [docs/VARAZSPALCAK.md](docs/VARAZSPALCAK.md).
- **13 növény, 11 mag**; rálépve vagy eldobva hatnak:
  [docs/NOVENYEK.md](docs/NOVENYEK.md).
- **Alkímiai üst:** három magból ital főzhető, a labor szobában áll.
- **Képességfák és specializációk:** [docs/kepessegek](docs/kepessegek/).

### Törp Város (16–20. szint): szőnyegek, szobrok, könyvtár és tűz

- **Szőnyeg-tile-ok:** mélybordó/vöröses mező arany/sárga szegéllyel. A
  generátor BFS-útvonalat jelöl ki a feljárattól a lejárat és a **boltos
  szoba** felé (keskeny „runner”), a boltot és 1–2 fontosabb termet pedig
  teljes, díszes „hall” borítás kap. A lépcsők, ajtók és a bejárati aréna
  szőnyeg nélkül maradnak; a szőnyeg nem blokkol, csak vezeti a szemet.
- **Kis törp szobrok:** új `STATUE` csempe. **Járhatatlan** (ütközik), de a
  rálátást **nem** blokkolja (`SOLID`, de nem `OPAQUE`). A terem mértani
  középpontjában vagy a fal széle mentén állnak, ajtótól legalább 2 csempére,
  lépcsőtől és szőnyegtől távol; ha egy szobor mégis elvágná az utat, a
  generátor inkább eltávolítja, mintsem hogy a lejárat elérhetetlen legyen.
- **Könyvtár:** minden törp szinten a legnagyobb erre alkalmas terem
  dekoratív **Könyvtár** lesz, falra szerelt, három polcos, színes
  könyvgerincű könyvespolcokkal (a polc a falon ül, így nem fog el utat).
- **Törött falak:** 8–16, véletlenül választott, szabadon álló falszakasz kap
  változó repedést/hiányzó kváderblokkot/omladékot – nem ismétlődő minta.
- **Tűzterjedés:** a könyvtár egyik polca már égve generálódhat. Aki (ellenség
  vagy hős) **hozzáér** egy égő polchoz, az **lángra kap** (2 tűzsebzés +
  `burn`; a tűzimmunis démonok kivételek). A láng 30% eséllyel átterjed a
  szomszédos polcra és a szomszédos növényzetre. A **fű lassan ég le** (4 mp),
  utána hamufolt marad, és csak visszafogott, 2 szálkás füstöt rajzol.
- **Fáklyafény:** az égő polcok/növények kis narancs fényt adnak, a füst a
  zóna ködfelületébe olvad (nincs rikító szín).

### Magas növényzet (30%-os rejtőzködés)

- A csatornában, barlangokban, a törp városban és minden dús szinten
  **karaktermagas fűcsomók** nőnek (0,94–1,18 csempe), 2–3 csempés
  blokkokban, nem sakktáblamintában. A szálak sötét, tompított zöldek, hogy
  illeszkedjenek a dungeon-fantasy palettához.
- A fűblokkon állva a hős **30% eséllyel** marad észrevétlen – ez külön
  szabály a barlangi `8+` gombás blokk **20%**-os esélyétől.
- **Elit ellenfelek:** a szörnyek 12%-a elit: aranyszínű, nagyobb modell,
  `+1` találat, jobb AC/THAC0, 35%-kal több HP, 80%-kal több arany, és
  halálakor mindig ejt egy gyógyitalt. Az elit neve `Elit …` előtagot kap.
- Ha egy ellenség **rálép a hős fűblokkjára**, azonnal észreveszi: a közvetlen
  kontaktus felülírja a rejtőzködést. A fű nem akadály, csak takarás.

A debug overlay FPS-t, seedet, entitás-/telegraph-számokat, a szabálymódot és a
harci statisztikákat mutatja.

---

## 3. Architektúra

Az üzleti logika **teljesen független a pygame-től**, ezért headless
tesztelhető és később más rendererrel is használható.

```
main.py                    belépési pont, CLI (--seed, --smoke-test)
run.sh / run.bat           platform indítók
requirements.txt           pygame, numpy

game/
├── config.py              felbontás, HUD méretek, billentyűk, alap szabályok
├── paths.py               platformfüggetlen beállítások + `saves/` a játék mellett
├── game.py                főmenü → játék, ciklus, input, szünet, mentés, szintváltás
│
├── core/
│   ├── dice_and_rules.py  d20, kockajelölés, statmód, AC, THAC0, sebzés, mentés, XP
│   ├── status.py          égés, maró nyálka, méreg, kábultság, lassulás, gyökér, vakítás, pajzs
│   ├── entities.py        Entity / Monster, mozgás, ütközés, windup, sebzés
│   ├── player.py          játékos: kaszt, AC-bontás, felszerelés, hátizsák, szintlépés
│   ├── keybinds.py        átállítható billentyűkiosztás (settings.json), modifier-védelem
│   ├── pathfinding.py     A* útvonalkeresés kattintásos mozgáshoz
│   ├── save_txt.py        3 titkosított slotN.sav (slot-kulcs + HMAC), törlés/lista
│   ├── combat_engine.py   RTwP ciklus, cooldown, windup-megszakítás, lövedék, lézer,
│   │                      telegraph, csapda, veszélyzóna, ghoul-tetem, boss hookok
│   ├── dungeon_generator.py  1–26. szint, szobák/folyosók, 1–2 folyosó-ajtó, oszlopok,
│   │                      víz/láva, csapdák, zsákmány (előre fejlesztett
│   │                      fegyverek), szintkulcs + zárt láda (2 Erő itallal
│   │                      minden 5. szinten), 10% dús / 5% nagy termű /
│   │                      2%-os gyógykút szintek, börtön-csontvázak,
│   │                      boltos 6/11/16/21-en, boss-arénák, determinisztikus seed
│   ├── world.py           csempék, FOV/LOS, raycast, csapdák, hazardok, tetemek, loot
│   └── combat_log.py      szűrhető, görgethető harci napló (tiszta adat)
│
├── bosses/
│   ├── base.py            Boss ősosztály (fázis, setup, sebzésszorzó, halál-hook)
│   ├── goo.py             5. szint: Goo
│   ├── tengu.py           10. szint: Tengu
│   ├── dm300.py           15. szint: DM-300 + 4 kristály + sok kis omlás
│   ├── dwarf_king.py      20. szint: Törp Király + ghoul-idézés
│   └── yog_dzewa.py       26. szint: Yog-Dzewa, lézer, 4 ököl
│
├── data/
│   ├── classes.py         a 4 játszható kaszt: statok, HP, THAC0, kezdőtárgyak
│   ├── items.py           fegyverek, páncélok, pajzsok, italok/tekercsek/élelem, loot
│   ├── zones.py           zónák színei, szörny- és csapdatáblái (1–26)
│   └── bestiary.py        szörny-sablonok és mélység szerinti skálázás
│
├── render3d/
│   ├── geometry.py        Mesh/Face, box, gömb, henger, kúp, oktéder, gyűrű
│   ├── models.py          modellregiszter: kasztok, szörnyek, Goo, Yog szem + 4 ököl,
│   │                      és **minden tárgyhoz külön** low-poly mesh
│   ├── preview.py         élő 3D tárgy-előnézet az inventory tooltiphez
│   ├── camera.py          perspektív, döntött 3D kamera, követés, forgatás/eltolás
│   └── renderer3d.py      szoftveres depth-sort renderer, dinamikus fények, árnyékok
│
└── ui/
    ├── theme.py           kőszínű paletta, fontok, panelek, HP-bar, kőháttér
    ├── main_menu.py       főmenü: kasztválasztás, 3 slot, beállítások/keybinding, kilépés
    ├── portraits.py       4 festett portré betöltése/cropping, procedurális fallback
    ├── renderer.py        korábbi 2D renderer (referencia/visszaesés)
    ├── minimap.py         felfedezett térkép, ▼ lejárat / ▲ feljárat ikon, kattintásos átvitel
    └── hud.py             portré, HP-/stamina-sáv, akciósáv, Combat Log, boss-sáv, inventory, mentés gomb, játékmenü

tests/
├── test_rules.py          kockák, statmód, AC, THAC0, kritikus, DR, mentés, státusz, XP
├── test_combat.py         windup-megszakítás, cooldown, lövedék, fedezék, csapda, ghoul
├── test_dungeon.py        mind a 26 szint generálása, összeköttetés, bossok, determinizmus
├── test_bosses.py         Goo/Tengu/DM-300/Törp Király/Yog fázisok és mechanikák
├── test_save_txt.py       titkosított roundtrip, aláírás/hamisítás, 0 HP tiltás, slotlista
├── test_render3d.py       mesh-ek, vetítés/visszavetítés, boss-szintek renderelése
├── test_classes_menu.py   kasztok, kasztválasztó menü, új játék indítása
├── test_update_systems.py stamina/sprint, álló lábak, ritka ajtók, kulcs/zárt láda,
│                          Mimic 1% + jobb loot, gyógykút, indák/vízesések
├── test_balance_update.py közeli kamera/követés, Mimic spawn a láda helyén,
│                          Erő italok, +1/+2/+3 loot, 29 fegyver/6 páncél,
│                          ajtó nyitás-zárás, börtön, speciális szintek, boltos
├── test_chasm_diamond_healing.py  szakadék/zuhanás, gyémántkamra, ital-skálázás,
│                          tűzimmunitás, spawner, refuge, Törp Király/Yog, mesh-ek
├── test_final_round.py    Ankh/backpack, DM-300 kristályok, szoba-loot, gombák,
│                          barikádok, eladott tárgy kirakása
├── test_final_polish.py   olvasható sebzés/védelem, +20 plafon, pajzs-AC,
│                          `saves/`, automata ládanyitás, kameramódok, átkötés
└── test_game.py           headless ciklus, szünet, debug-ugrás, szintváltás
```

### 3D megjelenítés

A világ **valódi 3D koordinátákban** épül fel: egy csempe = 1 egység, a `z`
tengely felfelé mutat. A renderer saját, függőség nélküli szoftveres pipeline:

1. statikus dungeon-geometria (padló vizes kő peremmel, kétosztású falblokkok,
   1–2 folyosó-ajtó, oszlopok, lépcsők, törmelék, víz/láva, alga-/mohacsomók,
   falakra futó indák, apró falivízesések, gyógykút, fáklyák) egyszer épül fel
   szintenként;
2. minden lapot perspektivikusan vetít a döntött kamera (mélység szerinti
   rendezés, hátra lévő lapok eldobása);
3. laponkénti dinamikus fény: fáklya-, játékos-, lövedék- és boss-fény,
   irányfény + ambient, távolsági köd a zóna színével;
4. vetett, elliptikus földárnyékok, fáklya-halók és vignetta;
5. entitás-modellek (kasztok, szörnyek, Goo, Törp Király, DM-300, Tengu,
   Yog-Dzewa szem + 4 ököl), tárgyak, csapdák, tetemek;
6. lövedékek, lézer/telegraph overlay, lebegő sebzésszámok, HP-sávok;
7. 2D HUD, minimap, napló, menük.

A kamera **két módból** választható (beállításokban és a játék közbeni
menüben): **követő** módban a játékost folyamatosan, simán követi (a célpont
minden frame-ben a hős új pozíciója felé közelít, a mellkasára fókuszálva),
**szabad** módban a játékos által húzott helyen marad, a pálya határára
szorítva. A dőlésszög (20–70°) és a zoom állítható, a kamera
`,`/`.`-tal vagy **jobb/középső egérgomb húzásával** körbeforgatható,
egérgörgővel (vagy `PageUp/PageDown`-nal) simán zoomolható
**1,55–23 csempe** között (a legközelebbi állásban a kamera gyakorlatilag a hős
vállánál van: a páncélrétegek, a kezek és a kézben tartott fegyver is jól
látszik, a kamera magassága ilyenkor ~1,1 csempe). **Követő módban** a kamera
minden játékbeli tickben a hős pontos pozíciójára áll (nem csak kattintásra),
ezért már egy 0,4 pixeles elmozdulás, csúszás, lökés vagy fordulás után is
azonnal követi; **szabad módban** a húzott célponton marad, és a hős mozgása
nem rántja vissza.
`Shift`+húzással és a képernyő szélére vitt kurzorral
eltolható , a pálya határain belül maradva. A `WASD` mindig a
kamera aktuális irányához igazodik (a kamera vízszintes előre/jobbra vektorából
számolt `wish_dir`), ezért elforgatás után is `W` = távolabb, `A` = balra.
Az egér pozícióját a renderer a földsíkra vetített sugárral (`screen_to_world`)
alakítja világkoordinátává, ezért a kattintásos célzás 3D-ben is pontos.

Minden tárgynak **saját 3D modellje** van (`item_sword`, `item_dagger`,
`item_poisoned_dagger`, `item_bow`, `item_mace`, `item_wand`, `item_robes`,
`item_leather`, `item_chain`, `item_plate`, `item_buckler`, `item_kite`,
`item_heal_potion`, `item_antidote`, ...);
`items.item_visual(key)` a tárgy kulcsából oldja fel a modellnevét, így a
földre dobott tárgy és a tooltip is ugyanazt a mesh-t használja.

A csatabárd pengéi a nyélre fogott fémhüvelybe/rivetsorba illeszkednek (nem
lebegő háromszögek), a láncos buzogány pedig haft-gyűrűből induló, külön
láncszemeken lógó, nyolc tüskés, sokszögű fejet kapott. A gyógyitalok és a
gyémántkulcs saját mesh-sel jelennek meg a földön, a kézben és a tooltipben.

A modellek **egy helyen** cserélhetők: `game/render3d/models.py` `_BUILDERS`
szótára nevet → mesh-et adó függvényt rendel. Új megjelenéshez elég a builder
módosítása vagy a szótár bővítése (pl. `.obj` betöltő beillesztésével); a
játéknak csak `Mesh` kell. Minden modell procedurális low-poly, ezért nincs
szükség külső assetre a futáshoz.

---

## 4. Főmenü, kasztok és `.txt` mentés

A játék indítás után a BG-stílusú főmenüben indul (kőoszlopok, arany keretek,
fáklyafény): **Új játék**, **Mentés betöltése**, **Beállítások /
Billentyűkiosztás**, **Kilépés**. A kezdőképernyőn nincs fájlútvonal vagy
hosszú infóblokk. A főmenüben a `assets/audio/menu_theme.mp3` szól végtelen
looppal, külön zenei csatornán; a Beállításokban `−` / `+` / `Némítás`
gombokkal állítható, játékba lépéskor pedig rövid fade-nélküli leállással
némul el. Az ablak bezárása (X) és a menü `Kilépés` gombja is előbb a három-
opciós megerősítő ablakot nyitja meg.

A beállítások almenüben minden fontos akció (mozgás, szünet, interakció,
támadás/képességek, kamera, menü) külön gombra köthető: kattints a jelenlegi
billentyűre, nyomd le az újat, majd `Mentés`. Az egérmozgás gombja (Bal / Jobb /
Mindkettő) szintén itt állítható. A kiosztás a `settings.json`-ba mentődik.

### Kasztok

![Kasztválasztó képernyő: a négy kaszt kártyája](docs/screenshot_menu.png)

*A kasztválasztó képernyő: `1`–`4` vagy egérrel választhatsz, `Enter` indít.*

| Kaszt | STR / DEX / CON / INT / WIS / CHA | HP | THAC0 | Kezdőfelszerelés | Egyedi képességek (2 / 3 / 5) |
|---|---|---|---|---|---|
| **Harcos** | 10 / 13 / 16 / 9 / 10 / 10 | 48 | 19 | kopott rövidkard, tőr, vászon ruha (sisak és pajzs nélkül), gyógyitalok | Erőteljes csapás / Pajzslökés / Csatakiáltás |
| **Kóborló** | 10 / 17 / 14 / 10 / 13 / 11 | 38 | 19 | rövid íj, tőr, vászon ruha, kis pajzs, ellenméreg | Célzott lövés / Csapda / Vadászjel |
| **Varázsló** | 10 / 14 / 12 / 17 / 13 / 11 | 26 | 20 | szikra-pálca, tőr, vászon ruha, vándorköpeny, nagy gyógyital | Varázslövedék / Fagyhullám / Láncvillám |
| **Zsivány** | 10 / 18 / 12 / 12 / 10 / 14 | 32 | 20 | tőr, vászon ruha, italok | Orvtámadás / Füstbomba / Árnyéklépés |

A kaszt a statokat, HP-t, THAC0-t, a kezdő fegyvert/páncélt/pajzsot, a
kezdőtárgyakat és a 3D sziluettet is meghatározza; **minden kasztnak saját,
három képességes készlete van** saját nevekkel, kockákkal, cooldownokkal és
stat-skálázással (STR / DEX / INT). A szabálymotor (THAC0, AC, kritikus,
mentések) közös. A választó kártyán portré, statmódosítók, HP/THAC0/AC és a
felszerelés is látszik.

#### Kaszt-képességek

* **Harcos** — *Erőteljes csapás*: 2d8 + 2×STR, garantált kritikus; *Pajzslökés*:
  1d6+2 + STR, 1,2 mp kábítás és 6 mp-re −2 AC; *Csatakiáltás*: +2 támadás/sebzés,
  −1 AC 12 mp-re.
* **Kóborló** — *Célzott lövés*: 2d6+2 + ÜGY távoli lövedék; *Csapda*: kijelölt
  ponton 1 mp után 1d4 + 2,5 mp gyökér; *Vadászjel*: +3 AC a célpontnak (könnyebb
  eltalálni) és minden találat +4 sebzés 15 mp-ig.
* **Varázsló** — *Varázslövedék*: 2d6+2 + 2×INT, sosem téveszt; *Fagyhullám*:
  2d6+2 + INT hideg AoE, lassulás + gyökér; *Láncvillám*: 2d6+2 + INT, 3 célpont,
  ÜGY-mentés fél sebzésért.
* **Zsivány** — *Orvtámadás*: 3d6 + ÜGY, garantált kritikus + vérzés;
  *Füstbomba*: 3,2 csempén belül vakság + megszakítás, saját −2 AC; *Árnyéklépés*:
  legfeljebb 6 csempés irányított helyváltoztatás fallal szemben megállva.

### Mentés és betöltés

* **Mentés:** HUD `Mentés` gomb vagy `Esc` → játékmenü → `Mentés — slot
  választása` **slotválasztót** nyit: három kártya kaszttal, szinttel, zónával,
  HP-val, portréval és a fejlesztési szintekkel. Foglalt slotnál külön
  megerősítés kérdez rá a felülírásra; a választott slotba ír, nem kényszerít
  `slot_1`-re. Ugyanez a választó nyílik a kilépési ablak **Játék mentése**
  opciójából, mentés után a program kilép. A program atomikusan, titkosítva
  és aláírva írja a `<játék mappa>/saves/slotN.sav` fájlt (Windows-on
  `C:\...\saves\`, ha a játék a `C:` meghajtón van; Linuxon
  `<játék mappa>/saves/`), és a mentés után a **teljes elérési utat** kiírja a
  naplóba és a képernyő-üzenetbe. `0 HP`-n (halott/Game Over állapotban) a
  Mentés gomb inaktív, és a mentés minden útvonalon elutasított.
* **Betöltés:** főmenü → `Mentés betöltése`; pontosan 3 slot látszik egymás
alatt, üres vagy foglalt állapottal, kaszttal, szinttel, HP-val, zónával,
a tárgyakkal/darabszámokkal, a fegyverek `+N` fejlesztési szintjével és a
mentési idővel. A
  sérült vagy módosított fájlt a rendszer törli, és a hiba okát kiírja; a
  többi slot ettől még betölthető.
* A betöltés a teljes állapotot visszaállítja: kaszt, statok, szint, XP, HP,
  THAC0, arany, pozíció, aktív státuszok, hátizsák, felszerelt fegyver/páncél/
pajzs, **a fegyverek fejlesztési szintje** (`WEAPON_UPGRADES`), szint és seed
  (a pálya ugyanaz lesz), valamint a `FINAL_BOSS_DEFEATED` jelző (az 1. szint
  felfelé vezető kapujához).
* **Perzisztens szintek:** minden járt szint állapota megmarad a memóriában és a
  mentésben (`FLOOR_STATE` sorok): megölt ellenségek, élő szörnyek HP-ja és
  pozíciója, kinyitott ládák, átkutatott kupacok, kiürült földi loot, kioldott
  csapdák, a kinyitott ajtók és a tetemek. Fel-le lépcsőzéssel nem lehet újra
  farmolni.
* A parser hibatűrő: kihagyja az üres sorokat és a `#` kommenteket, ismeretlen
  mezőkről/tárgyakról figyelmeztet, hiányzó kötelező mező vagy rossz szám
  esetén érthető magyar `SaveError`-t ad (nem crash-el).

Példa a fájlra:

```txt
# Shattered Baldurs' Dungeon - emberi olvasásra szánt mentés
VERSION=1
SAVED_AT=2026-11-30T18:55:32
SEED=4242
DUNGEON_LEVEL=5
ZONE_NAME=Csatornarendszer
CLASS=harcos
NAME=A Mélység Vándora
LEVEL=3
XP=1200
HP=41
MAX_HP=58
THAC0=18
BASE_AC=10
POS_X=512.00
POS_Y=384.00
POS_Z=0.00
STR=17
...
ACTIVE_EFFECTS=shield:6.20
WEAPONS=sword,dagger
WEAPON_UPGRADES=sword:2,dagger:1
EQUIPPED_WEAPON=sword
EQUIPPED_ARMOR=chain
EQUIPPED_SHIELD=buckler
ITEM=heal_potion|QTY=3
ITEM=upgrade_scroll|QTY=1
ITEM=poisoned_dagger|QTY=2
```

### Tárgyak, fejlesztési tekercs és 3D tooltip

![Felszerelés és hátizsák nézet 3D tárgykártyával](docs/screenshot_inventory.png)

*A felszerelés/hátizsák nézet (`I`): a bal oldali színpadon a hős 3D modellje
húzással 360°-ban forgatható, alatta a hét felszerelési slot (fej, pajzs/bal
kéz, páncél, fegyver/jobb kéz, nyaklánc, két gyűrű). A jobb oldali 5×6-os
rácsból (legfeljebb 5 oldal = 5×30) a tárgy a hozzá illő slotra húzható: a
legális célslot halvány citromsárgával világít, és a hősmodell azonnal
frissül. Kétkezes fegyvernél a pajzshelyen piros X jelzi, hogy a második kéz
foglalt. Bal klikk használat/felszerelés, jobb klikk eldobás, Shift vagy
középső klikk vizsgálat.*

* **Kategóriák:** italok (gyógyital, nagy gyógyital, **ellenméreg ital**, védőital,
**erő itala**), tekercsek (gyógyító, **fejlesztési**), fegyverek (kard, tőr,
**mérgezett tőr**, buzogány, pálca, **vadász íj**, **lándzsa, hosszúkard, pallos**),
páncélok (köpeny, bőr, lánc, lemez), pajzsok (kis pajzs, sárkánypajzs),
gyűrű/pálca/élelem. Mindegyikhez tartozik saját 3D modell és saját ikon-szín.
* **Varázspálcák:** 13 fajta, földön, gyémántládában és ritkán a boltosnál.
  Nem fogynak el: sütés után 15–35 mp alatt töltődnek, fejlesztésenként
  0,75 mp-cel gyorsabban. Számok +0-tól +15-ig: `docs/VARAZSPALCAK.md`.
* **Növények és magok:** 11 mag, 13 növény kidolgozott szabályokkal. A mag eldobva
  vagy alád ültetve azonnal kinő, és arra hat, aki rálép: `docs/NOVENYEK.md`.
* **Alkímia:** régiónként egy üst áll a laborban (a régió 3. vagy 4. szintjén).
  Három magból egy ital főzhető, a receptek: `docs/NOVENYEK.md`.
* **Szintváltás:** lépcsőnél, zuhanáskor és betöltéskor a régió borítóképe
  jelenik meg; új régió elején rövid történet is. Bármely gomb továbblép.
  A képeket a `helper/render_region_covers.py` készíti a játék modelljeiből.
* **Mérgezett tőr halmozása:** minden további megtalált példány `qty += 1`, a
  hátizsákban `x2`, `x3`… jelenik meg, a tooltip és a `.txt` mentés
  (`ITEM=poisoned_dagger|QTY=N`) is a pontos darabszámot mutatja.
* **Ellenméreg ital:** általános zsákmány minden zónában (földön, ládában,
  szörnyejtésként, szintenként legalább egy biztos példány), nem kasztfüggő és
  nincs 2 darabos korlát. Eltávolítja a mérgezést/maró nyálkát, majd 30 mp-re
  védelmet ad: +5 mentés a méreg ellen és felezett méregsebzés.
* **Kaszttól független loot:** a fegyver- és páncélzsákmány minden kasztnál
  ugyanabból a zónatáblából generálódik (föld, láda, ellenfél); a kaszt csak a
  használat kényelmét (STR-követelmény, stílus) befolyásolja.
* **Felszerelés kézzel:** felvételkor a fegyver/páncél/pajzs **soha nem
  szerelődik fel automatikusan**, és a korábbi darab sem törlődik. Az `I`
  ablakban a bal oldali karakterpanel hét slotja mutatja a viselt darabokat:
  a jobb oldali rácsból a tárgy a slotjára húzható (a legális célpont halvány
  citromsárga kiemelést kap), vagy bal klikkel felszerelhető. A rácsban `[X]`
  jelzi a viselt darabot, a lecserélt felszerelés `xN`-ként megmarad. A
  szűrőgomb a rácsot Mind / Fegyver / Páncél / Tárgy nézetre váltja, a
  színpadon a hős húzással forgatható, a pajzsot vagy sisakot a rácsra
  húzva le lehet venni.
* **Ismeretlen felszerelés:** a talált fegyver, páncél és pajzs semmivel sem
  árulja el, hogy fejlesztett, bűvölt vagy átkozott: se név, se szín, se ikon,
  se sorrend, se ár. Egyetlen kivétel az **Ősi** bűvölet, az azonnal látszik.
  Felszereléskor derül ki az átok és a bűvölet, és ekkor mutatja a páncél a
  valódi AC-t is (átok esetén a rosszabbat). A pontos `+N` / `-N` teljes
  azonosításkor látszik: 150–300 megtett csempe után vagy Azonosítás tekerccsel.
* **Átkozott tárgy viselése:** az átok büntetése (THAC0, sebzés, AC) csak
  felszerelve hat. Viselve nem vehető le, nem cserélhető és nem dobható el,
  amíg Átoktörő tekercs (vagy 33% eséllyel Fejlesztési tekercs) fel nem oldja.
  Átoktöréskor a `-N` büntetés `+N` fejlesztéssé válik.
* **Almanach (`J` vagy HUD gomb):** mutatja, melyik fegyvert, páncélt, italt és
  tekercset ismered, és hányadik szinten találtad; a *Szintek* lap szintenként
  sorolja a leleteket. Az italok és a tekercsek futásonként nulláról indulnak, a
  fegyverek és a páncélok örökre megmaradnak. Egy betelt lapot felugró szöveg
  ünnepel.
* **3D páncélréteg és élő modell:** a karakter modellje a viselt páncélhoz
  (vászon, bőr, szegecselt, lánc, pikkely, lemez), pajzshoz, sisakhoz és a
  kézben tartott fegyverhez igazodó réteget kap; csere/levétel után a
  sziluett az inventory színpadán és a 3D pályán is a következő képkockán
  azonnal frissül.
* **Ajtók és rálátás:** a csukott ajtó elzárja a látót (fal, lény, fáklya és
  piros karika sem látszik mögötte); rálépéssel vagy `E`-vel kinyílik, és
  `E`-vel ismét be lehet csukni (a mögötte lévő terem újra rejtve). Az ajtó
  szárnya pontosan 90 fokkal fordul el a sarokpánt körül, és nyitva is a helyén
  marad. A Goo mintája **fekete, enyhén áttetsző** (alpha 208), nem zöld; a
  teste 2 csempe körüli, a széles (30 px sugarú) hitboxához igazítva. A Goo
  csak akkor észlel és támad, ha rálát a hősre (legfeljebb 11
  csempe); a szellemek falon át sem lőnek.
* **STR-követelmény:** a fegyvereknél (pl. lándzsa 11, hosszúkard 13, pallos
  15, nagykard 16, nagy csatabárd 17) minden hiányzó STR pont **−3 találat**
büntetést ad; a páncéloknál (szegecselt 11 … lemez 15) és a nagy pajzsnál
minden hiányzó pont **+1 AC**-t ront (max +4, illetve +3). Az **erő itala**
állandó +1 STR-t ad, és minden 5. szinten (5, 10, 15, 20, 25) **3 darab**
közül 2 a szintkulccsal nyitható zárt ládában van.
* **Ládák / csontkupacok:** a láda **előtti járható mezőre lépve automatikusan
kinyílnak**, és a napló tételesen kiírja a benne talált tárgyakat és aranyat
(kattintás/`E` továbbra is működik). A felkutatott csonthalom `ÁTKUTATVA`
címkét kap, és nem fosztható ki újra. A csontkupacból ritkán (18%)
**ellenséges szellem (wraith)** kel ki és megtámad.
* **Fejlesztési tekercs (`upgrade_scroll`):** az 1., 3., 5., … szinten
biztos található a rajt közeli padlón, és 8% eséllyel láda is tartalmaz.
Használatkor (`I` → kattints a tekercsre) megnyílik a fegyver- **és
páncélválasztó**: a kiválasztott tárgy `+1` szintet kap, egészen a **`+20`-as
plafonig** (`+1`, `+2`, … `+20`); a plafonon a tekercs nem fogy el, és a
választó `MAX` jelzést mutat. Fegyvernél minden szint `+1` sebzés (kockabónusz) és `+1`
támadásbónusz; páncélnál `-1` AC, két szintenként `-1` STR-igény, és a
fejlesztés helyreállítja az állapotot. A fejlesztett tárgy saját `+N` kulccsal
kerül a hátizsákba és a boltba, így soha nem olvad össze a `+0` példánnyal.
* **Gyorshelyek (1–6):** rövid nyomásra a slot tárgya/képessége aktiválódik;
  **2,5 mp nyomvatartásra** (a sloton körkörös töltésjelző mutatja a hátralévő
  időt) megnyílik a gyorshely-csere, ahol bármely hátizsák-tárgy vagy
  kasztképesség a slotra tehető. A csere-panel tárgylistája **1/2, 1/3 …**
  oldalakra tördelődik (görgő vagy nyilak), és minden sor a tárgy saját 3D
  ikonját mutatja; az utolsó oldalon nincs jobbra nyíl. Az inventory alatt külön
  **szuperképesség-panel** mutatja a kaszt különleges képességeit; két slot
  kattintással felcserélhető, és a gyorshelyek ezzel szinkronban maradnak.
  Dobófegyvert (dárda, shuriken, hajítólándzsa, hajítóbalta, bumeráng) a
  gyorshely nem szerel fel, hanem **eldob**: a cél felé poolozott, árnyalt
  **gömb** repül (nem a fegyver 3D modellje), találatnál kopik, és ha még bírja,
  a földre esik (`F`). A tartósság `.../1` állapotánál a napló figyelmeztet;
  ha elfogy, piros **ELTÖRT** jelenik meg, és a fegyver véglegesen megsemmisül. Az étel és minden **megivott**
  potion használata (gyorshelyről vagy inventoryból) **2 mp cooldownnal** jár;
  az ártalmas italok (Folyékony láng itala, Bénító gáz itala, Mérgező gáz
  itala, Maró gáz itala) **ismeretlenként megivásra kerülnek**, ismertként pedig
  **csak eldobhatók**, és a területük a hőst is sebzi. A pontos hatásokat lásd az
  [Italok, ismeretlen felismerés és területi hatások](#italok-ismeretlen-felismerés-és-területi-hatások)
  szakaszban.
* **Bolti árak:** a vétel/eladás egységes `item_buy_price` / `item_sell_price`
  számításból jön (tier, kocka, AC, hatótáv, fejlesztési szint). A `+1`+
  tárgyak külön, zöld szekcióban jelennek meg, és lényegesen drágábbak; az
  **Ankh kizárólag a boltosnál** vásárolható.
* **Különleges felszerelés-összhangok:** a felszerelt készlet darabjai passzív
  bónuszt adnak (a képességfa nélkül is): **Pajzsfal** (egykezes penge +
  közepes pajzs, `-1 AC`), **Kétkezes súly** (`+2 sebzés`), **Vadász összhang**
  (íj/nyílpuska + könnyű páncél, `+2 találat`), **Rúnaösszhang** (mágikus
  fegyver + köpeny, `+2 sebzés`), **Védőfal** (lemezvért + nagy pajzs,
  `-1 AC`) és **Orgyilkos összhang** (tőr + bőrvért, `+1 találat`). A bónuszok
  a karakterlapon és az inventory fejlécében (`Különleges bónusz: …`)
  látszanak, a fejlesztett példányok is megtartják őket. **Kétkezes fegyver**
  (nagykard, csatabárd, pallos, hadikalapács, alabárd, nagy csatabárd, háborús
  kasza) mellett a felszerelt pajzs **pihen**: nem ad AC-t, a pajzs-összhangok
  (Pajzsfal, Védőfal) nem aktiválódnak, és a 3D modellen sem jelenik meg. A
  pajzs a slotban marad, és egykezes fegyverre váltva azonnal visszatér.
* **Inventory tooltip:** ha az egeret a hátizsák egy sora fölé viszed, a tooltip
  az adott tárgy **élő, lassan forgó 3D modelljét** mutatja (`render3d/preview.py`),
  1–2 tömör sorban a hatást, fejlesztett fegyvernél pedig **zöld `+N` jelzést**
  és `Fejlesztve: +N szint` feliratot. A sebzés mindenhol emberi sávként
  (`Sebzés: 9–13`), a páncél/pajzs pedig `Védelem: 2 pont (AC −2)` formában
  jelenik meg, egyezve a karakterlap AC-értékével. A tooltip mindig a legfelső
  rétegen van: a boltos ablaka fölött is látszik, a saját és a boltos tárgyainál
  egyaránt. Az **inventory, a bolt vétel/eladás oldala és a Fejlesztési
  Tekercs célpont-választója bal/jobb nyilas lapozóval (pl. `1/2`) lapozható**;
  a jobbra nyíl csak akkor jelenik meg, ha van még következő oldal.

### Italok, ismeretlen felismerés és területi hatások

* **Ismeretlen italok:** a **Gyógyital** (`heal_potion`) kivételével minden ital
  `*szín* színű varázsital` néven indul. Amíg ismeretlen, a használat
  **megivás**, nem eldobás: az első korty felismeri a típust (a típus minden
  további példánya is ismertté válik), és a hatás azonnal érvényesül. A
  Gyógyital futáskezdettől ismert.
* **Ismert kártékony italok:** a Folyékony láng itala, a Mérgező gáz itala, a
  Bénító gáz itala és a Maró gáz itala ismertként **csak eldobható**. A földre
  dobott üveg területi hatást hoz létre, amely a hőst is sebzi; a napló nem
  ír ki ellenségszámot.
* **Folyékony láng itala:** ismeretlenül megivva **10 mp égés** sújtja a hőst, és a
  karakteren 3D lángok jelennek meg. Eldobva **2,8 mp-ig** égő tűzfelület
  keletkezik; a benne állók **10 mp égést** kapnak. **Vizes blokkra lépve az
  égés azonnal elalszik**, különben a 10 mp letelte után szűnik meg.
* **Mérgező gáz itala:** a felhőbe lépve **10 mp mérgezés** indul, bent folyamatos
  méregsebzéssel; kilépéskor legfeljebb **3 mp utóhatás** marad. Az
  **Ellenméreg** (és a Purity) a mérgezést azonnal megszünteti.
* **Maró gáz itala:** sárgászöld maró felhő, amely a benne állóknak folyamatos
  savsebzést és **maró nyálkát** okoz; kilépéskor **3 mp rövid utóhatás** marad.
  A hőst is sebzi, és nem ír ki ellenségszámot.
* **Bénító gáz itala:** a felhőben állókat **Stun** (kábultság) alá vonja; a
  hőst is érinti, ellenségszám-kiírás nélkül.
* **Levitáció itala:** 20 mp-ig tart; a hős **átkel a szakadék (`chasm`) csempéken**
  anélkül, hogy beleesne. Ha a hatás szakadék fölött jár le, a hős **fixen
  `0.5 * max_hp`** sebzést kap, majd a legközelebbi járható peremre kerül; God
  Mode és Ankh-védelem esetén a sebzés elmarad.
* **Elmevízió itala:** 20 mp-ig a minimap **minden élő ellenséget**, a bosst és a
  lépcsőket is megjeleníti, akkor is, ha az adott csempe nincs a látótérben
  vagy még nincs felfedezve; a lejárat a boss legyőzéséig továbbra is rejtett
  marad. A csapdák falon át történő felfedése ettől független marad.

---

## 5. Szabályok és képletek

Minden dobás a `game/core/dice_and_rules.py`-ban, seedelhető `DiceRoller`-en
keresztül történik, és bekerül a Combat Logba.

### Statisztikamódosító

```
mod(S) = floor((S - 10) / 2)
```

Példa: 16 → +3, 14 → +2, 10 → 0, 8 → −1. A játékos statjai 3–20 közöttiek.

### Armor Class (AD&D: kisebb a jobb)

```
AC_eff = AC_base + AC_armor + AC_shield + AC_misc + AC_gear - DEX_bonus + AC_status
AC_armor = armor.ac_mod + max(0, armor.str_req - STR)      # max +4
AC_shield = shield.ac_mod + max(0, shield.str_req - STR)   # max +3
```

A `DEX_bonus` pozitív értéke **levonódik**, a pajzs és a védővarázslatok szintén
csökkentik az AC-t. A játékos AC-bontása az inventory ablakban látható
(`AC 6 = 10 -2 páncél +0 pajzs -2 ÜGY +0 státusz`).

### Támadásdobás (THAC0)

```
roll   = d20 + STR_hit_mod + PROF_bonus + MISC_hit_mod
találat, ha THAC0 - roll <= AC_eff      (azaz roll >= THAC0 - AC_eff)
```

* természetes 20 → mindig találat + kritikus (a sebzéskockák duplázódnak),
* természetes 1 → mindig mellé,
* a Combat Log kiírja a pontos számokat, pl.
  `d20(15)+STR(+3)+Prof(+2)+Misc(+1)=21 | THAC0 19 vs AC 3 (kell: 21 >= 16) -> TALÁLAT`.

`F11` (debug) átkapcsol a klasszikus **Attack Bonus vs. AC** módra; ott az AC-t
`20 - AC_eff` konverzióval használjuk, így ugyanazok az AC-értékek működnek.

### Sebzés

```
Dmg_raw   = max(1, Dice(N, M) + STR_dmg + Weapon_mod + Buff_mod)
kritikus  = Dice(2*N, M) + módosítók
Dmg_final = max(0, floor((Dmg_raw - FlatDR) * (1 - Resist%)))
```

Kockajelölés: `NdM + K` (d4, d6, d8, d10, d12, d20, d100). A napló a dobott
kockákat is kiírja (`2d6[4,5]+3 = 12`).

### Mentődobások

```
Save_roll = d20 + Save_bonus + CON/WIS/DEX_mod
siker, ha Save_roll >= DC
```

Sikeres mentés fél sebzést ad (telegraphok, csapdák, lézer), illetve elkerüli a
státuszhatást.

### Státuszhatások

`Égés`, `Maró nyálka` (AC +2, víz lemossa), `Méreg`, `Vérzés`, `Kábultság`
(megszakítja a windupot), `Lassulás`, `Legyökerezve`, `Vakság` (AC +3),
`Hit pajzsa` (AC −2), `Áldás`, `Gyengülés`, `Csatakiáltás` (+2 támadás/sebzés,
AC −1), `Vadászjel` (AC +3, +4 sebzés találatonként), `Ellenméreg-védelem`
(+5 méregmentés, felezett méregsebzés). A kábultság a `windup_time` alatt
megszakítja a támadást; a mentődobás bizonyos forrásoknál megelőzheti.

### Szintlépés

XP-küszöbök: 0 / 150 / 400 / 900 / 1800 / 3200 / 5200 / 8000 / 12000 / 17000 /
24000 / 33000. Szintenként +1d10+CON HP, −1 THAC0, 3 szintenként +1 támadóbónusz.

---

## 6. Zónák, szintek és főellenségek

| Szintek | Zóna | Főellenség | Kulcsmechanika |
|---|---|---|---|
| 1–5 | Csatornarendszer | **Goo** (5., **100 HP**) | maró csapás; **Pump up**: felfújódó fekete test, `!!!`, 2 csempés veszélyzóna, ami kilépéssel vagy rálátás megszakításával megszakítható; vízben **pontosan 1,25 mp-enként** regenerál (2 HP/lépés), a víz lemossa a maró nyálkát |
| 6–10 | Börtön Katakombák | **Tengu** (10., **200 HP**) | csak rálátással, látótávolságon belül ébred (falon át nem támad); teleport, suriken, 2. fázisban füstbombák + csontváz-idézés |
| 11–15 | Barlangok / Bányák | **DM-300** (15.) | 4 sorrendben törhető kristály: az aktív felé a drótokon és a vízen vándorló szikrák mutatnak, az átlós–függőleges–átlós–vízszintes villámokkal védekezik, elpusztítása után a gép 10%-kal gyorsabb és erősebb; pajzs alatt is üldöz és 2,5 mp-ként áttör egy falat; 5 mp elérhetetlenség után 1→5 csempe széles gázsávot lő (4 HP/1,5 mp); áramütés 5–15 HP/1,25 mp; halál: robbanás, majd a kapu a hős 10 csempés közelében süllyed el; sok kis, jól olvasható omláskör földrengés-porttal, találatnál 2–5 mp kábultság (Space: szünet) |
| 16–20 | Törp Metropolisz | **Törp Király** (20., **400 HP**) | egyszerre legfeljebb 4 csatlós, mindegyik idézést talajjel előz meg (csontok: ghoul, méregzöld fény: szerzetes, fekete átok: varázsló); legfeljebb 2 életkapocs, amelyen át a király is sérül; 2. fázistól szerzetes, 3.-tól varázsló is, a 4.-ben 7,5 mp-ként véletlen csatlós; a tetemek 8–9 mp után egyszer felkelnek (E / szentelt víz véglegesít), **4 fázis** (75/50/25% HP-nál), arénamozgás és gyorsuló csapások |
| 21–25 | Démoni Csarnokok | — | láva, pit fiendek, mágusok, rune-csapdák |
| 26 | A Szem Trónterme | **Yog-Dzewa** | lézer telegraph fedezékkel, 4 ököl a 75/50/25/15% HP-nál, amíg ököl él: a szem csak 15% sebzést kap |

### Yog-Dzewa részletek

* A hatalmas szem a terem közepén áll, és 3,2–6,6 mp-enként **telegrapholt
  lézersugarat** tölt: a vonal és a veszélyzóna **2,1 mp-en át** látható a lövés
  előtt (töltés-jelzés + szöveges figyelmeztetés), a fázisokkal 1→4 sugár
  indul. Az oszlopok/falak blokkolják (raycast + LOS), sikeres ÜGY-mentés fél
  sebzést ad, és a sávból kilépve a támadás elkerülhető.
* **4 küszöb** (75%, 50%, 25%, 15%): mindegyiknél megjelenik egy **Ököl**:
  * *Föld Ökle* — földrengés + gyökerezés,
  * *Tűz Ökle* — tűznyom és égés,
  * *Sötétség Ökle* — árnyékrobbanás + vakság,
  * *Éhség Ökle* — apró szemeket szül és szívja az életerőt.
* **Sebezhetőségi szabály:** amíg bármelyik ököl él, a szem
  `damage_multiplier = 0.15` (85% redukció). Az összes aktuális ököl
  elpusztításakor a pajzs lekapcsol, a szem teljes sebzést kap, a következő
  küszöbnél új ököl jelenik meg.

### Ghoul-mechanika

A `ghoul` / `ghoul_dwarf` / `royal_ghoul` szörnyek halálukkor **tetemet**
hagynak. A tetem 7–9 mp múlva egyszer felkel (a HP 60%-ával), kivéve, ha:

* a játékos `E`-vel megsemmisíti (közel kell állni), vagy
* szentelt vízzel / tűzveszélyzónával megsemmisül.

A másodszor megölt ghoul (`revive_count = 1`, `is_permanently_dead = true`)
véglegesen meghal: nem hagy új tetemet, nem kel fel és nem spawnol vissza a
szinten. A napló figyelmeztet, amikor a tetem remegni kezd.

---

## 7. Tesztek

```bash
python -m unittest discover -s tests -t .
```

Több mint 1240 teszt, többek között:

* kockajelölés parse/határok/seed-determinizmus,
* `mod(S)`, AC-képlet, THAC0 találat/mellé, nat 20 kritikus, nat 1,
* kritikus dupla kockaszám, FlatDR + %-os ellenállás, minimum sebzés,
* mentődobás siker/kudarc,
* státusz tick/lejárat/lemosás,
* windup megszakítása kábultsággal, cooldown, lőtáv,
* lövedék és lézer blokkolása fallal/oszloppal,
* csapda egyszeri aktiválódása, sav lemosása vízben, ghoul feltámadás és
  véglegesítés,
* mind a 26 szint generálása + BFS-összeköttetés start ↔ stairs,
* mind az öt boss fázisai, DM-300 négy kristálya és sorrendi sebezhetősége,
  Tengu idézés, Yog 4 küklöbe és pajzslogika,
* headless játékciklus, szünet befagyasztása, floor-váltás, debug-ugrás,
* `.txt` mentés roundtrip (kaszt, HP, XP, tárgyak, státuszok, pozíció), kommentek,
  hiányzó mező, rossz szám, sérült mentés a listában,
* 3D mesh-ek, kasztonkénti játékosmodellek, tagolt hős rig (törzs, fej, két kar,
  két láb), kézben tartott fegyverek és az új íj-modell, 180°-os
  modell-orientáció (a hős a mozgás/célzás irányába néz), álló helyzetben
  megálló lábak, kamera
  vetítés/visszavetítés, mind az öt boss-szint renderelése,
* Tengu **200 HP**-val, aki csak észlelés (rálátás + látótávolság) után
  támad, 1 pixeles elmozdulásra azonnal követő kamera, étel-jóllakottság
  (hús 120 mp, gyümölcs 60 mp, kenyér 30 mp, halmozás 300 mp / 5:00 plafonig),
* minden kaszt mindhárom képességének látható effektje, 5 HP alatti vérzés,
* ablakbezárás (X) és menü-kilépés háromopciós megerősítő ablakkal, mentési
  slotválasztó felülírás-megerősítéssel és teljes slot-adatokkal,
* négy kaszt és a főmenü új játék → kasztválasztás → indítás folyamata,
* A* útvonal, kattintásos mozgás és zöld jelölő, láda/csontkupac interakció,
  fel/le lépcső és az 1. szint popupja, 3 mentési slot, keybinding-csere,
* köd: felfedezetlen fáklya nem ad fényt, portrék betöltése,
* **stamina**: kasztonkénti 50 / zsivány 75, szintenként +10, futás fogyaszt és
  kifulladásnál sétára vált, regeneráció; álló és szünetelt hős lábai nem
  animálódnak,
* **közeli kamera és követés**: a zoom 1,55 csempéig megy be (kamera ~1,1
  csempe magasan), 0,4 pixeles elmozdulásra is azonnal újracentrál,
* **Mimic spawn**: a láda pontos helyén, szintskálázott HP/sebzés/AC, fix
  Fejlesztési tekercs, a láda eltűnik,
* **Erő italok**: 5/10/15/20/25. szinten 3 darab, ebből 2 a kulcsos zárt
  ládában,
* **előre fejlesztett loot**: `+1/+2/+3` nevek, kategória és modell-feloldás,
  felvételkor a fegyver szintjébe olvad,
* **fegyvertár/páncélok**: 29 fegyver, 6 páncélszint STR-követelménnyel és
  AC-büntetéssel, 4 pajzs, mindegyiknek saját mesh-e,
* **ajtók**: nyithatók és becsukhatók, a becsukott újra elzárja a rálátást;
  a keret és a szárny pontosan a falnyílásban ül, a vízszintes átjáróban az
  egész doorway 90°-kal elfordul,
* **God Mode**: `godmode` begépelésre sebezhetetlenség, végtelen stamina és
  999 sebzés, log- és képernyő-üzenettel,
* **bolt-kilépés**: Esc / Bezárás gomb / háttér / mozgásgomb, újranyílás-gátló
  (a pult nem ragad be), a külön boltoszobában 16 tétellel,
* **börtön**: kisebb fáklyák, falon lógó csontvázak, kevesebb növényzet,
* **különleges szintek**: 10% dús, 5% nagy termek, 2% kút,
* **boltos**: 6/11/16/21. szinten, automatikus vásárló/eladó ablakkal és
  perzisztens készlettel,
* **ajtók**: szintenként max. 2 doorway, dupla szárnyú ajtókkal a széles
  átjárókban, mindegyik folyosó-szűkületben; a gyémántkamra és a bolt külön
  zsanéros ajtót kap,
* **szintkulcs**: 26/26 szinten 1 zárt láda + 1 kulcs a pálya túloldalán, a
  kulcs csak a saját szintjén nyit, a lépcső kulcs nélkül is elérhető,
* **Mimic**: 5%-os kapu, halvány vöröses-barna sablon, jobb loot,
  arany és gyémánt rang; **gyógykút**: 2%-os generálás, teljes gyógyítás +
  debuff-tisztítás, szintenként egyszer (mentés-roundtrip is),
* növények/indák/vízesések megjelennek a statikus geometriában,
* **gyógyital-skálázás**: kis 25% (15% azonnal + 10% tíz mp alatt), gyógyital
  45%, nagy 80%, mind mélységgel enyhén csökken és elállítja a vérzést;
* **szakadékok**: csatorna/börtön/barlang/törp/démon zónánként eltérő
  sűrűséggel, ugrás-megerősítő ablakkal, 90%-ban az alatta lévő szint egy
  járható mezőjére zuhanás, 10%-ban a gyémántkamrába, D&D zuhanássebzéssel,
  5–10 mp vérzéssel és sántulással;
* **gyémántkamra**: minden normál szinten zárt, zsanéros ajtós kamra, benne
  csonthalom a gyémántkulccsal és egy külön gyémántzáras láda; a kulcs nem a
  kamra ajtaját nyitja (nincs csapda);
* **Ankh**: halálkor elfogy, 35–50% HP-val, 3–5 mp halhatatlansággal éleszt fel
  egy random járható mezőn, két tárgyat megtart, a többit zöld hátizsákba teszi
  a szint egy másik pontján, és törli a felfedezett térképet; arany eső + fény;
* **szoba-loot szabály**: szobánként vagy láda, vagy csonthalom (5% mindkettő,
  10% üres szoba), így a loot kb. 35%-kal ritkább;
* **barlangi gombacsokrok**: sarkokban 3–10 gomba blokkonként, változó méretben;
  a 8+ gombás blokkon állva 20% eséllyel nem vesz észre az ellenség;
* **aranyérc**: 45–70°-os véletlen dőléssel kiálló rögök a falakon; széles
  átjáróknál oszlopok/fa barikádok (járható középpel);
* **bolt**: az eladott tárgy a felszabadult pulthelyre kerül ki vizuálisan is;
* **démoni csarnok**: teljes tűz/égés-immunitás, falba nem ragadó mágusok,
  vörös démoni harcosokat 30–45 mp-enként szülő spawner-szoba 3-as limittel;
* **refuge**: a feljáró lépcső szobájába nem lépnek be és oda nem támadnak a
  nem-boss ellenfelek; a bossok kivételek a szabad járkálás alól;
* **effektek**: piros `+` gyógyjelzések, szakadék fölött felszálló/halványuló
  szürke kockák, 45°-kal elforgatott zöld click-to-move jelző;
* **részletes modellek**: Yog-Dzewa (~1900 lap), 4 fázisú Törp Király,
  démonok/hellhound/pit fiend/abyss mage, valamint a nyélbe rögzített csatabárd
  és a valódi láncon lógó, tüskés láncos buzogány; az új ital-/kulcsmeshek.
* **kerek pajzs javítás**: a fa korong, a domború vas köldök, a vaskereszt és a
  szíjak mind a 0,205 sugarú peremen belül vannak; a kézben viselt pajzs a bal
  alkaron, a földön álló modell pedig a pereménél érinti a padlót (nem a láb
  alatt, nem a padló alatt).
* **kézben tartott fegyverek**: fegyvertípusonkénti markolatmagasság
  (`_GRIP_HEIGHTS`) és családonkénti hordási dőlés (előre és kifelé); a penge a
  tenyérből indul, nem a könyökből, és a támadás ívében sem csúszik a karba.
  A kétkezes fegyverek nagyobbak (0,78-as rig-skála, vastagabb test), és a hős
  mindkét kezével a markolaton tartja őket: a bal kéz az alsó markolaton van,
  a karok pedig minden pózban (állás, járás, rohanás, támadás, Kai) a fogáson
  maradnak.
* **vállpáncélok**: a vászon ruha kivételével minden páncél (köpeny, bőr,
  szegecselt, lánc, pikkely, lemez) háromrétegű, tagolt vállvasat és szegecset
  kap a hős rigjén.
* **törp város**: szőnyeg-tile-ok, `STATUE` csempék (ütköznek, de átláthatók),
  falra szerelt könyvtárpolcok, változatos törött falszakaszok,
* **tűz és növényzet**: égő polc lángra gyújtja a hozzá érő lényeket (a
  tűzimmunisakat nem), átterjed a szomszédos polcokra/fűre, a fű 4 mp alatt
  leég és hamu marad,
* **magas fű**: 30%-os rejtőzködés, azonos csempén azonnali észlelés, külön a
  gomba 20%-ától; a modell ~1,0–1,2 csempe magas,
* **csapdák – mind a 31 típus**: régiónként saját tábla és saját keretanyag,
  mentődobás nélkül, terjedő gáz-, tűz-, áram- és fagymezőkkel. Részletek és
  számok: [docs/CSAPDAK.md](docs/CSAPDAK.md),
* **csapdaállapotok**: `undiscovered` (a padlóba simul, halvány, emelés
  nélkül) → `discovered` (kiemelt betét, finom pulzálás) → `triggered`
  (0,75 mp-es felvillanás + térbeli effekt). Rejtett csapdát minden lépésnél
  40–30% eséllyel, vagy az `R` kereséssel biztosan veszel észre; fal vagy zárt
  ajtó mögül soha,
* **csapda-spawn**: csak a régió táblájából, az 1. szinten csak kopott dárda;
  szintenként 2 .. 3 + szint/5, a szobaszám szorzójával,
* **levendula színű varázsital**: ismeretlen nevű ital, de a 3D modellje
  kardos emberre hasonlító figura (nem üveg); a többi ital klasszikus
  nyakas-dugós fiola, a folyadék színére színezve.
* **viewerek**: a 26 szintes `ShatteredFloorViewer`, az interaktív
  `ShatteredNewFloorViewer` (irányítható hős, végtelen stamina,
  sebezhetetlenség, szintugrás), a minden tárgyat mutató
  `ShatteredItemViewer` és a minden ellenséget, bosst és NPC-t mutató
  `ShatteredEntityViewer` külön exe-ként is fordítható (`--target all`, ami
  a `new_floor` célt is tartalmazza).
* **seed viewer**: mind a 26 szint legenerálható, a galéria lapozható, a
  szabad kamera falakon át lát, a `find_anomalies` elkapja a lépcsőre tett
  díszt, a rossz ajtótájolást, a keret nélküli ajtót, az elérhetetlen
  lejáratot és az egymásra került tárgyakat.

Ezen felül: `python main.py --smoke-test` (90 képkocka valódi rendereléssel,
dummy SDL driverrel).

---

## 8. Ismert korlátok / következő lépések

* A 3D szoftveresen, egy processzormagon renderelt; a mérések és a gyorsítások
  leírása: [docs/SEBESSEG.md](docs/SEBESSEG.md).
* A modellek procedurális low-poly mesh-ek; `.glb`/`.gltf` betöltő nincs
  beépítve (a `.obj`-hoz hasonló loader a `models.py` registry mögé tehető).
* A főmenü zenéjén kívül nincs játékbeli hangeffekt; nincs multi-class; a kasztok a kezdő statokat/felszerelést, a
  3D sziluettet és a **saját, három képességes készletet** különböztetik meg.
* A HUD gyorsmentés gombja az 1. slotba ment; a játékmenü külön gombot ad mindhárom
  slotra.
* A köd zónánként a 10 Hz-es fényfrissítés miatt legfeljebb ~0,1 mp késéssel
  követi a hős fáklyafényét.
* Mozgás WASD-del és kattintással is; az útvonal egyszerű A*, nem taktikai
  csoportmozgás.
* A bossok arénája a generált utolsó nagyobb terem; kézzel tervezett arénák
  külön adatfájlban adhatók hozzá.
