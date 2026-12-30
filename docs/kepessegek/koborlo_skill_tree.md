# Kóborló – skill tree

A Kóborló távolról harcol, csapdákkal és jelöléssel irányítja az ellenfeleket. A fája a lövéseit erősíti, és segít távolságot tartani.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal vagy az arcképen megjelenő arany jelvénnyel nyílik. A Tengu maszkja utáni út: [Vadőr és Mesterlövész](koborlo_specializacio.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## A kaszt mostani számai

| | |
| --- | --- |
| Kezdő életerő | 38 |
| Életerő szintenként | 1d10 +2 (átlag 7,5) |
| Átlagos életerő a 10. / 20. / 30. szinten | 106 / 180 / 256 |
| THAC0 | 19, szintenként 1-gyel javul |
| Tulajdonságok | STR 10, DEX 17, CON 14, INT 10, WIS 13, CHA 11 |
| Kezdő fegyver | Rövidíj |

| Alapképesség | Várakozás | Mit tud |
| --- | --- | --- |
| Célzott lövés | 5 mp | Pontos távoli lövés (ügyességtől függő sebzés), +3 találat, 10 csempe. 5 mp cooldown. |
| Csapda | 10 mp | Csapdát raksz a kijelölt pontra: 1 mp után sebzés és 2,5 mp gyökér a körben. 10 mp cooldown. |
| Vadászjel | 14 mp | Megjelöl egy látott célpontot 15 mp-re: AC-ja +3 (könnyebb eltalálni) és minden találat +4 sebzést kap. 14 mp cooldown. |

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
    N0_0["Természet kincse (+2)"]
    N0_1["Túlélő ösztöne (+2)"]
    N0_2["Követő csapás (+2)"]
    N0_3(["Kitérő szökkenés (+2)"])
  end
  subgraph G1["2. kör – 7–11. szint, 5 pont"]
    direction LR
    N1_0["Természet segítsége (+2)"]
    N1_1["Élénkítő étkezés (+2)"]
    N1_2["Tartós lövedék (+2)"]
    N1_3["Fokozott érzékek (+2)"]
    N1_4(["Hármas lövés (+2)"])
  end
  G0 --> G1
  subgraph G2["3. kör – 13–20. szint, 6 pont"]
    direction LR
    N2_0(["Látó lövés (+3)"])
    N2_1["Erős húr (+3)"]
    N2_2["Született vadász (+3)"]
    N2_3(["Tüskeháló (+3)"])
  end
  G1 --> G2
  subgraph G3["4. kör – 22–29. szint, 6 pont"]
    direction LR
    N3_0(["Nyílzápor (+3)"])
    N3_1["Átütő lövés (+3)"]
    N3_2["Ragadozó (+3)"]
  end
  G2 --> G3
```

## Mit ad az egyes szint?

| Szint | Pont | Választható |
| --- | --- | --- |
| 2 | 1. kör | Természet kincse, Túlélő ösztöne, Követő csapás, Kitérő szökkenés |
| 3 | 1. kör | Természet kincse, Túlélő ösztöne, Követő csapás, Kitérő szökkenés |
| 4 | 1. kör | Természet kincse, Túlélő ösztöne, Követő csapás, Kitérő szökkenés |
| 5 | 1. kör | Természet kincse, Túlélő ösztöne, Követő csapás, Kitérő szökkenés |
| 6 | 1. kör | Természet kincse, Túlélő ösztöne, Követő csapás, Kitérő szökkenés |
| 7 | 2. kör | Természet segítsége, Élénkítő étkezés, Tartós lövedék, Fokozott érzékek, Hármas lövés |
| 8 | 2. kör | Természet segítsége, Élénkítő étkezés, Tartós lövedék, Fokozott érzékek, Hármas lövés |
| 9 | 2. kör | Természet segítsége, Élénkítő étkezés, Tartós lövedék, Fokozott érzékek, Hármas lövés |
| 10 | 2. kör | Természet segítsége, Élénkítő étkezés, Tartós lövedék, Fokozott érzékek, Hármas lövés |
| 11 | 2. kör | Természet segítsége, Élénkítő étkezés, Tartós lövedék, Fokozott érzékek, Hármas lövés |
| 12 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 13 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 14 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 15 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 16 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 17 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 18 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 19 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 20 | 3. kör | Látó lövés, Erős húr, Született vadász, Tüskeháló |
| 21 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 22 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 23 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 24 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 25 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 26 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 27 | alkaszt | Vadőr vagy Mesterlövész képessége |
| 28 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 29 | 4. kör | Nyílzápor, Átütő lövés, Ragadozó |
| 30 | alkaszt | Vadőr vagy Mesterlövész képessége |

## 1. kör – 2–6. szint

5 pont jut 4 képességre, amelyek teljes kiépítése 8 pont lenne.

### Természet kincse

**Passzív** · SPD (*Nature's Bounty*) · várakozás / hatótáv: –

A következő szintek magas füvében erdei gyümölcsöt talál.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4 gyümölcs |
| +2 | 6 gyümölcs |

*Példa:* A gyümölcs 1d4+1 HP-t gyógyít, és éhséget csökkent.

*Kód:* fűtaposás, `fruit` tárgy

### Túlélő ösztöne

**Passzív** · SPD-ből átalakítva (*Survivalist's Intuition*) · várakozás / hatótáv: –

Az SPD-ben dobófegyvert ismer fel; itt minden távolsági fegyvert.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3x gyorsabb azonosítás |
| +2 | azonosítás az első találatkor |

*Példa:* 210 csempe helyett +1-en 70.

*Kód:* `gear_id_thresholds`

### Követő csapás

**Passzív** · SPD (*Followup Strike*) · várakozás / hatótáv: –

Távolsági találat után ugyanazon ellenfélen a következő közelharci csapás erősebb.

| Fokozat | Hatás |
| --- | --- |
| +1 | +2 sebzés |
| +2 | +3 sebzés |

*Példa:* Tőrrel (átlag 3,5) +2-n 6,5.

*Kód:* ellenfelenkénti jelző

### Kitérő szökkenés

**Aktív** · Saját javaslat · várakozás / hatótáv: 12 mp / 10 mp

Hátraugrik, és közben rálő a legközelebbi ellenfélre.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 csempe, 60% fegyversebzés |
| +2 | 4 csempe, 80% fegyversebzés |

*Példa:* Rövidíjjal (átlag 4,5) +2-n 3,6 sebzés és 4 csempe távolság.

*Kód:* `dash` + `projectile`

## 2. kör – 7–11. szint

5 pont jut 5 képességre, amelyek teljes kiépítése 10 pont lenne.

### Természet segítsége

**Passzív** · SPD-ből átalakítva (*Nature's Aid*) · várakozás / hatótáv: –

Fű letaposásakor kéregpáncélt kap. Az SPD 0–2 páncélja itt AC-javulás.

| Fokozat | Hatás |
| --- | --- |
| +1 | -1 AC 3 mp-ig |
| +2 | -2 AC 5 mp-ig |

*Példa:* -2 AC kb. 10 százalékponttal kevesebb találat.

*Kód:* `status.shielded`

### Élénkítő étkezés

**Passzív** · SPD-ből átalakítva (*Invigorating Meal*) · várakozás / hatótáv: –

Evés után sietést kap (1,6x sebesség). Az SPD 1/2 köre valós időben túl rövid lenne.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 mp |
| +2 | 5 mp |

*Példa:* +2-n kb. 10 csempe extra út.

*Kód:* `haste` állapot

### Tartós lövedék

**Passzív** · SPD (*Durable Projectiles*) · várakozás / hatótáv: –

A dobófegyverek tovább bírják.

| Fokozat | Hatás |
| --- | --- |
| +1 | +50% tartósság |
| +2 | +75% tartósság |

*Példa:* Szigony: 8 találat helyett 12, illetve 14.

*Kód:* `player.thrown_uses`

### Fokozott érzékek

**Passzív** · SPD (*Heightened Senses*) · várakozás / hatótáv: –

Falon át is érzékeli a közeli lényeket.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 csempe |
| +2 | 3 csempe |

*Példa:* Az ajtó mögötti ellenfél nem lep meg.

*Kód:* `_draw_mind_vision`

### Hármas lövés

**Aktív** · Saját javaslat · várakozás / hatótáv: 10 mp / 9 mp

Három lövedéket lő 20 fokos legyezőben. Egy célpontot több is eltalálhat.

| Fokozat | Hatás |
| --- | --- |
| +1 | lövedékenként 55% fegyversebzés |
| +2 | lövedékenként 70% fegyversebzés |

*Példa:* Hosszúíjjal (átlag 5,5) +2-n legfeljebb 11,6.

*Kód:* `spawn` három szögben

## 3. kör – 13–20. szint

6 pont jut 4 képességre, amelyek teljes kiépítése 12 pont lenne.

### Látó lövés

**Aktív** · SPD (*Seer Shot*) · várakozás / hatótáv: 20 mp

A földre lőtt nyíl belátást ad egy 3x3-as területre.

| Fokozat | Hatás |
| --- | --- |
| +1 | 5 mp |
| +2 | 10 mp |
| +3 | 15 mp |

*Példa:* Csapda vagy láda ellenőrzése belépés nélkül.

*Kód:* `update_fov` másodlagos pont

### Erős húr

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Íj, számszeríj és parittya nagyobbat sebez.

| Fokozat | Hatás |
| --- | --- |
| +1 | +8% sebzés |
| +2 | +16% sebzés |
| +3 | +24% sebzés |

*Példa:* Összetett hosszúíj (átlag 6,5): +3-on 8,1.

*Kód:* `_hit_with_projectile`

### Született vadász

**Passzív** · Saját javaslat · várakozás / hatótáv: a Vadászjel 14 mp-e

A Vadászjel erősebb (alap: +4 sebzés), és a jelölt célpont halála csökkenti a várakozását.

| Fokozat | Hatás |
| --- | --- |
| +1 | +5 sebzés, -30% várakozás |
| +2 | +6 sebzés, -60% várakozás |
| +3 | +7 sebzés, azonnal újra használható |

*Példa:* Három gyors lövés jelölt célon +3-on összesen +21.

*Kód:* `marked_bonus`

### Tüskeháló

**Aktív** · Saját javaslat · várakozás / hatótáv: 20 / 18 / 16 mp; 9 csempe

Tüskés csapdamező: sebez, gyökereztet, és 4 mp-ig véreztet (2/mp).

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 csempe, 1d6, 2,5 mp gyökér |
| +2 | 2,4 csempe, 2d6, 3 mp gyökér |
| +3 | 2,8 csempe, 3d6, 3,5 mp gyökér |

*Példa:* +3-on átlag 10,5 + 8 vérzés.

*Kód:* `kind="trap"`

## 4. kör – 22–29. szint

6 pont jut 3 képességre, amelyek teljes kiépítése 9 pont lenne.

### Nyílzápor

**Aktív** · Saját javaslat · várakozás / hatótáv: 45 / 40 / 36 mp; 9 csempe

3 csempés körre 3 mp-ig fél másodpercenként nyilak hullanak (6 hullám).

| Fokozat | Hatás |
| --- | --- |
| +1 | hullámonként 45% fegyversebzés |
| +2 | hullámonként 55% fegyversebzés |
| +3 | hullámonként 65% fegyversebzés |

*Példa:* Vadászíj +5 (átlag 10,5): +3-on 6 × 6,8 = 41.

*Kód:* `add_hazard`

### Átütő lövés

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Rendszeresen olyan lövést ad le, amely több, egy vonalban álló ellenfélen megy át.

| Fokozat | Hatás |
| --- | --- |
| +1 | minden 5. lövés, 2 ellenfél |
| +2 | minden 4. lövés, 3 ellenfél |
| +3 | minden 3. lövés, 4 ellenfél |

*Példa:* Folyosón a leghatásosabb.

*Kód:* lövedék `pierce` számláló

### Ragadozó

**Passzív** · Saját javaslat · várakozás / hatótáv: –

35% életerő alatti ellenfél ellen erősebb, és feléjük gyorsabban mozog.

| Fokozat | Hatás |
| --- | --- |
| +1 | +15% sebzés, +10% sebesség |
| +2 | +25% sebzés, +15% sebesség |
| +3 | +35% sebzés, +20% sebesség |

*Példa:* 20-as lövés +3-on 27.

*Kód:* `_scaled_damage`, `speed_multiplier`

## Ajánlott elosztások

Mindegyik 22 pont.

**Íjász** – Állva, távolról; Mesterlövészhez.

| Kör | Pontok |
| --- | --- |
| 1. | Természet kincse +1, Túlélő ösztöne +1, Követő csapás +1, Kitérő szökkenés +2 |
| 2. | Tartós lövedék +1, Fokozott érzékek +2, Hármas lövés +2 |
| 3. | Erős húr +3, Született vadász +3 |
| 4. | Nyílzápor +3, Átütő lövés +3 |

**Csapdász** – Helyhez köt, és területre sebez.

| Kör | Pontok |
| --- | --- |
| 1. | Természet kincse +2, Követő csapás +1, Kitérő szökkenés +2 |
| 2. | Természet segítsége +2, Élénkítő étkezés +1, Hármas lövés +2 |
| 3. | Született vadász +3, Tüskeháló +3 |
| 4. | Nyílzápor +3, Ragadozó +3 |

**Erdőjáró** – Túlélés és gyűjtögetés; Vadőrhöz.

| Kör | Pontok |
| --- | --- |
| 1. | Természet kincse +2, Túlélő ösztöne +1, Kitérő szökkenés +2 |
| 2. | Természet segítsége +2, Élénkítő étkezés +1, Tartós lövedék +2 |
| 3. | Erős húr +3, Született vadász +3 |
| 4. | Átütő lövés +3, Ragadozó +3 |

## Erősségek, gyengeségek, kockázatok

**Erősségek**

- Messziről kezd, sokszor sérülés nélkül végez.
- Sok eszköze van az ellenfél megállítására.

**Gyengeségek**

- Beszorítva gyenge.
- A magas fű nélküli szinteken kevesebbet ér.

**Egyensúlyi kockázatok**

- A Született vadász +3 azonnali Vadászjele csak ölés után járjon.
- A Nyílzápor és a Tüskeháló együtt sem gyökereztethet főellenfelet.

## Megvalósítási jegyzet

- A közös pontrendszer, a pajzspont, a mentés és a képességfa-ablak már kész: `game/data/talents.py` (adatok), `game/core/talents.py` (szabályok), `game/ui/talent_panel.py` (ablak).
- A pontok a hős szintjéből számolódnak, csak a megtanult fokozatok mentődnek. Régi mentésnél ezért visszamenőleg is járnak.
- Ehhez a kaszthoz a képességlista (`CLASS_TREES`) és a hatások megírása hiányzik.
- Az aktív képességek az `Ability` osztályt használják, így a gyorssáv és a kezelőfelület változatlan maradhat.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
