# Zsivány – skill tree

A Zsivány gyors, sokat kritizál, és láthatatlanságból támad. Kevés az életereje, ezért a fája kitérést, rejtőzést és gyors ölést ad.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal vagy az arcképen megjelenő arany jelvénnyel nyílik. A Tengu maszkja utáni út: [Bérgyilkos és Szabadfutó](zsivany_specializacio.md).

## A kaszt mostani számai

| | |
| --- | --- |
| Kezdő életerő | 32 |
| Életerő szintenként | 1d10 +1 (átlag 6,5) |
| Átlagos életerő a 10. / 20. / 30. szinten | 90 / 156 / 220 |
| THAC0 | 20, szintenként 1-gyel javul |
| Tulajdonságok | STR 10, DEX 18, CON 12, INT 12, WIS 10, CHA 14 |
| Kezdő fegyver | Tőr |

| Alapképesség | Várakozás | Mit tud |
| --- | --- | --- |
| Orvtámadás | 7 mp | Orvtámadás: +4 találat, garantált kritikus és 4 mp vérzés. 7 mp cooldown. |
| Füstbomba | 14 mp | Füstbomba: 3,2 csempén belül 5 mp vakság (AC +3, megszakított támadás), a zsivány 5 mp-re -2 AC. 14 mp cooldown. |
| Árnyéklépés | 9 mp | Árnyéklépés: legfeljebb 6 csempét lép át a kijelölt irányba. 9 mp cooldown. |

## Pontok és szabályok

- A 2. szinttől minden szintlépés **1 pontot** ad, a 30. szintig összesen 29-et. Egy pont új képességet nyit (+1), vagy egy meglévőt fejleszt.
- **22 pont** a kasztfáé, **7 pont** (12., 15., 18., 21., 24., 27., 30. szint) az alkaszté.
- A pont csak abban a körben költhető el, amelyikben jár, de később is felhasználható.
- Tengu a 10. szinten van. Három szimulált játékban a hős a 11–12. szinten érte el, így a maszk épp az első alkasztponthoz érkezik. Ha később kerül elő, az alkasztpontok addig gyűlnek.
- Az aktív képességek a gyorssávra húzhatók. Az SPD 1 köre itt 1 másodperc.
- **Pajzspont:** az életerő előtt fogyó, ideiglenes védelem. Új fogalom a játékban. 10 mp után másodpercenként 1-gyel csökken, és több forrás közül a legnagyobb számít.
- A forrás jelölése: **SPD** = átvett szám, **SPD-ből átalakítva** = az ötlet onnan való, a szám ehhez a játékhoz igazítva, **Saját javaslat** = új képesség.

## A fa

A lekerekített mező aktív, a szögletes passzív képesség. Zárójelben a legmagasabb fokozat.

```mermaid
flowchart TD
  subgraph G0["1. kör – 2–6. szint, 5 pont"]
    direction LR
    N0_0["Eldugott elemózsia (+2)"]
    N0_1["Tolvajösztön (+2)"]
    N0_2["Orvul ütés (+2)"]
    N0_3(["Gurulás (+2)"])
  end
  subgraph G1["2. kör – 7–11. szint, 5 pont"]
    direction LR
    N1_0["Óvó árnyak (+2)"]
    N1_1["Titokzatos étkezés (+2)"]
    N1_2["Beírt lopakodás (+2)"]
    N1_3["Nesztelen léptek (+2)"]
    N1_4(["Késlegyező (+2)"])
  end
  G0 --> G1
  subgraph G2["3. kör – 13–20. szint, 6 pont"]
    direction LR
    N2_0["Méregkeverő (+3)"]
    N2_1["Gyors kezek (+3)"]
    N2_2["Kritikus szem (+3)"]
    N2_3(["Hasonmás (+3)"])
  end
  G1 --> G2
  subgraph G3["4. kör – 22–29. szint, 6 pont"]
    direction LR
    N3_0(["Halál jele (+3)"])
    N3_1["Szellemalak (+3)"]
    N3_2["Ezer penge (+3)"]
  end
  G2 --> G3
```

