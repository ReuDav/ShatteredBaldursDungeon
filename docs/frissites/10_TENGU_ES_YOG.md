# Tengu és Yog-Dzewa átépítve

A szabályok az SPD forrásából jönnek (`Tengu`, `PrisonBossLevel`, `YogDzewa`, `YogFist`). Egy SPD-kör itt egy másodperc.

## Tengu (10. szint)

- Kód: `game/bosses/tengu.py` (harc), `game/core/tengu_fight.py` (a változó börtön), modellek: `game/render3d/boss_models.py`, hatások: `game/render3d/boss_fx.py`.
- Élet: 200, nyolc jellel. Egy ütés két jelen nem vihet át. Tengu nem jár: minden jelnél füstben eltűnik és máshol jelenik meg.

| Szakasz | Mi történik |
|---|---|
| `start` | Tengu nem látszik és nem sebezhető, amíg a hős be nem lép a cellába |
| `cell` | bezárul az ajtó; minden sebzés után új mérgező csapdák, egyre több; 3 másodpercig látszanak, aztán nagy részük elsüllyed |
| `flash` | 100 életnél: bombát dob, az vakító fénnyel robban, közben átalakul a szint |
| `pause` | nyitva a cella, a folyosó visszavezet oda, ahol a hős lejött |
| `arena` | ott most egy 17 × 15-ös nyílt tér van: itt dől el a harc |
| `won` | visszaáll a börtön, megnyílik a lejárat, leesik a maszk |

**Szabad út:** a csapdák lerakásakor a program előbb kijelöl egy utat a hőstől Tenguig, és oda nem tesz csapdát. Teszt ellenőrzi 400 elrendezésen.

Az aréna fegyverei, minden ugrás után több:

- **Bomba:** 3-2-1, aztán két csempés körben robban.
- **Tűzhullám:** szélesedve fut végig a padlón, és felgyújtja a hőst.
- **Villámkristály:** a padlón marad Tengu haláláig, és másodpercenként `|`, `/`, `_`, `\` irányban csap le. A következő vonal előre világít.

A csapdák szándékosan nem a `level.traps` listában vannak, mert a `sanitize_boss_floor` onnan minden képkockában kitörli őket.

**Mentés:** a cellában félbehagyott harc a cella ajtajától indul újra, Tengu megmaradt életével. Az aréna és a legyőzött állapot ugyanúgy töltődik vissza. A régi mentések betölthetők.

## Yog-Dzewa (26. szint)

Kód: `game/bosses/yog_dzewa.py`. Élet: 1000. 700, 400 és 100 életnél egy-egy ököl jelenik meg, minden párból egy. Amíg az ököl él, a szem sebezhetetlen. Minden szakasszal sötétebb lesz, és több halálsugár jön (1, 2, 3), 1,7+ másodperc előjelzéssel. A szem mellett (4 csempén belül) az öklök sebezhetetlenek: el kell csalni őket.

| Ököl | Képesség |
|---|---|
| Lángoló | tűzlövedék, lángoló nyom, felszárítja a vizet; tűz nem fogja |
| Mocskos | gyökérlövedék, füvet növeszt; a fű védi, ezért égesd fel |
| Rothadó | mérgező gáz, maró ütés; a sebe lassan vérzik ki, vízben gyógyul |
| Rozsdás | bénít, nagyobbat üt, a kapott sebzést elhalasztja |
| Fényes | távolról lő, vakít; félúton felvillan és elteleportál |
| Sötét | távolról lő, félúton elsötétíti a termet és elteleportál |

A régi `FistOfEarth`, `FistOfFire`, `FistOfDark` és `FistOfHunger` osztály megszűnt.

## Modellek

Mindegyikből három változat van, az `accent_color` mező hordozza. A kiválasztottak:

- **Tengu:** mindig a piros szalagos (`OUTFITS[0]`).
- **Yog szeme:** fázisonként vált: zöld, narancs (700-tól), lila (400-tól), vörös (100-tól). A táblázat: `EYE_OF_PHASE`. A szem mindig a hős felé fordul.
- **Öklök:** a `CHOSEN` táblázat változata, amelynek a színei a legközelebb állnak egymáshoz.
- **Villámkristály:** mindhárom forma világoskék.
- **Díszítő elemek, rács, bomba, csapda:** mindhárom változat szerepel.

**Effektek:** `game/render3d/fist_fx.py` (láng, parázs, fű, levelek, gáz, nyálka, legyek, rozsda, szikra, fénysugarak, csillagok, árnyék) és `boss_fx._sparks` (a kristály ívei és szikrái). Csak látvány, az órából számolja, állapotot nem tárol. Egy ököl effektje a helyettesítő pygame-mel 0,5–1,4 ms képkockánként. 34 képpontnál kisebb csempénél feleződik a részecskék száma.

Tengu, Yog, a hat ököl, bomba, villámkristály, mérgező csapda (63 helyett 21–37 lap, mert több tucat van belőle), cellarács, törött rács, fegyverállvány, törmelék, a Yog-terem tüskéi. A leeső Tengu-maszk ugyanaz, mint amit Tengu visel (390 helyett 55 lap, belül üreges).

Tesztek: `tests/test_tengu_fight.py`, `tests/test_yog_fists.py`.
