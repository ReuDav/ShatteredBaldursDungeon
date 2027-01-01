# Változásnapló

A verziószám három részből áll: **nagy átalakulás . új tartalom . hibajavítás**.
A letölthető fájlok a [Releases](https://github.com/ReuDav/ShatteredBaldursDungeon/releases) oldalon vannak.

## 1.14.0 – 2027. január 1.

- Javítva: Tengu cellájának ajtaja rácsukódhatott a hősre, aki ezután semerre nem tudott lépni, a harci napló pedig végtelenül írta, hogy „Úticél kijelölve”. Aki így mentett, betöltés után magától kiszabadul.
- Javítva: a főellenfelek szintjén eltűntek a mellé dobott fegyverek.

### Goo

- Az 5. szint minden játékban más: két hurok keresztezi egymást Goo termében, és a terem négyféle lehet. A megkezdett játékok, amelyekben már jártál ott, a régi térképet tartják meg.
- A vízben másodpercenként 1 életerőt gyógyul. Ha egy ajtón át kimész a terméből, ahová nem tud követni, a legközelebbi vízhez kúszik, és ott másodpercenként 2-t.
- 50 életerő alatt szívósabb (jobb páncélosztály, 20%-kal kevesebb sebzés), és 33%-kal gyorsabban támad.
- A nem vágó fegyverek 20%-kal kevesebbet sebeznek rajta. Vág a legtöbb kard, tőr és fejsze, a dobókés, a sarló és a kasza.
- A dobófegyverek beleragadnak, és csak a halálakor hullanak ki belőle, a kulccsal együtt.
- A sarkokban sem lehet előle elbújni.

## 1.13.0 – 2027. január 1.

- A `Q` balra, az `E` jobbra forgatja a nézetet mindhárom kameránál, amíg nyomva tartod. Az ajtókat a `Ctrl` nyitja és csukja, és ez végzi a többi közeli műveletet is (láda, csontkupac, tetem). Reteszelni a `B`-vel vagy a `Ctrl`+`Q`-val lehet. A régi beállítások maguktól átállnak; amit te állítottál át, az marad.
- Javítva: a boltban az első eladás után hibával leállt a játék, ha az egér a pályán volt.
- Az 5. szint lejáratát vasrács zárja, koponyás zárral. Goo kulcsa nyitja, és a zárban marad: többé nem lehet vele a 6. szintre menni. Eddig gyalog a zárt lépcsőn is át lehetett sétálni.
- Tengu celláját is rács zárja, és csak a négy oldalcella egyikében talált kulcs nyitja. Goo kulcsa nem való bele.
- Tengu halála után két mező széles lépcsősor vezet a bányákba. A hős fokról fokra ténylegesen lejjebb megy rajta, a kamera vele együtt.
- A szintkulcs leírása és a zárak üzenetei nem árulják el, mi hol van.

### A Törp Király

- Halálakor a földre esik a **koronája**. Ha a fejedre teszed, a viselt páncélod hősi páncéllá alakul, és választasz három nagy képesség közül. A választás végleges.
- A hősi páncél mindent megtart, ami a páncélod volt: védelmet, fejlesztést, bűvöletet, átkot is. Mind a négy kasztnak és mind a nyolc alkasztnak saját kinézete van; a Kensai, aki nem hord páncélt, piros mellényt kap.
- A képesség csak a hősi páncélban működik. Ha másik páncélt veszel fel, a varázs átvihető rá, a régi páncél ilyenkor elvész.
- Harcos: Királyi ugrás, Lökéshullám, Kitartás. Varázsló: Elemi robbanás, Vad mágia, Térugró jelző. Zsivány: Füstugrás, Halálítélet, Árnymás. Kóborló: Szellempengék, A természet ereje, Szellemsólyom. Mindegyik 45 másodpercenként használható.
- Aki a Királyt már korábban legyőzte, a trónja előtt megtalálja a koronát.
- A Király viszkozitás bűvöletet visel: a sebzés felgyűlik rajta, és másodpercenként legfeljebb 3 életerőt veszít belőle.
- A négy ghoul egyszerre kel ki, 2,5 másodperccel azután, hogy a Király meglátott. Utána fázisonként 7,5, 5 és 4 másodpercenként jön egy-egy csatlós. Az utolsó fázisban 50% ghoul, 30% szerzetes, 20% varázsló.
- A Törp Király és Tengu a 2. fázistól 33%-kal, 50 életerő alatt 60%-kal gyorsabban üt.

## 1.12.1 – 2027. január 1.

- A követő kamera nem forog többé magától: az `A` és a `D` egyenesen oldalra léptet, a kép közben áll. Forgatni a jobb gombbal vagy a `,` és `.` gombokkal lehet, a középső gomb dupla kattintása visszaviszi a hős háta mögé.
- Belső nézetben a `Q` balra, az `E` jobbra fordít. Az ajtót itt a `Ctrl` nyitja és csukja, és minden mást is ez végez, amit a többi nézetben az `E` (láda, csontkupac, tetem). A `Ctrl`+`Q` reteszel.
- Az `F1` súgó bal oszlopa nem lóg ki többé a keretből.

## 1.12.0 – 2027. január 1.

### Automatikus frissítés

- Az indítómenü minden indításkor megnézi, van-e újabb kiadás a GitHubon. Ha van, letölti, ellenőrzi, kicseréli magát, és az új verzióval újraindul. A mentések és a beállítások megmaradnak.
- Csak az ellenőrzőösszegével egyező fájlt telepíti, és csere előtt próbaindítja. Ha bármi nem sikerül, marad a régi verzió.
- Játék közben nem cserél semmit: ha előbb elindítod a játékot, az új verzió a következő indításkor települ.
- Az indítómenüben az **F** gombbal vagy kattintással kikapcsolható. Internet nélkül minden úgy megy, mint eddig.

### Fegyverek a kézben

- Minden fegyver hossza a valódi arányokat követi. A katana a réginél másfélszer hosszabb, a vakizasi a katana kétharmada, a kardok, lándzsák, szálfegyverek és íjak is megnőttek, a tőrök maradtak.
- A fegyverek aszerint mozognak, amire valók: a tőrkard, a sai és a tőrkés szúr, a katana és a vakizasi vág, a szablya köröz, a csákány és a kalapács felülről sújt, a láncos buzogány messziről lendül, a hadikasza laposan arat.
- A vakizasi leírása is vágófegyver lett.
- A katana, a vakizasi, a szablya és a nindzsató az élével néz az ellenfélre; eddig a tompa foka járt elöl. Minden kard, tőr, fejsze és kasza úgy fordul a csuklóban, hogy a visszakezes vágásnál is az éle találjon.
- A hátizsák figurája ugyanaz a részletes modell, mint a játékban: köpennyel, a páncél minden darabjával, és ugyanúgy a markában tartja a fegyvert, a kétkezeset két kézzel.

### Kamera

- A követő kamera a hős háta mögül néz. A jobb gombot nyomva tartva körbeforog körülötte, fel-le húzva pedig alulról, hátulról vagy felülről látod.
- Új belső nézet: a hős szemével látsz, magad előtt a fegyvert tartó kezeddel. A `V` gomb vált a követő, a belső és a szabad nézet között; a görgővel teljesen ráközelítve is a belső nézetbe jutsz.
- A kamera nem megy át a falakon, hanem közelebb húzódik a hőshöz.
- A rögzített dőlésszög-beállítások kikerültek a menükből.

### Kulcsok

- Új modellt kapott az aranykulcs (eddig „szintkulcs”) és a gyémántkulcs. Az aranykulcs nyitja a szintek zárt ládáját.
- Új szintkulcs: kopott bronz, a fején koponyával. Az 5. szinten Goo ejti el, amikor meghal, és a lejáratot nyitja. A 10. szinten a négy oldalcella egyikében hever, és Tengu celláját nyitja, ahol a harc kezdődik.
- Régi mentéssel sem lehet elakadni: ha a szinten nincs kulcs, a zár magától enged.

### Tárgynéző

- A fegyvereknél, páncéloknál, sisakoknál és pajzsoknál négy gomb váltja a megjelenést: Sima, +1, +2 és +3 (a 0–3 billentyűkkel is). Az egyedi daraboknál nincs gomb, mert azok fejlesztve is ugyanígy néznek ki.

### Szétrobbanó kivégzés

- Ha egy kritikus csapás legalább másfélszer annyit sebez, mint amennyi életereje az ellenfélnek maradt, az ellenfél darabokra szakad: a saját teste cafatai repülnek szét, pattannak, a falnál megállnak, és egy ideig ott hevernek. A csontváz csontokra, a gólem kövekre hullik.
- Kai alatt minden ütés tökéletes, ott a sebzés nagysága dönt. Ilyenkor a Kensai hat mezős körében mindenki megrémül, és 3 másodpercig menekül előle.
- A képernyő beleremeg, és apró vércseppek is szállnak.
- A főellenfelek és az újra felkelő ghoulok nem szakadnak szét.

### A Kensai mesterségei

- A pontokat az első Baldur's Gate nyolc fegyvercsoportjára lehet elosztani: nagy kardok, kis kardok, fejszék, zúzó-, tüskés, szál- és hajítófegyverek, íjak. Az ablak felsorolja, melyikbe mi tartozik.
- A korábbi három csoportra költött pontokat betöltéskor visszakapod, és újra eloszthatod.

## 1.11.0 – 2027. január 1.

### Magas fű

- A magas fű eltakarja, ami mögötte van: te sem látsz át rajta, és a szörnyek sem látnak téged. Főellenfelek szintjén a szörnyek átlátnak rajta.
- Aki belelép, letapossa, a szörnyek is. A Kóborló alatt nem tűnik el: szürke, felszántott fű lesz belőle, és továbbra is takar.
- A Vadőr ugyanúgy átlát a fűvel benőtt részeken, mint eddig.

### Meglepetéstámadás

- Aki nem lát téged, vagy csak most kerültél a szeme elé (sarok, ajtó, fű, láthatatlanság), az nem tud védekezni: a csapás biztosan talál, és sárga felkiáltójel jelenik meg a feje fölött. Lövéssel és dobással is működik.
- A tőr, a mérgezett tőr, a tőrkés és az orgyilkospenge ilyenkor nagyobbat is sebez.
- Láncos buzogánnyal és túl nehéz fegyverrel nem lehet meglepni senkit.

### Ajtók reteszelése

- **Q:** becsukja és bereteszeli a közeli ajtót, újra megnyomva kinyitja. A gomb átállítható.
- A rád vadászó szörnyek dörömbölnek rajta, és hét ütés után betörik.

### Tekercsek

- A Fejlesztés és a Tükörkép tekercse után nincs 2 másodperc várakozás, és más tárgy várakozása sem tartja fel őket.

### Javítások

- Tengu halála után a játék nem áll le többé: sem a videókártyás rajzolás, sem a lövedékkel bevitt utolsó találat miatt.
- Ha a videókártyás rajzolás hibázik, a játék a hagyományos rajzolással megy tovább. Lefagyáskor a `fagyas.txt` rögzíti, hol akadt el.
- A fejlesztett sisak nem kerül többé a páncél helyére is. Az elrontott mentéseket betöltéskor helyrehozza a játék.
- A gyenge padlójú szoba ládáját rejtett aknák zárták el. Most nyílt szakadék választja el, és a szinten mindig van hozzá egy elérhető levitáció itala.
- Titkos szoba nem nyílik többé elérhetetlen helyről.

## 1.10.0 – 2026. december 31.

### Új felszerelés-képernyő

- Teljes képernyős, faragott kő és arany keret, középen a nagy, forgatható hőssel. Körülötte a felszerelés, alatta a páncélosztály, az életerő, a THAC0 és a sebzés, és hogy miből áll össze.
- Jobbra a hátizsák 3×8 hellyel, lapokra osztva, alatta a kijelölt tárgy nagy képe és leírása, legalul pedig a lábad előtt heverő tárgyak.
- **Mindent húzni lehet:** hátizsákból a helyére, a hősre, a gyorshelyekre vagy a földre, és vissza. Ami elfogadja a tárgyat, világít.
- A dobófegyvereknek tegez, a következő fegyvereknek gyorshely jutott.
- A kesztyű, a köpeny, a csizma és az öv helye már megvan, de ilyen felszerelés még nincs.

### Gyűrűk és nyakláncok

- Tizenkét gyűrű és négy nyaklánc, állandó hatással. Két gyűrű és egy nyaklánc viselhető; két egyforma gyűrű is összeadódik.
- Minden régióban legalább egy lapul egy ládában, a boltosnál pedig mindig van egy.

### Súly

- Minden tárgynak súlya van, a teherbírást az erő adja. Aki túl sokat cipel, lassabb, és nem tud futni.
- Az amulett, az Ankh, a kulcsok, a fejlesztési tekercs és az erőital nem nyom semmit.

### Fejlesztett fegyverek kinézete

- Minden sima fegyver külalakja változik a fejlesztéssel: +1-nél nemesebb acélt, sötét vereteket és vörös követ, +2-nél aranyozást, szárnyas keresztvasat és zöld követ, +3-tól kékes acélt, szarvakat és izzó rúnákat kap.
- Csak azonosított fegyveren látszik. Kézben, földön, röptében és az ikonokon is ugyanaz.
- A híres fegyverek (rúnapenge, orgyilkospenge, hadikasza, kőkesztyű, erőkocka) és az ostor megtartják a saját kinézetüket.

### Fejlesztett páncélok, sisakok és pajzsok kinézete

- Ugyanez a páncélokon, sisakokon és pajzsokon is: +1, +2 és +3 mind más külalakot ad, a hősön, a földön, a hátizsák figuráján és az ikonokon is.
- A legendás darabok (epikus páncél, epikus pajzs, agancsos sisak) nem változnak.
- Sárkánypajzs: teljesen új modell. Domború, lefelé csúcsosodó pajzs fémszegéllyel és arany sárkánnyal, a négy szintje négy külön színben.
- Nagypajzs: új, szögletes, ívelt modell. Simán acélpántos deszka ovális dudorral, +1-nél világos keresztpánt öt dudorral, +2-nél zöld-arany csillag, +3-nál lila mezőben arany griff.
- A páncélok és pajzsok ikonja és tollrajza elölről mutatja őket; eddig a hátuljuk látszott.

### Tizenkét gyűrű

- Az eredeti játék mind a tizenkét gyűrűje: Pontosság, Ősi titkok, Elemek, Energia, Kitérés, Erő, Dühöngés, Sietség, Hatalom, Mesterlövész, Kitartás és Gazdagság. Főleg a gyémántzáras ládákban várnak, +10-ig fejleszthetők.
- Lehetnek átkozottak: ilyenkor a hatásuk 0% vagy negatív, és nem jönnek le az ujjadról, amíg meg nem töröd az átkot.
- A Gazdagság gyűrűjének plusz lelete forgó fénysugarakkal jelenik meg.
- Puszta kézzel is harcolhatsz: húzd a fegyvert a hátizsákba. Az Erő gyűrűje az öklödet és az ökölfegyvereket erősíti.
- A Q billentyűs fegyvercsere megszűnt: így nem kerülhet véletlenül átkozott fegyver a kezedbe.

### Teherbírás

- Minden kaszt másképp bírja a súlyt, és négy fokozat van: Megterhelt, Túlterhelt, Roskadozó, és 175% fölött Mozdulatlan.

### Erőigény

- A fegyverek, páncélok, sisakok és pajzsok erőigénye az SPD létráját követi: fokonként 10, 12, 14, 16 és 18, a dobófegyvereké eggyel kevesebb. A nagy fegyverek (csatabárd, nagy csatabárd, nagykard, hadikalapács) 20 erőt kérnek.
- Egy +1-es darab 1, egy +3-as 2 ponttal kevesebbet kér.
- Akinek kevés az ereje, sokkal ritkábban talál, és soha nem üt kritikusat. A hátizsák piros kerettel jelzi, mennyi kellene.

### Nagyobb szintek

- A szobák száma a korábbi 175–200%-a, a zsákmány 135%-a, az ellenfelek száma és visszatérése 125%-a.
- A démonidéző már nem kerülhet a gyógyító kút termébe.

### Kiegyensúlyozott harc

- A páncél nem tesz többé sérthetetlenné: 0 alatt a páncélosztálynak csak minden második pontja számít, és -8 a legjobb érték. A szörnyek a mélységgel egyre jobban találnak.
- Nehéz páncélban kevesebb ügyesség érvényesül, a nagy pajzsok pedig kicsit lassítják a csapást.
- Minden fegyver sebzése és sebessége összehangolva: a jobb fokú fegyver erősebb, a gyors fegyver nem hízik aránytalanul az erőtől és a fejlesztéstől.
- A fegyver találati bónusza eddig kétszer számított, ez javítva.
- A tárgyvizsgáló kiírja a támadási sebességet is.

### Gyorsabb játék

- A 3D-lapokat a videókártya festi, ha van megfelelő; ha nincs, minden a régi módon megy tovább.
- Terheléskor a játék a legkevésbé látható részleteket hagyja el (távoli morzsák, sötétben lévő emlékek).
- Új modellt kaptak a parázsló repedések, a kihunyt tüzek és Tengu csapdái.

### Yendor Amulettje

- Új forma: arany kereszt négy színes kő között. A záró jelenetek is ehhez készültek, egy új közeli képpel.

## 1.9.0 – 2026-12-31

### Az Amulett Csarnoka (27. szint)

- Yog-Dzewa halála már nem zárja le a játékot. Mögötte egy falblokk lejárattá alakul.
- Lent hosszú híd vezet a semmi fölött egy gyertyákkal körülvett talapzathoz: ott lebeg **Yendor Amulettje**.
- Felvételkor te döntesz: itt véget ér a játék, vagy felviszed az Amulettet a felszínre. Az Esc és az Enter a folytatást választja, így véletlenül nem érhet véget a játék.

### Az átok

- Az Amulettet nem lehet eldobni, eladni, ellopni, és az Ankh sem veszi el.
- Fölfelé menet minden szinten legalább **3 ellenséget** kell legyőzni, mielőtt továbbmész. Különben az átok egy fokozattal erősebb lesz, és nem is gyengül vissza.
- Fent egy Amulett alakú ikon mutatja a fokozatot és azt, hány ellenség hiányzik még:
  - **zöld:** az átok alszik;
  - **sárga:** időnként magadhoz hív egy ellenséget 35 mezőn belül, és mindegyik erősebb. Az életerő és a sebzés szorzói a Shattered Pixel Dungeon felfelé vezető kihívásából valók, a patkány tízszeres erejétől a skorpió 1,1-szereséig;
  - **narancs:** 75 mező, az ellenségek 20%-kal gyorsabbak, a hős 20%-kal lassabb;
  - **piros:** az egész szint tudja, hol vagy. Az ellenségek 35%-kal gyorsabbak, a hős 50%-kal lassabb, és másodpercenként 1–2 életerőt veszít.
- A 20., 15., 10. és 5. szinten pihen az átok. Az első érkezéskor jóllaksz, minden negatív hatás elmúlik, és az életerőd teljes lesz.
- A felfelé úton minden szintre új ellenségek kerülnek, hogy mindig legyen kit legyőzni.

### Befejezés

- Az Amulettel a felszínre érve négy jelenet következik: napfelkelte a kijáratnál, út a főmenü kastélyához, az Amulett átadása a királynak, végül éjszakai ünnep a városban.
- A jelenetek szóközzel vagy kattintással továbbléptethetők. A hős a saját kasztja ruháját viseli.

### Parancssor

- `amulet [0-3]`: Amulett a megadott átokfokozattal. `ending`: a záró jelenetek. A `goto` már 27-ig megy.

## 1.8.0 – 2026-12-31

### 25. szint

- Ugyanolyan, sok szobás csarnok lett, mint a 21–24. szint. A nagy, ellenségekkel teli nyílt tér megszűnt.
- Mindig van rajta szoba alkimista üsttel, hogy fel lehessen készülni Yog-Dzewára.

### Démonidéző

- A démoni csarnokok minden szintjén (21–25.) lebeg egy vörös húsgömb a saját termében. 12,5–32,5 másodpercenként hasító démon mászik ki belőle; egyszerre legfeljebb három él közülük.
- Ha ütés közben az életereje 67%, majd 33% alá esik, akkor is előjön egy-egy démon.
- Halálakor szétrobban, és a helyén egy nagy gyógyital marad.
- Minden szétvert idéző 20%-kal csökkenti az esélyt, hogy a Yog-Dzewa elleni harcban szemsarjon és öklön kívül más ellenfél is megjelenjen. Ez a trón körül álló démonőrökre is igaz. Mind az öt elpusztítása után csak sarjak és öklök jönnek. A mentés megjegyzi, hol tartasz.

### Ellenfelek

- **Hasító démon:** 3 másodpercen belül a hősre ugrik. Vörös kereszt mutatja, hova érkezik; ha eltalál, 12 másodperc vérzést okoz. Oda céloz, amerre a hős fut, ezért szakadékba is ugorhat.
- **Gonosz szem:** lövés előtt láthatóan feltöltődik, lila fény áramlik a szemébe. Ha közben meghal vagy elkábul, a sugár elmarad. Halálakor 67% eséllyel egy jótékony magot, különben két harmatcseppet hagy.

### Gázok

- A bénító, a mérgező és a maró gáz sűrűbb, és a végén fokozatosan elhalványul.
- A mérgező és a maró gáz kb. feleannyit sebez, csapdából és eldobott italból is.
- A bódító gáz csapdája **bénító gáz csapda** lett: 3 másodpercre megbénít, utána 4 másodperc marad kimenekülni.
- A **Korrózió pálcája** keskeny gázsávot lő, amely oldalra szélesedik, mint a DM-300 mérgező gáza. Falon nem jut át.

### Javítás

- Szintváltás után a legutóbb használt pálca nem marad a hős kezében a fegyver helyett.

## 1.7.1 – 2026-12-31

### Új ellenfél: Elit Succubus

- A démoni csarnokokban (21–25. szint) ritkán, 1% eséllyel jelenik meg a sima ellenfelek helyett. Rózsaszín haj, fekete tiara, tűsarkú cipő és fekete ostor.
- Az ostor két csempéről is elér, és négyféleképpen csap: felülről, oldalról, alulról és visszakézből.
- Életereje a sima succubus 150%-a, sebzése a 125%-a. Az ostor csapása 67% eséllyel vérzést okoz.
- A hős mellé teleportál, és 15 másodpercre csábítja el. A sima succubusnál ez 10 másodperc.

### Succubus

- Új alak és új, fekete, fűzött felső. Járás és rúgás közben a szoknya a lábbal együtt mozog, a comb nem üt át rajta.

### Javítások

- **Törp Metropolisz:** a könyvtáras, bejárt szintek kb. kétszer gyorsabbak. A könyvespolcok, a szőnyeg alatti padló és a már bejárt termek sokkal kevesebb számolást igényelnek, és az égő polcok sem akasztják meg a képet.
- **Fagyás:** a fagyelementál találata után a hős előbb 2 másodpercig dermed (hópelyhek hullanak rá, lassabban mozog), és csak utána fagy meg 4 másodpercre. Korábban 30 másodperc volt. Olvadás után 4 másodpercig nem fagyhat meg újra, és 5 másodpercnél tovább semmi sem fagyasztja le.
- **Víz:** a termek többsége száraz. Az elöntött termek aránya kb. 35%-ról 2–15%-ra csökkent.
- **Fű:** sem szőnyegen, sem vízen nem nő.
- Néhány kulcstárgy láda vagy csontkupac mellé kerülhetett, ez már nem fordul elő.

### Látótér

- Amit a hős nem lát, arra 80%-os sötétség borul. A bejárt helyek halványan azért kivehetők.

### Növények és magok

- Célzáskor a teljes mező kijelölődik: zöld, ha a mag kinő, sárga, ha a földön marad, piros, ha oda nem dobható.
- Eldobott mag többé nem vész el: szakadékba vagy falba nem dobható, rossz talajról felvehető.
- Mind a 13 növénynek saját látványa van, amikor valaki rálép.
- A **Napfű** új modellt kapott. Másodpercenként 1 életerőt gyógyít, annyi másodpercig, amennyi a hős maximális életereje a rálépéskor. A **Vadőr** 10 másodpercre elléphet róla.

### Parancssor (`0` gomb)

- A nulla beírható, így a `goto 10` és a `goto 20` is működik.
- A keresés a név bármely részére illik, ékezet nélkül is. Tab és Shift+Tab lépked a találatok között, PageUp és PageDown lapoz.
- Új parancsok:
  - `set level <1-30>`, `points <db> [kör]`, `maxtree`, `subclass <név>`
  - `spawn <ellenfél> [db]`, `kill <all | név>`, `heal`, `effect <hatás> [mp]`
  - `vision` felfedezi az egész szintet, `tp` után a minimapra kattintva teleportálsz, `tp <stairs|up|shop|boss>` a fontos helyekre visz, `seed` kiírja a pálya magját
- A `nocooldown` már a játékban is használható, nem csak az edzőpályán.
- A parancsokkal kapott képességpontok és az alkaszt mentés után is megmaradnak.

## 1.7.0 – 2026-12-31

**Új ellenfelek, új harc.** A régebbi ellenfelek új, ízületekkel mozgó modellt kaptak. Mindegyik többféleképpen támad, és a fajtájához illő halálanimációval esik el. A harcmodor az eredeti Shattered Pixel Dungeon szabályait követi: a skorpió hátrál és lő, a tolvaj lop és menekül, a szerzetes hárít.

### Röviden

- 44 új ellenfélmodell, elöl a **Törp Királlyal**. Járás, legalább kétféle támadás és halál mindnek jár.
- Minden ellenfél külön szomszédos mezőről támad, és két ütés között is a hősre néz.
- A hős halála végignézhető jelenet, utána animálva jön a „MEGHALTÁL” felirat és a két gomb.
- Sima, hegyes pengék és új távolsági fegyverek a lépcsős modellek helyett.
- Animált elementálok és Yog-Dzewa-öklök, szívecskék az elcsábított hős körül.
- A mentések formátuma nem változott, a régi mentések folytathatók.

### Új ellenfélmodellek

- **Törp város:** Törp Király, ghoul törp, királyi ghoul, törp őr, törp szerzetes, idős szerzetes, törp varázsló, törp idéző, a négy elementál.
- **Csatornák:** csatorna-patkány, albínó patkány, csatorna-kígyó, óriás rák, remeterák, nyálkafolt, maró nyálka, goblin portyázó.
- **Börtön:** csontváz őrjárőr, rothadó fogoly, őrült tolvaj, őrült bandita, nekromanta, kísértő nekromanta, ghoul börtönőr, DM-100, gnoll sámán.
- **Barlangok:** barlangi denevér, barlangi szövő, kristálypók, szikla-gólem, bányaszellem, DM-200, DM-201.
- **Démoni csarnokok:** succubus, gonosz szem, hasító démon, óriás és savas skorpió, démon harcos, vörös démoni harcos, Szem-sarj.
- **Máshol:** vérszomjas pirája, pokolkutya, vérkultista, mélységi mágus.
- A DM-100 egy nagy lámpaszem négy hosszú lábon, a DM-200 és a DM-201 lánctalpas gép két hatalmas ököllel, ahogy az eredeti játékban.
- A gnoll harcosok, Goo, Tengu, a DM-300, Yog-Dzewa és öklei, a légyraj és a mimikek megtartották a modelljüket. Ők is kaptak második támadást és halálanimációt.
- Távolról egyszerűbb másolat látszik, ugyanazokkal a mozdulatokkal.

### Halálok

A csontváz darabjaira esik, a skorpió zöld savban terül el, a gólem kőhalommá omlik, a nyálka szétfolyik, az elementál kialszik, a köpenyes varázslónak csak az üres csuklyája marad. A DM-gépek felborulnak és alkatrészeikre hullanak, a Törp Király pedig térdre rogyva hamuvá szürkül.

### Hogyan harcolnak?

- **Helyezkedés:** a hős körüli nyolc mezőt osztják el egymás között. Aki nem fér oda, a közelben vár.
- **Óriás skorpió:** csak lő, legfeljebb 8 csempéről. Hátrál, ha közel mész hozzá, és a nyila 50% eséllyel megbénítja a lábad 6 másodpercre. A savas skorpió marást is okoz.
- **Őrült tolvaj és bandita:** ellop egy nem viselt tárgyat, és menekül vele. Ha elkapod, visszaadja; ha megsebzed, aranyat szór. A bandita vakít, mérgez és sántít is. Fejlesztett tárgyat, kulcsot és küldetéstárgyat nem visznek el.
- **Törp szerzetes:** 6–7 másodpercenként kivéd egy csapást, bármekkora is. Az idős szerzetes gyakrabban.
- **Barlangi szövő:** megmérgez, elszalad, és hálót lő rád.
- **Elementálok:** távolról lőnek, és közelről is ütnek.
- **DM-100** villámot, **DM-200** gázt, **DM-201** savgránátot használ.
- **Gólem:** egy másodperc figyelmeztetés után magához teleportál.
- **Hasító démon:** rád ugrik, és 50% eséllyel vérzést okoz.
- **Succubus:** 1/3 eséllyel elcsábít, az elcsábított hősből gyógyul.
- **Törp varázsló** és **idéző** gyengít, a **gnoll sámán** a fajtája szerint átkoz.
- **Csontváz:** amikor szétesik, a szilánkjai 1,5 csempén belül sebeznek.
- **Nekromanta:** a csontváza most már a kirajzolt csontkörben kel fel. Korábban a látómezőn kívül jelent meg.
- **Nyálkák:** 4 sebzés fölött egyre kevesebb hat rájuk, így a sok kis ütés jobb.
- **Denevér:** harapás után gyógyul és arrébb repül.
- A varázslók közelről már ütnek, nem maguk elé lőnek.

### Módosult értékek

- Óriás rák sebessége 1,9 → 3,9, remeteráké 1,7 → 2,2.
- Csatorna-kígyó: 20 → 10 életerő, AC 8 → 3, tehát nehezebb eltalálni, de kevesebbet bír.
- Az óriás skorpió közelharcosból távolsági ellenfél lett, és mérgezés helyett sántít.

### A hős halála

- A páncél, a fegyverek és legfeljebb három ital a szomszédos nyolc mezőre repül. Szakadék fölött a tárgy a mélybe zuhan.
- A hős porrá omlik, a koponyája leesik, és csak ezután jelenik meg a felirat.
- Az utolsó harci kattintás már nem ugorja át a jelenetet. Kattintással 2,6, billentyűvel 0,8 másodperc után léphetsz tovább.

### Fegyverek

- 14 penge (kard, tőr, dobókés) kapott ívelt, valóban hegyes pengét, vércsatornát és új markolatot.
- Új az összes íj, számszeríj, a parittya, a dobónyilak, a hajítódárdák, a szigony, a háromágú szigony, a shuriken, a kunai, a bumerángok, a tomahawk, a bolas és az erőkocka.
- A sebzésük és a hosszuk nem változott.

### Effektek

- A tűz-, fagy-, villám- és káoszelementál körül mozgó lángok, hópelyhek, villámok és üstökösök vannak.
- Yog-Dzewa hat ökle saját, folyamatosan mozgó effektet kapott.
- Elcsábításkor szívecskék keringenek a hős körül, és az arcképe is elpirulva, szívekkel mozog.

## 1.6.0 – 2026-12-30

**Kasztok és képességfák.** Eddig csak a Zsiványnak volt kész képességfája. Most mind a négy kasztnak van, és a Tengu maszkja mind a nyolc útra használható. Összesen 72 új képesség került a játékba.

### Röviden

- Képességfa a Harcosnak, a Varázslónak és a Kóborlónak, kasztonként 16 képességgel.
- Négy új út a Tengu maszkjával: **Nekromanta, Warlock, Vadőr, Mesterlövész**.
- A Gladiátor és a Kensai négy-négy új képességet kapott.
- Új effektek, minden képességnek saját ikon, öt új állapothatás az arcképen.
- A régi mentések folytathatók: a pontok és a félretett maszk azonnal használhatók.

### Hogyan működik?

- A képességfa a `K` gombbal vagy az arcképen megjelenő arany jelvénnyel nyílik.
- A 30. szintig **22 kasztpont** és **7 útpont** jár. A teljes kiépítés ennél többe kerül, tehát választani kell. Az elköltött pont végleges.
- A pontok a szintből számolódnak, ezért egy korábbi mentésben is megvan mind.
- A Tengu maszkja azonnal megadja a választott út alaperejét. Az út képességei a 12., 15., 18., 21., 24., 27. és 30. szinten kapott pontokból nyílnak.
- A maszk után is megmarad a kasztfa minden megszerzett képessége.

A `→` jelek a képességek fokozatait választják el.

### Varázsló

**1. kör (2–6. szint)**

- **Erőt adó étkezés** (passzív): Evés után a következő 3 sebző varázslat erősebb. *+2 sebzés → +3 sebzés*
- **Tudós ösztöne** (passzív): Eséllyel azonnal felismeri a felvett ismeretlen tekercset. *33% esély → 66% esély*
- **Utózengő varázs** (passzív): Varázslat után a következő közelharci találat erősebb. *+1-2 sebzés → +2 sebzés*
- **Szikraszórás** (aktív, várakozás 9 / 8 mp): 60 fokos kúpban tüzet szór maga elé, 4 csempére. *2d4 + INT tűz → 2d6 + INT tűz*

**2. kör (7–11. szint)**

- **Tartalék pajzs** (passzív): Pajzspontot kap, ha mindhárom alapképessége várakozik (15 mp-enként egyszer). *3 + szint/3 pajzspont → 5 + szint/2 pajzspont*
- **Feltöltő étkezés** (passzív): Evés után a várakozások kétszer gyorsabban telnek. *5 mp-ig → 8 mp-ig*
- **Beírt hatalom** (passzív): Tekercs olvasása után erősebbek a varázslatai; Fejlesztési tekercsnél kétszer annyi. *2 varázslat, +25% sebzés → 3 varázslat, +25% sebzés*
- **Arkán látás** (passzív): A varázslattal eltalált ellenfelet falon át is látja. *10 mp-ig → 15 mp-ig*
- **Villanás** (aktív, várakozás 18 / 14 mp): Egy látott, szabad csempére teleportál. *4 csempe → 6 csempe*

**3. kör (13–20. szint)**

- **Mana-pajzs** (aktív, várakozás 30 mp): Pajzsponttá alakítja a varázserejét; cserébe az alapképességei legalább 4 mp-ig várakoznak. *12% max. HP pajzs → 18% max. HP pajzs → 24% max. HP pajzs*
- **Végső erő** (passzív): 30% életerő alatt erősebbek a varázslatai. *+15% varázssebzés → +30% varázssebzés → +45% varázssebzés*
- **Elemi mester** (passzív): A Varázslövedék, a Fagyhullám és a Láncvillám több kockával sebez. *+1d6 sebzés → +2d6 sebzés → +3d6 sebzés*
- **Gravitációs örvény** (aktív, várakozás 24 / 22 / 20 mp): Egy pontra húzza a környező ellenfeleket. Főellenfelet nem mozdít, csak sebez. *3 csempe, 1d6, 1 mp gyökér → 3,5 csempe, 2d6, 1,5 mp gyökér → 4 csempe, 3d6, 2 mp gyökér*

**4. kör (22–29. szint)**

- **Varázsvisszhang** (passzív): A sebző varázslat eséllyel ingyen megismétlődik fél erővel. *15% esély → 25% esély → 35% esély*
- **Meteor** (aktív, várakozás 45 / 40 / 35 mp): 1,2 mp jelzés után 2,5 csempés körben becsapódik. *4d8 + 2x INT tűz → 6d8 + 2x INT tűz → 8d8 + 2x INT tűz*
- **Arkán test** (passzív): Testét átjárja a mágia: erősebb varázslat, kevesebb elszenvedett sebzés. *+1 INT-módosító, -5% sebzés → +2 INT-módosító, -10% sebzés → +3 INT-módosító, -15% sebzés*

#### Új út: Nekromanta

Holttestekből csontvázsereget emel, és hátulról irányítja.

- **Alaperő: Csontidézés** a Fagyhullám helyén. 6 csempén belüli maradványból csontvázat emel, maradvány nélkül a jelenlegi életerő 10%-áért. Egyszerre 2 csontváz lehet, 60 mp-ig harcolnak.
- **Alaperő: Hű szolgák.** A lemaradó csontváz a hőshöz teleportál, és a lépcsőn is követi.
- **Csonthad** (passzív): Nagyobb és szívósabb sereg (alap: 2 csontváz). *legfeljebb 3 csontváz → legfeljebb 3 csontváz, +20% HP → legfeljebb 4 csontváz, +20% HP*
- **Lélekszolgák** (passzív): A hős vagy a csontvázai által megölt ellenfélből szellem kelhet: 20 mp-ig harcol, egyszerre legfeljebb 2. *13% esély → 27% esély → 40% esély*
- **Sötét kötelék** (aktív, várakozás 14 / 12 / 10 mp): Minden csontvázat a hőshöz teleportál és meggyógyít. *25% max. HP gyógyítás → 35% max. HP gyógyítás → 45% max. HP gyógyítás*
- **Csontrobbanás** (aktív, várakozás 12 / 11 / 10 mp): Felrobbantja a célponthoz legközelebbi csontvázat: 2,5 csempén belül mindenkit sebez. *a csontváz max. HP-jának 30%-a → a csontváz max. HP-jának 40%-a → a csontváz max. HP-jának 50%-a*

#### Új út: Warlock

Megjelöli áldozatai lelkét, és abból él, amit kitép belőlük.

- **Alaperő: Lélekjel.** A sebző varázslatok eséllyel megjelölik az ellenfél lelkét. Az esély a 12. szinten 29%, a 20.-on 41%, a 30.-on 51%.
- **Alaperő: Életszívás.** A jelölt ellenfélnek okozott fizikai sebzés 40%-a gyógyítja. A varázslat alapból nem gyógyít.
- **Lélekszívó** (passzív): A saját varázslatai és a társai is életet szívnak a jelölt ellenfélből. *13% hatékonyság → 27% hatékonyság → 40% hatékonyság*
- **Lélekfaló** (passzív): A jelölt ellenfél fizikai sebzése jóllakottságot ad; halálakor eséllyel működnek az evéshez kötött képességek. *0,33 mp/sebzés, 10% esély → 0,67 mp/sebzés, 20% esély → 1 mp/sebzés, 30% esély*
- **Vérpaktum** (aktív, várakozás 25 / 22 / 20 mp): A jelenlegi életerejéből fizetve erősíti a következő 3 sebző varázslatát. *12% HP, +30% sebzés → 10% HP, +45% sebzés → 8% HP, +60% sebzés*
- **Rontás** (aktív, várakozás 18 / 16 / 14 mp): 8 mp-re elátkoz egy ellenfelet: gyengébben üt, 2 mp-enként sebződik, és lélekjelet kap. *-15% sebzés, 4x 1d4 → -25% sebzés, 4x 2d4 → -35% sebzés, 4x 3d4*

### Harcos

**1. kör (2–6. szint)**

- **Kiadós étkezés** (passzív): Evéskor többet gyógyul, ha az életereje legfeljebb 33%. *+4 HP → +6 HP*
- **Fegyvermester szeme** (passzív): Gyorsabban azonosítja a viselt felszerelést. *fegyver 1,75x, páncél 2,5x gyorsabb → fegyver 2,5x gyorsabb, páncél azonnal*
- **Dühös válasz** (passzív): Ha a pajzsa kivéd egy csapást, vagy elfogy a pajzspontja, 6 mp-ig a következő találata erősebb. *+3 sebzés → +5 sebzés*
- **Roham** (aktív, várakozás 14 / 12 mp): Egyenes vonalban a célpontnak ront, és azonnal lesújt rá. *4 csempe, 100% fegyversebzés, 0,6 mp kábítás → 5 csempe, 125% fegyversebzés, 0,9 mp kábítás*

**2. kör (7–11. szint)**

- **Vasgyomor** (passzív): Evés után 2 mp-ig alig sebezhető. *-75% elszenvedett sebzés → sebezhetetlen*
- **Folyékony akaraterő** (passzív): Ital ivásakor pajzspontot kap; Erő és Tapasztalat italánál kétszer annyit. *6,5% max. HP pajzs → 10% max. HP pajzs*
- **Halálos lendület** (passzív): Közelharci ölés után eséllyel azonnal újra támadhat. *67% esély → 100% esély*
- **Rögtönzött dobás** (aktív, várakozás 50 mp): Egy kevésbé értékes tárgyát az ellenfélhez vágja, és megvakítja. A tárgy a földön marad. *2 mp vakság → 3 mp vakság*
- **Földrengető csapás** (aktív, várakozás 16 / 14 mp): A földre sújt: minden közeli ellenfelet megsebez és lelassít. *70% fegyversebzés, 1,5 mp lassulás → 90% fegyversebzés, 2 mp lassulás*

**3. kör (13–20. szint)**

- **Szilárd állás** (passzív): 1 mp állás után jobb a védelme, és lassabban fogy a kombóideje és a pajzspontja. *-1 AC, 50%-kal lassabb fogyás → -2 AC, 75%-kal lassabb fogyás → -3 AC, nem fogy*
- **Erős ember** (passzív): Nő az Erő értéke (lefelé kerekítve). *+8% Erő → +13% Erő → +18% Erő*
- **Hadvezér** (passzív): Erősebb és hosszabb a Csatakiáltás. *+3 támadás és sebzés, 14 mp → +3 támadás és sebzés, 16 mp → +4 támadás és sebzés, 18 mp*
- **Pajzsfal** (aktív, várakozás 28 / 26 / 24 mp): Elölről kevesebb sebzést kap, de 0,6x sebességgel mozog. Pajzs nélkül a hatás fele jár. *3 mp, -50% sebzés → 4 mp, -60% sebzés → 5 mp, -70% sebzés*

**4. kör (22–29. szint)**

- **Utolsó bástya** (passzív): A halálos ütés 1 HP-n hagyja, és pajzspontot kap. Az Ankh előtt lép életbe. *15% max. HP pajzs, 240 mp várakozás → 25% max. HP pajzs, 200 mp várakozás → 35% max. HP pajzs, 160 mp várakozás*
- **Páncéltörés** (passzív): Minden közelharci találat 6 mp-re rontja a célpont védelmét. *találatonként +1 AC, legfeljebb +2 → találatonként +1 AC, legfeljebb +3 → találatonként +1 AC, legfeljebb +4*
- **Hősi ugrás** (aktív, várakozás 40 / 36 / 32 mp): Ellenfelek és szakadék fölött ugrik; földet éréskor 2,5 csempén belül sebez és kábít. *5 csempe, 120% fegyversebzés, 1 mp kábítás → 6 csempe, 150% fegyversebzés, 1,5 mp kábítás → 7 csempe, 180% fegyversebzés, 2 mp kábítás*

#### Gladiátor: új képességek

- **Vérző lendület** (passzív): Ölés után hosszabb a kombó ablaka (alap: 7,5 mp). *15 mp → 22,5 mp → 30 mp*
- **Halálos védelem** (passzív): Kombóval ölve hamarabb visszatér a Pajzslökés, és pajzspontot kap. *-50% várakozás, 5% max. HP pajzs → -75% várakozás, 10% max. HP pajzs → azonnal kész, 15% max. HP pajzs*
- **Fejlett kombók** (passzív): Három kombó új tulajdonságot kap; a fokozatok összeadódnak. *a Súlyos ütés 3 csempét lök → a Hárítás -5 AC-t ad → Földre sújtás, Zúzás, Kivégzés előtt ugrik (kombópont / 3 csempe)*
- **Aréna királya** (aktív, várakozás 60 / 55 / 50 mp): Rövid ideig minden találat 2 kombópontot ér. *8 mp → 10 mp → 12 mp*

#### Kensai: új képességek

- **Izzó penge** (passzív): A Kai tovább tart, és hamarabb visszatér (alap: 10 / 75 mp). *12 mp, 68 mp várakozás → 14 mp, 61 mp várakozás → 16 mp, 54 mp várakozás*
- **Kardszél** (aktív, várakozás 14 / 12 / 10 mp): 6 csempe hosszú vágáshullám. Kai alatt ez is a legnagyobb sebzést adja. *80% fegyversebzés → 110% fegyversebzés → 140% fegyversebzés*
- **Áramló állás** (passzív): Közelharci fegyverrel, pajzs nélkül jobban kitér. *-1 AC, 5% teljes kitérés → -2 AC, 10% teljes kitérés → -3 AC, 15% teljes kitérés*
- **Első csapás** (passzív): Minden ellenfélen az első találat erősebb. *+25% sebzés → +50% sebzés → +75% sebzés, biztos kritikus*

### Kóborló

**1. kör (2–6. szint)**

- **Természet kincse** (passzív): A magas fűben erdei gyümölcsöt talál. *4 gyümölcs → 6 gyümölcs*
- **Túlélő ösztöne** (passzív): Gyorsabban azonosítja a távolsági fegyvereket. *3x gyorsabb azonosítás → azonosítás az első találatkor*
- **Követő csapás** (passzív): Távolsági találat után ugyanazon ellenfélen a következő közelharci csapás erősebb. *+2 sebzés → +3 sebzés*
- **Kitérő szökkenés** (aktív, várakozás 12 / 10 mp): Hátraugrik, és közben rálő a legközelebbi ellenfélre. *3 csempe, 60% fegyversebzés → 4 csempe, 80% fegyversebzés*

**2. kör (7–11. szint)**

- **Természet segítsége** (passzív): Fű letaposásakor kéregpáncélt kap. *-1 AC 3 mp-ig → -2 AC 5 mp-ig*
- **Élénkítő étkezés** (passzív): Evés után sietést kap (1,6x sebesség). *3 mp → 5 mp*
- **Tartós lövedék** (passzív): A dobófegyverek tovább bírják. *+50% tartósság → +75% tartósság*
- **Fokozott érzékek** (passzív): Falon át is érzékeli a közeli ellenfeleket. *2 csempe → 3 csempe*
- **Hármas lövés** (aktív, várakozás 10 / 9 mp): Három lövedéket lő 20 fokos legyezőben. *lövedékenként 55% fegyversebzés → lövedékenként 70% fegyversebzés*

**3. kör (13–20. szint)**

- **Látó lövés** (aktív, várakozás 20 mp): A földre lőtt nyíl belátást ad egy 3x3-as területre, a csapdákkal együtt. *5 mp → 10 mp → 15 mp*
- **Erős húr** (passzív): Íj, számszeríj és parittya nagyobbat sebez. *+8% sebzés → +16% sebzés → +24% sebzés*
- **Született vadász** (passzív): Erősebb a Vadászjel (alap: +4 sebzés), és a jelölt célpont halála csökkenti a várakozását. *+5 sebzés, -30% várakozás → +6 sebzés, -60% várakozás → +7 sebzés, azonnal újra használható*
- **Tüskeháló** (aktív, várakozás 20 / 18 / 16 mp): Tüskés csapdamező: sebez, gyökereztet, és 4 mp-ig véreztet. *2 csempe, 1d6, 2,5 mp gyökér → 2,4 csempe, 2d6, 3 mp gyökér → 2,8 csempe, 3d6, 3,5 mp gyökér*

**4. kör (22–29. szint)**

- **Nyílzápor** (aktív, várakozás 45 / 40 / 36 mp): 3 csempés körre 3 mp-ig nyilak hullanak (6 hullám). *hullámonként 45% fegyversebzés → hullámonként 55% fegyversebzés → hullámonként 65% fegyversebzés*
- **Átütő lövés** (passzív): Rendszeresen olyan lövést ad le, amely több, egy vonalban álló ellenfélen megy át. *minden 5. lövés, 2 ellenfél → minden 4. lövés, 3 ellenfél → minden 3. lövés, 4 ellenfél*
- **Ragadozó** (passzív): 35% életerő alatti ellenfél ellen erősebb, és feléjük gyorsabban mozog. *+15% sebzés, +10% sebesség → +25% sebzés, +15% sebesség → +35% sebzés, +20% sebesség*

#### Új út: Vadőr

A természet a szövetségese: a fű elrejti, védi és gyógyítja.

- **Alaperő: Erdő szeme.** Átlát a magas füvön.
- **Alaperő: Burjánzás** a Csapda helyén. 3x3-as magas füvet növeszt, és a benne álló ellenfeleket 1 mp-re legyökerezteti.
- **Alaperő: Erdő gyermeke.** Fűben állva nem ártanak neki a gázok és a lángok.
- **Kéregbőr** (passzív): Fűre lépve kéregpáncélt kap: minden fizikai találatból levon, és másodpercenként 1-gyel fogy. *0 - szint 10%-a → 0 - szint 20%-a → 0 - szint 30%-a*
- **Harmatpajzs** (passzív): Teljes életerőnél a harmatcsepp pajzspontot is ad. *legfeljebb 20% max. HP → legfeljebb 40% max. HP → legfeljebb 60% max. HP*
- **Tartós hegyek** (passzív): A bevont, a gyújtó- és a curare dárdák tovább bírják. *2x tartósság → 3x tartósság → 4x tartósság*
- **Erdő haragja** (aktív, várakozás 45 / 40 / 35 mp): Fűben állva a távolsági találatai eséllyel gyökereztetnek és mérgeznek. *8 mp, 25% esély → 10 mp, 35% esély → 12 mp, 45% esély*

#### Új út: Mesterlövész

Egyetlen jól irányzott lövés dönt; közelre egykezes penge marad.

- **Alaperő: Fegyverzet.** Csak lőfegyvert (íj, számszeríj, parittya) és egykezes közelharci fegyvert viselhet, a kettő között viszont azonnal vált. Kétkezes fegyver, dobófegyver, pálca és bot nem használható.
- **Alaperő: Páncélátütés.** A lövései figyelmen kívül hagyják a sebzéslevonást, és a jó páncél is kevesebbet ér ellenük.
- **Alaperő: Mesterlövészjel.** A Célzott lövés 4 mp-re megjelöli a célt. A jel egy különleges lövésre költhető: **íj** – azonnali lövés 67% sebzéssel; **parittya** – 3 lövés 50-50% sebzéssel; **számszeríj** – 2 mp célzás után biztos találat, amely távolról akár háromszorosat sebez.
- **Sasszem** (passzív): Messzebbre lát. *+25% látótáv → +50% látótáv → +75% látótáv*
- **Közös bűbáj** (passzív): Az egykezes fegyver eséllyel a lőfegyver bűbáját is használja. *33% esély → 67% esély → 100% esély*
- **Egyenletes légzés** (passzív): 1 mp mozdulatlanság után pontosabb és erősebb a lövése. *+1 találat, +10% sebzés → +2 találat, +20% sebzés → +3 találat, +30% sebzés*
- **Fejlövés** (aktív, várakozás 40 / 35 / 30 mp): 1,5 mp célzás után biztosan találó lövés. Sebzéskor a célzás megszakad. *12 csempe, 250% fegyversebzés → 14 csempe, 300% fegyversebzés → 16 csempe, 350% fegyversebzés*

### Látvány és kezelőfelület

- Saját effekt az új aktív képességeknek, többek között: szikraszórás, gravitációs örvény, meteor, csontidézés, csontrobbanás, hősi ugrás, földrengető csapás, kardszél, tüskeháló, nyílzápor és burjánzás.
- A legyőzött ellenfelek maradványai a földön látszanak, ezekből emel csontvázat a Nekromanta.
- Lélekjel és célkereszt a megjelölt ellenfelek fölött.
- Öt új állapothatás az arcképen: páncéltörés, kéregpáncél, lélekjel, rontás, mesterlövészjel.
- A tárgyleírás és a hátizsák az Erős ember képességgel megnövelt Erővel számol.

### Jó tudni

- A csontvázak és szolgák mentés és betöltés után eltűnnek, mint a többi szövetséges.
- A Mesterlövész nem használhat varázspálcát, és csak egykezes közelharci fegyvert visel.
- A Kensai továbbra sem visel páncélt és sisakot.
- A Mesterlövész különleges lövése a Célzott lövés második megnyomása, amíg a jel tart.
- Az Egyenletes légzés találati bónusza a gyakorlatban szélesebb lövést jelent, mert a lövedékek érintésre mindig találnak.

### Fejlesztőknek

- Új fájlok: `game/core/class_talents.py`, `game/core/talent_state.py`, `game/render3d/talent_fx.py`, `game/ui/class_icons.py`.
- 80 új teszt: `tests/test_class_talents.py`.
- A mentés formátuma nem változott: csak a képességek fokozatai mentődnek.
- Leírások: `docs/frissites/11_KASZTOK.md` és `docs/kepessegek/`.


### Gyorsabb 25. szint

Csak a rajzolás változott, a kép szemre ugyanaz.

A 25. szint volt a leglassabb: tele van csapdával, lénnyel és fénnyel. A mérések szerint a kirajzolt mozgó sokszögek több mint fele egyetlen képpontot sem adott a képhez.

- **Csapdák:** a zárt részeik hátoldala és a padlóra fekvő aljuk nem rajzolódik ki többé. A gyűrűk, tócsák és más vékony lapok mindkét oldalról láthatók maradtak. Mind a 31 csapdafajta képe ellenőrizve.
- **Pontnyi lapok:** a lények, tárgyak, csapdák és a hős egy-két képpontos lapjai kimaradnak, még a megvilágításuk kiszámolása előtt. A falaknál és padlóknál ez eddig is így volt.
- **Közös számítás:** a látható és a homályban lévő lények egy menetben készülnek, ugyanígy a csapdák is.
- **Élő portré:** a fej elfordítása közel ötször gyorsabb, ezért kisebb a rángás, amikor a hős nézelődik.

| 25. szint | 1.5.0 | 1.6.0 |
| --- | ---: | ---: |
| Mozgó sokszögek képenként, séta közben | kb. 1940 | kb. 1070 |
| Egy kép ideje, álló kamera | 27,3 ms | 22,7 ms |
| Lassú képek (p95), álló kamera | 37,2 ms | 29,9 ms |
| Egy kép ideje, séta közben | kb. 39 ms | kb. 35 ms |

A mérés egy más programokkal is terhelt laptopon készült, felváltva futtatva a két változatot. Az abszolút számok gépenként eltérnek, az arány a lényeg. A többi vizsgált szinten (2., 18., 26.) a különbség a mérési szóráson belül van.

Ellenőrzés:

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
