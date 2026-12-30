# Harcos – skill tree

A Harcos a legszívósabb kaszt: elöl áll, pajzzsal véd, és rövid, erős rohamokkal dönt. A fája három irányba nyitott: túlélés, tömegharc és nyers sebzés.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal vagy az arcképen megjelenő arany jelvénnyel nyílik. A Tengu maszkja utáni út: [Gladiátor és Kensai](harcos_specializacio.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## A kaszt mostani számai

| | |
| --- | --- |
| Kezdő életerő | 48 |
| Életerő szintenként | 1d10 +3 (átlag 8,5) |
| Átlagos életerő a 10. / 20. / 30. szinten | 124 / 210 / 294 |
| THAC0 | 19, szintenként 1-gyel javul |
| Tulajdonságok | STR 10, DEX 13, CON 16, INT 9, WIS 10, CHA 10 |
| Kezdő fegyver | Kopott rövidkard |

| Alapképesség | Várakozás | Mit tud |
| --- | --- | --- |
| Erőteljes csapás | 6 mp | Nagy, erőtől függő csapás, +2 találat, és minden találat kritikus. 6 mp cooldown. |
| Pajzslökés | 12 mp | Pajzzsal előrelökés: 1,2 mp kábítás, és 6 mp-re -2 AC. 12 mp cooldown. |
| Csatakiáltás | 18 mp | Csatakiáltás: +2 támadás és sebzés, -1 AC 12 mp-re. 18 mp cooldown. |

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
    N0_0["Kiadós étkezés (+2)"]
    N0_1["Fegyvermester szeme (+2)"]
    N0_2["Dühös válasz (+2)"]
    N0_3(["Roham (+2)"])
  end
  subgraph G1["2. kör – 7–11. szint, 5 pont"]
    direction LR
    N1_0["Vasgyomor (+2)"]
    N1_1["Folyékony akaraterő (+2)"]
    N1_2["Halálos lendület (+2)"]
    N1_3(["Rögtönzött dobás (+2)"])
    N1_4(["Földrengető csapás (+2)"])
  end
  G0 --> G1
  subgraph G2["3. kör – 13–20. szint, 6 pont"]
    direction LR
    N2_0["Szilárd állás (+3)"]
    N2_1["Erős ember (+3)"]
    N2_2["Hadvezér (+3)"]
    N2_3(["Pajzsfal (+3)"])
  end
  G1 --> G2
  subgraph G3["4. kör – 22–29. szint, 6 pont"]
    direction LR
    N3_0["Utolsó bástya (+3)"]
    N3_1["Páncéltörés (+3)"]
    N3_2(["Hősi ugrás (+3)"])
  end
  G2 --> G3
```

## Mit ad az egyes szint?

| Szint | Pont | Választható |
| --- | --- | --- |
| 2 | 1. kör | Kiadós étkezés, Fegyvermester szeme, Dühös válasz, Roham |
| 3 | 1. kör | Kiadós étkezés, Fegyvermester szeme, Dühös válasz, Roham |
| 4 | 1. kör | Kiadós étkezés, Fegyvermester szeme, Dühös válasz, Roham |
| 5 | 1. kör | Kiadós étkezés, Fegyvermester szeme, Dühös válasz, Roham |
| 6 | 1. kör | Kiadós étkezés, Fegyvermester szeme, Dühös válasz, Roham |
| 7 | 2. kör | Vasgyomor, Folyékony akaraterő, Halálos lendület, Rögtönzött dobás, Földrengető csapás |
| 8 | 2. kör | Vasgyomor, Folyékony akaraterő, Halálos lendület, Rögtönzött dobás, Földrengető csapás |
| 9 | 2. kör | Vasgyomor, Folyékony akaraterő, Halálos lendület, Rögtönzött dobás, Földrengető csapás |
| 10 | 2. kör | Vasgyomor, Folyékony akaraterő, Halálos lendület, Rögtönzött dobás, Földrengető csapás |
| 11 | 2. kör | Vasgyomor, Folyékony akaraterő, Halálos lendület, Rögtönzött dobás, Földrengető csapás |
| 12 | alkaszt | Gladiátor vagy Kensai képessége |
| 13 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 14 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 15 | alkaszt | Gladiátor vagy Kensai képessége |
| 16 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 17 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 18 | alkaszt | Gladiátor vagy Kensai képessége |
| 19 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 20 | 3. kör | Szilárd állás, Erős ember, Hadvezér, Pajzsfal |
| 21 | alkaszt | Gladiátor vagy Kensai képessége |
| 22 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 23 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 24 | alkaszt | Gladiátor vagy Kensai képessége |
| 25 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 26 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 27 | alkaszt | Gladiátor vagy Kensai képessége |
| 28 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 29 | 4. kör | Utolsó bástya, Páncéltörés, Hősi ugrás |
| 30 | alkaszt | Gladiátor vagy Kensai képessége |

## 1. kör – 2–6. szint

5 pont jut 4 képességre, amelyek teljes kiépítése 8 pont lenne.

### Kiadós étkezés

**Passzív** · SPD (*Hearty Meal*) · várakozás / hatótáv: –

Evéskor gyógyul, ha az életereje legfeljebb 33%.

| Fokozat | Hatás |
| --- | --- |
| +1 | +4 HP |
| +2 | +6 HP |

*Példa:* 48 HP-s hősnél 16 HP alatt működik; +2-n egy kenyér 6 HP-vel többet ad.

*Kód:* `combat_engine.use_item` (étel ág)

### Fegyvermester szeme

**Passzív** · SPD-ből átalakítva (*Veteran's Intuition*) · várakozás / hatótáv: –

Gyorsabban azonosítja a viselt felszerelést. A játékban ez 150–300 megtett csempe.

| Fokozat | Hatás |
| --- | --- |
| +1 | fegyver 1,75x, páncél 2,5x gyorsabb |
| +2 | fegyver 2,5x gyorsabb, páncél azonnal felvételkor |

*Példa:* Egy 210 csempés fegyver +1-en 120, +2-n 84 csempe után ismert.

*Kód:* `player.gear_id_thresholds`

### Dühös válasz

**Passzív** · SPD-ből átalakítva (*Provoked Anger*) · várakozás / hatótáv: –

Ha viselt pajzsa kivéd egy csapást, vagy a pajzspontja elfogy, a következő találata erősebb. A bónusz 6 mp-ig él, és nem halmozódik.

| Fokozat | Hatás |
| --- | --- |
| +1 | +3 sebzés |
| +2 | +5 sebzés |

*Példa:* Kard (1d8+1, átlag 5,5): +2-n a válaszcsapás átlaga 10,5.

*Kód:* `combat_engine._melee_attack` („KIVÉDVE” ág)

### Roham

**Aktív** · Saját javaslat · várakozás / hatótáv: 14 mp / 12 mp

Egyenes vonalban a célponthoz ront, és fegyverével azonnal lesújt. Falon és szakadékon nem jut át.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4 csempe, 100% fegyversebzés, 0,6 mp kábítás |
| +2 | 5 csempe, 125% fegyversebzés, 0,9 mp kábítás |

*Példa:* Karddal +2-n átlag 5,5 × 1,25 = 6,9 sebzés.

*Kód:* új `kind="rush"` az `abilities.py`-ban, a `dash` mintájára

## 2. kör – 7–11. szint

5 pont jut 5 képességre, amelyek teljes kiépítése 10 pont lenne.

### Vasgyomor

**Passzív** · SPD-ből átalakítva (*Iron Stomach*) · várakozás / hatótáv: a közös 2 mp-es tárgyvárakozás korlátozza

Evés után rövid ideig alig sebezhető. Az SPD-ben az evés 1 köréig tart, itt az evés azonnali, ezért 2 mp.

| Fokozat | Hatás |
| --- | --- |
| +1 | 75% sebzéscsökkentés 2 mp-ig |
| +2 | 100% sebzéscsökkentés 2 mp-ig |

*Példa:* 20-as csapásból +1-en 5 sebzés marad.

*Kód:* `entity.resist_pct`

### Folyékony akaraterő

**Passzív** · SPD (*Liquid Willpower*) · várakozás / hatótáv: –

Ital ivásakor pajzspontot kap a maximális életereje arányában. Erő és Tapasztalat italánál kétszer annyit.

| Fokozat | Hatás |
| --- | --- |
| +1 | 6,5% max. HP |
| +2 | 10% max. HP |

*Példa:* 120 max. HP: 8, illetve 12 pajzspont.

*Kód:* új pajzspont-mező a hősön

### Halálos lendület

**Passzív** · SPD-ből átalakítva (*Lethal Momentum*) · várakozás / hatótáv: –

Közelharci ölés után a támadás várakozása eséllyel azonnal lenullázódik.

| Fokozat | Hatás |
| --- | --- |
| +1 | 67% esély |
| +2 | 100% esély |

*Példa:* Nagy csatabárddal ölésenként 1,42 mp-et nyer.

*Kód:* `combat_engine._on_death`

### Rögtönzött dobás

**Aktív** · SPD (*Improvised Projectiles*) · várakozás / hatótáv: 50 mp; 6 csempe

Bármilyen nem dobófegyver tárgyat eldobva megvakítja az eltalált ellenfelet.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 mp vakság |
| +2 | 3 mp vakság |

*Példa:* A vakság itt 3-mal rontja a célpont AC-ját.

*Kód:* `throw_weapon`, `blind` állapot

### Földrengető csapás

**Aktív** · Saját javaslat · várakozás / hatótáv: 16 mp / 14 mp

A földre sújt, és minden közeli ellenfelet megsebez, lelassít.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2,2 csempe, 70% fegyversebzés, 1,5 mp lassulás |
| +2 | 2,2 csempe, 90% fegyversebzés, 2 mp lassulás |

*Példa:* Pallossal (2d6+1, átlag 8) +2-n célpontonként 7,2.

*Kód:* `kind="nova"`

## 3. kör – 13–20. szint

6 pont jut 4 képességre, amelyek teljes kiépítése 12 pont lenne.

### Szilárd állás

**Passzív** · SPD-ből átalakítva (*Hold Fast*) · várakozás / hatótáv: –

1 mp állás után, amíg meg nem mozdul, erősebb a védelme, és lassabban fogy a kombóideje és a pajzspontja. Az SPD 1–2 / 2–4 / 3–6 páncélja itt AC-javulás.

| Fokozat | Hatás |
| --- | --- |
| +1 | -1 AC, 50%-kal lassabb fogyás |
| +2 | -2 AC, 75%-kal lassabb fogyás |
| +3 | -3 AC, nem fogy |

*Példa:* -3 AC kb. 15 százalékponttal kevesebb elszenvedett találat.

*Kód:* `player.ac_eff`, `combo_timer`

### Erős ember

**Passzív** · SPD (*Strongman*) · várakozás / hatótáv: –

Az Erő értéke százalékosan nő, lefelé kerekítve.

| Fokozat | Hatás |
| --- | --- |
| +1 | +8% STR |
| +2 | +13% STR |
| +3 | +18% STR |

*Példa:* 14 STR +18% = 16,52, tehát 16. 10-es STR-rel +8% még nem ad pontot!

*Kód:* `player.stats` olvasása, nem a mentett érték

### Hadvezér

**Passzív** · Saját javaslat · várakozás / hatótáv: a Csatakiáltás 18 mp-e marad

A Csatakiáltás erősebb és tovább tart (alap: +2 támadás és sebzés, 12 mp).

| Fokozat | Hatás |
| --- | --- |
| +1 | +3 támadás és sebzés, 14 mp |
| +2 | +3 támadás és sebzés, 16 mp |
| +3 | +4 támadás és sebzés, 18 mp |

*Példa:* +3-on szinte folyamatosan fent tartható.

*Kód:* `status.battle_cry(potency)`

### Pajzsfal

**Aktív** · Saját javaslat · várakozás / hatótáv: 28 / 26 / 24 mp

Maga elé emeli a pajzsát: elölről kevesebb sebzést kap, de 0,6x sebességgel mozog. Pajzs nélkül a hatás fele jár.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 mp, -50% sebzés |
| +2 | 4 mp, -60% sebzés |
| +3 | 5 mp, -70% sebzés |

*Példa:* 30-as ütésből +3-on 9 marad.

*Kód:* `resist_pct` iránnyal, `player.facing`

## 4. kör – 22–29. szint

6 pont jut 3 képességre, amelyek teljes kiépítése 9 pont lenne.

### Utolsó bástya

**Passzív** · Saját javaslat · várakozás / hatótáv: 240 / 200 / 160 mp

A halálos ütés 1 HP-n hagyja, és pajzspontot kap. Az Ankh előtt lép életbe.

| Fokozat | Hatás |
| --- | --- |
| +1 | 15% max. HP pajzs |
| +2 | 25% max. HP pajzs |
| +3 | 35% max. HP pajzs |

*Példa:* 280 max. HP-nál +3-on 98 pajzspont.

*Kód:* `apply_damage`, az Ankh-ellenőrzés előtt

### Páncéltörés

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Minden közelharci találat rontja a célpont védelmét 6 mp-re.

| Fokozat | Hatás |
| --- | --- |
| +1 | találatonként +1 AC, legfeljebb +2 |
| +2 | találatonként +1 AC, legfeljebb +3 |
| +3 | találatonként +1 AC, legfeljebb +4 |

*Példa:* 2-es AC-jú Trónőr démon +3-on 6-os AC-ra romlik.

*Kód:* új `StatusEffect(ac_mod=…)`

### Hősi ugrás

**Aktív** · SPD-ből átalakítva (*Heroic Leap*) · várakozás / hatótáv: 40 / 36 / 32 mp

Ellenfelek és szakadék fölött ugrik, és földet éréskor 2,5 csempén belül sebez.

| Fokozat | Hatás |
| --- | --- |
| +1 | 5 csempe, 120% fegyversebzés, 1 mp kábítás |
| +2 | 6 csempe, 150% fegyversebzés, 1,5 mp kábítás |
| +3 | 7 csempe, 180% fegyversebzés, 2 mp kábítás |

*Példa:* Nagykarddal (2d8+2, átlag 11) +3-on célpontonként 19,8.

*Kód:* `dash` + `nova` együtt

## Ajánlott elosztások

Mindegyik 22 pont.

**Bástya** – Lassú, szinte megállíthatatlan. Pajzshoz és nehéz páncélhoz.

| Kör | Pontok |
| --- | --- |
| 1. | Kiadós étkezés +2, Dühös válasz +2, Roham +1 |
| 2. | Vasgyomor +1, Folyékony akaraterő +2, Földrengető csapás +2 |
| 3. | Szilárd állás +3, Pajzsfal +3 |
| 4. | Utolsó bástya +3, Hősi ugrás +3 |

**Rohamozó** – Gyors ölésekre és csoportokra épít.

| Kör | Pontok |
| --- | --- |
| 1. | Fegyvermester szeme +1, Dühös válasz +2, Roham +2 |
| 2. | Folyékony akaraterő +1, Halálos lendület +2, Földrengető csapás +2 |
| 3. | Erős ember +3, Hadvezér +3 |
| 4. | Páncéltörés +3, Hősi ugrás +3 |

**Kensai-alap** – Páncél nélkül is életben marad.

| Kör | Pontok |
| --- | --- |
| 1. | Kiadós étkezés +2, Dühös válasz +1, Roham +2 |
| 2. | Vasgyomor +1, Folyékony akaraterő +2, Halálos lendület +2 |
| 3. | Erős ember +3, Hadvezér +3 |
| 4. | Utolsó bástya +3, Páncéltörés +3 |

## Erősségek, gyengeségek, kockázatok

**Erősségek**

- A legtöbb életerő és a legjobb pajzshasználat.
- A Roham és a Hősi ugrás pótolja a lassúságát.

**Gyengeségek**

- Távoli ellenfél ellen lassan ér oda.
- A Kensai a páncéltilalom miatt kevesebbet nyer a védekező képességekből.

**Egyensúlyi kockázatok**

- A Páncéltörés és az Áldás együtt szinte biztos találatot ad; a +4-es plafon ezért kötelező.
- A Vasgyomor +2 ne legyen főellenfél nagy csapására időzíthető több étellel egymás után.

## Megvalósítási jegyzet

- A közös pontrendszer, a pajzspont, a mentés és a képességfa-ablak már kész: `game/data/talents.py` (adatok), `game/core/talents.py` (szabályok), `game/ui/talent_panel.py` (ablak).
- A pontok a hős szintjéből számolódnak, csak a megtanult fokozatok mentődnek. Régi mentésnél ezért visszamenőleg is járnak.
- Ehhez a kaszthoz a képességlista (`CLASS_TREES`) és a hatások megírása hiányzik.
- Az aktív képességek az `Ability` osztályt használják, így a gyorssáv és a kezelőfelület változatlan maradhat.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