## Mit ad az egyes szint?

| Szint | Pont | Választható |
| --- | --- | --- |
| 2 | 1. kör | Eldugott elemózsia, Tolvajösztön, Orvul ütés, Gurulás |
| 3 | 1. kör | Eldugott elemózsia, Tolvajösztön, Orvul ütés, Gurulás |
| 4 | 1. kör | Eldugott elemózsia, Tolvajösztön, Orvul ütés, Gurulás |
| 5 | 1. kör | Eldugott elemózsia, Tolvajösztön, Orvul ütés, Gurulás |
| 6 | 1. kör | Eldugott elemózsia, Tolvajösztön, Orvul ütés, Gurulás |
| 7 | 2. kör | Óvó árnyak, Titokzatos étkezés, Beírt lopakodás, Nesztelen léptek, Késlegyező |
| 8 | 2. kör | Óvó árnyak, Titokzatos étkezés, Beírt lopakodás, Nesztelen léptek, Késlegyező |
| 9 | 2. kör | Óvó árnyak, Titokzatos étkezés, Beírt lopakodás, Nesztelen léptek, Késlegyező |
| 10 | 2. kör | Óvó árnyak, Titokzatos étkezés, Beírt lopakodás, Nesztelen léptek, Késlegyező |
| 11 | 2. kör | Óvó árnyak, Titokzatos étkezés, Beírt lopakodás, Nesztelen léptek, Késlegyező |
| 12 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 13 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 14 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 15 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 16 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 17 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 18 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 19 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 20 | 3. kör | Méregkeverő, Gyors kezek, Kritikus szem, Hasonmás |
| 21 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 22 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 23 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 24 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 25 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 26 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 27 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |
| 28 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 29 | 4. kör | Halál jele, Szellemalak, Ezer penge |
| 30 | alkaszt | Bérgyilkos vagy Szabadfutó képessége |

## 1. kör – 2–6. szint

5 pont jut 4 képességre, amelyek teljes kiépítése 8 pont lenne.

### Eldugott elemózsia

**Passzív** · SPD-ből átalakítva (*Cached Rations*) · várakozás / hatótáv: –

A következő kinyitott ládákban az eredeti zsákmány mellett úti élelmet is talál (1d6+2 HP). Az SPD-ben külön elemózsia van, amely 5 HP-t gyógyít.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 ládában úti élelem |
| +2 | 3 ládában úti élelem |

*Példa:* Két-három ládában plusz étel, az eredeti zsákmány mellett.

*Kód:* `Game._open_chest`, `Player.ration_stock`

### Tolvajösztön

