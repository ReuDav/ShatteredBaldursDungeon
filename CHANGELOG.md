# Változásnapló

A verziószám három részből áll: **nagy átalakulás . új tartalom . hibajavítás**.
A letölthető fájlok a [Releases](https://github.com/ReuDav/ShatteredBaldursDungeon/releases) oldalon vannak.

## 1.5.1 – 2026-12-30

Sebességjavítás. A játékszabályok, a pályák és a mentések nem változtak, a kép szemre ugyanaz.

### Gyorsabb
A 25. szint volt a leglassabb: tele van csapdával, lénnyel és fénnyel. A mérések szerint a kirajzolt mozgó sokszögek több mint fele egyetlen képpontot sem adott a képhez.

- **Csapdák:** a zárt részeik hátoldala és a padlóra fekvő aljuk nem rajzolódik ki többé. A gyűrűk, tócsák és más vékony lapok mindkét oldalról láthatók maradtak. Mind a 31 csapdafajta képe ellenőrizve.
- **Pontnyi lapok:** a lények, tárgyak, csapdák és a hős egy-két képpontos lapjai kimaradnak, még a megvilágításuk kiszámolása előtt. A falaknál és padlóknál ez eddig is így volt.
- **Közös számítás:** a látható és a homályban lévő lények egy menetben készülnek, ugyanígy a csapdák is.
- **Élő portré:** a fej elfordítása ötször gyorsabb, ezért kisebb a rángás, amikor a hős nézelődik.

| 25. szint | 1.5.0 | 1.5.1 |
| --- | ---: | ---: |
| Mozgó sokszögek képenként, séta közben | kb. 1940 | kb. 1070 |
| Egy kép ideje, álló kamera | 27,3 ms | 22,7 ms |
| Lassú képek (p95), álló kamera | 37,2 ms | 29,9 ms |
| Egy kép ideje, séta közben | kb. 39 ms | kb. 35 ms |

A mérés egy más programokkal is terhelt laptopon készült, felváltva futtatva a két változatot. Az abszolút számok gépenként eltérnek, az arány a lényeg. A többi vizsgált szinten (2., 18., 26.) a különbség a mérési szóráson belül van.

### Ellenőrzés
- Ugyanazokat a képkockákat mindkét változattal kirajzolva a képpontok legfeljebb 0,02%-a tér el láthatóan, jellemzően a csapdák és lények szélén.
- Új tesztek (`tests/test_hidden_faces.py`): minden csapda három irányból nézve ugyanolyan-e, mint a kihagyott lapokkal együtt; a homályban lévő csapda sötétebb marad-e; helyesen fordul-e a portré feje.
- A leírás a [docs/SEBESSEG.md](docs/SEBESSEG.md) fájlban van.

## 1.5.0 – 2026-12-30

### Új: élő portrék
A bal alsó portré él, és mind a négy hősnél működik.

- **Nyugalomban** nézelődik (előbb a szeme mozdul, aztán a feje), pislog és lélegzik. Menet közben az út felé néz.
- **Harcban** összehúzza a szemöldökét, kritikus találatnál gonoszul vigyorog, sebzésnél fájdalmas az arca.
- **Sebesülten:** 50% élet alatt karcolások és kócos haj, 25% alatt véres arc és lüktető vörös háttér.
- **Mind a 29 állapothatásnak saját képe van**, például méreg, fagyás, vakság, láthatatlanság, levitáció vagy pajzs. Több hatás egyszerre is látszik.
- **A pozitív hatások** mosollyal, a hatás színében futó fényhullámmal és szikrákkal indulnak.
- **Szintlépéskor és Erő-növekedéskor** forgó arany sugarak és szikraeső jelenik meg a hős mögött.

### Új: SPD-stílusú alaprajz
- A bejárat, a kijárat és néhány szoba **zárt kört** alkot, a többi szoba ágként csatlakozik hozzá.
- A szobák **faltól falig** állnak, közös falban nyíló ajtókkal. Szintenként 22–40 ajtó van a korábbi 1–3 helyett.
- Nincs több hosszú, kanyargó folyosó: a leghosszabb átlagosan 8–10 csempe a korábbi 12–24 helyett.
- Szomszédos szobák össze is nyílhatnak, és hatféle összekötő elem köti össze őket: alagút, palló, peremjáró, pallós járda, körfolyosó, körpalló.
- Régiónként más színű parázs izzik a kiégett szobákban.

### Új: Tengu (10. szint)
- **Változó börtön:** a harc a bezárt cellában kezdődik egyre több mérgező csapdával, majd fél életnél Tengu vakító bombát dob, és a szint átalakul nyílt arénává. A csapdák között mindig marad szabad út hozzá.
- **Az aréna fegyverei:** visszaszámláló bomba, szélesedő tűzhullám, és a padlón maradó villámkristály, amely előre jelzi a következő csapását.
- Tengu nem sétál: minden életjelnél füstben eltűnik, és máshol bukkan fel. A leeső maszk ugyanaz, mint amit visel.

### Új: Yog-Dzewa (26. szint)
- A szem 1000 életponttal indul, és 700, 400, majd 100 életnél egy-egy öklöt hív. Amíg az ököl él, a szem sebezhetetlen.
- **Hat ököl, saját szabályokkal:** Lángoló, Mocskos, Rothadó, Rozsdás, Fényes és Sötét. A szem közelében sebezhetetlenek, ezért el kell csalni őket.
- Szakaszonként sötétebb lesz, és egyre több halálsugár jön, mindig előjelzéssel. A szem színe is változik: zöld, narancs, lila, vörös.

### Új: halálanimáció
A hős tárgyai szétrepülnek, ő elszürkül és hamuvá porlad, végül a koponyája a hamura esik. Kattintásra vagy az `R` gombbal átugorható.

### Változott
- A víz foltokban folyik át a szobákon, nem szobánként külön tócsákban.
- Szakadék csak a hozzá való szobákban van, sétaúton nem nyílik több véletlen lyuk.
- A régi mentések betölthetők, de a már bejárt szintek alaprajza megváltozik.

### Javítva
- A mély szintek elkészítése néha 10–24 másodpercig tartott, most legfeljebb kb. 3.
- A veszélyes szobához szükséges ital nem tűnhet el a szintről, és az éléskamra sem maradhat étel nélkül.
- Titkos szoba mögött nem lehet még egy titkos szoba.
- Ládakulcs nem maradhat a saját ládája szobájában, ha a többi szobát elönti a víz.

## 1.4.0 – 2026-12-30

### Új
- **Minden egyetlen programban.** Indításkor menü fogad: innen indul a játék és mind a kilenc eszköz (Edzőterem, Szintbejáró, Szintnéző, Tárgynéző, Lénynéző, Ikonnéző, Modellszerkesztő, Fegyverpróba, Ellenfél-felmérés). Egy eszköz bezárása után a menü visszajön.
- Ha valami hibával leáll, a menü kiírja, melyik fájlban van a részletes hibaüzenet.
- A verziószám a menükben is látszik.

### Javítva
- A Tárgynéző a csapdák átdolgozása óta nem indult el.

## 1.3.2 – 2026-12-29

### Javítva
- Fekete volt a pálya minden 16:9-nél magasabb ablakban (16:10, 4:3, 5:4).

## 1.3.1 – 2026-12-29

### Új
- Linuxos változat (Linux Mint 20+, Ubuntu 20.04+).

### Javítva
- A játék nem indult el többé, ha szabad kamerával lett elmentve (`'Game' object has no attribute 'player'`).
- Sérült beállításfájl vagy hiányzó hangrendszer már nem akadályozza az indítást.

## 1.3.0 – 2026-12-28

### Új
- 11 sisak és 4 fegyver: egykezes harci kalapács, wakizashi, ninjatō és mérgezett dobókés.
- Új alabárd; a hosszú kétkezes fegyverek méretarányosan hosszabbak.

### Javítva
- Szintkulcs nem kerülhet a saját ládája szobájába, és nem marad oltár nélküli oltárszoba.

## 1.2.0 – 2026-12-28

### Új
- Újraírt pályagenerálás: 34 szobaforma, 18 különleges és 9 titkos szobafajta.
- Képességfák és alkasztok mind a négy kaszthoz.
- 13 varázspálca, 13 növény, alkímia, 31 csapda.
- Keresés gomb, Almanach, zárt ládák és utánzók, átdolgozott gnollok.

### Változott
- Gyorsabb kirajzolás minden szinten.

## 1.1.0 – 2026-12-28

### Új
- Élő főmenü, amely követi a napszakot, az évszakot és az ünnepeket.
- Új hős-, fegyver- és páncélmodellek, támadómozdulatok, görgethető hátizsák és bolt.

## 1.0.0 – 2026-12-24

- Az első teljes változat: 26 szint, 5 főellenség, 4 kaszt.