**Passzív** · SPD-ből átalakítva (*Thief's Intuition*) · várakozás / hatótáv: –

Az SPD-ben gyűrűket ismer fel; itt a gyanús ládákat veszi észre, és több aranyat talál.

| Fokozat | Hatás |
| --- | --- |
| +1 | Mimic felismerése 3 csempéről, +10% arany |
| +2 | Mimic felismerése 6 csempéről, +20% arany |

*Példa:* 100 arany helyett 120.

*Kód:* `Chest.mimic`

### Orvul ütés

**Passzív** · SPD (*Sucker Punch*) · várakozás / hatótáv: –

Az első meglepetésszerű találat minden ellenfélen erősebb.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1–2 sebzés |
| +2 | +2 sebzés |

*Példa:* Tőrrel (átlag 3,5) +2-n 5,5.

*Kód:* `talents.before_melee`

### Gurulás

**Aktív** · Saját javaslat · várakozás / hatótáv: 9 mp / 7 mp

A mozgás irányába gurul, közben nem sebezhető. 15 állóképességbe kerül.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2,5 csempe, 0,35 mp sebezhetetlenség |
| +2 | 3 csempe, 0,5 mp sebezhetetlenség |

*Példa:* 75 állóképességből legfeljebb öt gurulás.

*Kód:* `invulnerable_timer`, `stamina`

## 2. kör – 7–11. szint

5 pont jut 5 képességre, amelyek teljes kiépítése 10 pont lenne.

### Óvó árnyak

**Passzív** · SPD (*Protective Shadows*) · várakozás / hatótáv: –

Láthatatlanul pajzspontot gyűjt.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 mp-enként 1, legfeljebb 3 |
| +2 | 1 mp-enként 1, legfeljebb 5 |

*Példa:* 5 mp láthatatlanság +2-n 5 pajzspont.

*Kód:* `statuses.has("invisible")`

### Titokzatos étkezés

**Passzív** · SPD-ből átalakítva (*Mystical Meal*) · várakozás / hatótáv: –

Az SPD-ben ereklyéket tölt; itt evés után a várakozások kétszer gyorsabban telnek.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 mp-ig |
| +2 | 5 mp-ig |

*Példa:* Az Orvtámadás 7 mp-éből +2-n 5 mp-et nyer.

*Kód:* `player.tick_cooldowns`

### Beírt lopakodás

**Passzív** · SPD (*Inscribed Stealth*) · várakozás / hatótáv: –

Tekercs olvasása után láthatatlanná válik. Fejlesztési tekercsnél kétszer annyi ideig.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 mp |
| +2 | 5 mp |

*Példa:* A Bérgyilkos +2-n ebből 3. fokú felkészülést ér el.

*Kód:* `_apply_scroll`

### Nesztelen léptek

**Passzív** · SPD-ből átalakítva (*Silent Steps*) · várakozás / hatótáv: –

Az SPD-ben nem ébreszti fel az alvókat; itt a még nem harcoló ellenfelek később veszik észre.

| Fokozat | Hatás |
| --- | --- |
| +1 | -30% észlelési táv |
| +2 | -50% észlelési táv |

*Példa:* 8 csempés észlelés +2-n 4 csempe.

*Kód:* `_monster_decide` észlelés

### Késlegyező

**Aktív** · Saját javaslat · várakozás / hatótáv: 12 mp / 10 mp; 6 csempe

Több ellenfélre dob egyszerre pengét. Dobófegyver nem fogy.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 célpont, 80% fegyversebzés |
| +2 | 3 célpont, 90% fegyversebzés |

*Példa:* Orgyilkos pengével (átlag 6,5) +2-n 3 × 5,9.

*Kód:* `kind="projectile"` több célra

## 3. kör – 13–20. szint

6 pont jut 4 képességre, amelyek teljes kiépítése 12 pont lenne.

### Méregkeverő

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Közelharci találata eséllyel mérgez (2 sebzés 1,5 mp-enként, 8 mp).

| Fokozat | Hatás |
| --- | --- |
| +1 | 20% esély |
| +2 | 30% esély |
| +3 | 40% esély |

*Példa:* Egy teljes mérgezés 10 sebzés.

*Kód:* `_proc_enchantment` mintájára

### Gyors kezek

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Rövidebb a fegyver várakozása és előkészülete.

| Fokozat | Hatás |
| --- | --- |
| +1 | -5% támadási idő |
| +2 | -10% támadási idő |
| +3 | -15% támadási idő |

*Példa:* Tőr: 0,55 mp helyett +3-on 0,47 mp.

*Kód:* `attack_style()`

### Kritikus szem

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Nagyobb esély kritikus találatra.

| Fokozat | Hatás |
| --- | --- |
| +1 | +5% kritikus |
| +2 | +10% kritikus |
| +3 | +15% kritikus |

*Példa:* A Kensai járatosságával azonos szabály, 50%-os plafonnal.

*Kód:* `proficiency_crit_chance`

### Hasonmás

**Aktív** · Saját javaslat · várakozás / hatótáv: 40 / 34 / 30 mp

Tükörképet idéz (1 HP, 1,25x sebzés és kitérés, mint a tekercsnél).

| Fokozat | Hatás |
| --- | --- |
| +1 | 1 hasonmás, 10 mp |
| +2 | 1 hasonmás, 15 mp |
| +3 | 2 hasonmás, 15 mp |

*Példa:* A legfeljebb 2 tükörkép szabálya marad.

*Kód:* `summon_mirror_images`

## 4. kör – 22–29. szint

6 pont jut 3 képességre, amelyek teljes kiépítése 9 pont lenne.

### Halál jele

**Aktív** · SPD-ből átalakítva (*Death Mark*) · várakozás / hatótáv: 35 / 30 / 25 mp; 8 csempe

A megjelölt ellenfél több sebzést kap. Ha a jel alatt meghal, a várakozás feleződik.

| Fokozat | Hatás |
| --- | --- |
| +1 | +25% sebzés, 6 mp |
| +2 | +35% sebzés, 6 mp |
| +3 | +45% sebzés, 6 mp |

*Példa:* 20-as találat +3-on 29.

*Kód:* `marked` mintájára új állapot

### Szellemalak

**Passzív** · Saját javaslat · várakozás / hatótáv: 90 / 75 / 60 mp

30% életerő alá esve láthatatlanná válik, és a rajta lévő vérzés és méreg megszűnik.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 mp |
| +2 | 3 mp |
| +3 | 4 mp |

*Példa:* Az elérhetetlen hős 1,6 csempén túl nem követhető.

*Kód:* `apply_damage` küszöb

### Ezer penge

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Rendszeres találatai megismétlődnek 40% sebzéssel.

| Fokozat | Hatás |
| --- | --- |
| +1 | minden 5. találat |
| +2 | minden 4. találat |
| +3 | minden 3. találat |

*Példa:* +3-on átlagosan +13% sebzés.

*Kód:* találatszámláló, `combo_stacks` mintájára

## Ajánlott elosztások

Mindegyik 22 pont.

**Árnyék** – Láthatatlanság és egy nagy csapás; Bérgyilkoshoz.

| Kör | Pontok |
| --- | --- |
| 1. | Eldugott elemózsia +1, Orvul ütés +2, Gurulás +2 |
| 2. | Óvó árnyak +2, Beírt lopakodás +2, Nesztelen léptek +1 |
| 3. | Gyors kezek +3, Kritikus szem +3 |
| 4. | Halál jele +3, Szellemalak +3 |

**Pengeforgatag** – Gyors, folyamatos sebzés; Szabadfutóhoz.

| Kör | Pontok |
| --- | --- |
| 1. | Eldugott elemózsia +2, Orvul ütés +1, Gurulás +2 |
| 2. | Titokzatos étkezés +2, Nesztelen léptek +1, Késlegyező +2 |
| 3. | Gyors kezek +3, Kritikus szem +3 |
| 4. | Halál jele +3, Ezer penge +3 |

**Méregkeverő** – Mérgez, elterel, kivár.

| Kör | Pontok |
| --- | --- |
| 1. | Eldugott elemózsia +2, Tolvajösztön +1, Gurulás +2 |
| 2. | Óvó árnyak +1, Titokzatos étkezés +1, Beírt lopakodás +1, Késlegyező +2 |
| 3. | Méregkeverő +3, Hasonmás +3 |
| 4. | Halál jele +3, Szellemalak +3 |

## Erősségek, gyengeségek, kockázatok

**Erősségek**

- A legnagyobb egy célpontra jutó sebzés.
- Könnyen kerüli el vagy hagyja ott a harcot.

**Gyengeségek**

- Két-három rossz találatba belehal.
- Tömeg ellen gyengébb.

**Egyensúlyi kockázatok**

- A gyors fegyverek minden fejlesztési pontból többet nyernek (egy +8-as Tőrkés 0,52 mp-enként üt). Ezt érdemes a képességek előtt a fegyvereknél rendezni.
- A láthatatlanság-források ne adjanak folyamatos láthatatlanságot.

## Megvalósítási jegyzet

- A közös pontrendszer, a pajzspont, a mentés és a képességfa-ablak már kész: `game/data/talents.py` (adatok), `game/core/talents.py` (szabályok), `game/ui/talent_panel.py` (ablak).
- A pontok a hős szintjéből számolódnak, csak a megtanult fokozatok mentődnek. Régi mentésnél ezért visszamenőleg is járnak.
- Az aktív képességek az `Ability` osztályt használják, így a gyorssáv és a kezelőfelület változatlan maradhat.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
