# Varázsló – skill tree

A Varázsló a legtörékenyebb kaszt, de távolról és egyszerre többekre sebez. A fája a varázslatai kockáit növeli, és ad néhány menekülési eszközt.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal vagy az arcképen megjelenő arany jelvénnyel nyílik. A Tengu maszkja utáni út: [Nekromanta és Warlock](varazslo_specializacio.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## A kaszt mostani számai

| | |
| --- | --- |
| Kezdő életerő | 26 |
| Életerő szintenként | 1d10 +1 (átlag 6,5) |
| Átlagos életerő a 10. / 20. / 30. szinten | 84 / 150 / 214 |
| THAC0 | 20, szintenként 1-gyel javul |
| Tulajdonságok | STR 10, DEX 14, CON 12, INT 17, WIS 13, CHA 11 |
| Kezdő fegyver | Szikra-pálca |

| Alapképesség | Várakozás | Mit tud |
| --- | --- | --- |
| Varázslövedék | 3,5 mp | Mágikus lövedék (intelligenciától függő sebzés), +3 találat, 11 csempe, soha nem téveszt. 3,5 mp cooldown. |
| Fagyhullám | 9 mp | Jeges robbanás a varázsló körül: hideg sebzés, 4 mp lassulás és 1,2 mp gyökér. 9 mp cooldown. |
| Láncvillám | 11 mp | Villám 3 közeli ellenfél között; az ügyesség-mentődobás sikerével fél sebzés. 11 mp cooldown. |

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
    N0_0["Erőt adó étkezés (+2)"]
    N0_1["Tudós ösztöne (+2)"]
    N0_2["Utózengő varázs (+2)"]
    N0_3(["Szikraszórás (+2)"])
  end
  subgraph G1["2. kör – 7–11. szint, 5 pont"]
    direction LR
    N1_0["Tartalék pajzs (+2)"]
    N1_1["Feltöltő étkezés (+2)"]
    N1_2["Beírt hatalom (+2)"]
    N1_3["Arkán látás (+2)"]
    N1_4(["Villanás (+2)"])
  end
  G0 --> G1
  subgraph G2["3. kör – 13–20. szint, 6 pont"]
    direction LR
    N2_0(["Mana-pajzs (+3)"])
    N2_1["Végső erő (+3)"]
    N2_2["Elemi mester (+3)"]
    N2_3(["Gravitációs örvény (+3)"])
  end
  G1 --> G2
  subgraph G3["4. kör – 22–29. szint, 6 pont"]
    direction LR
    N3_0["Varázsvisszhang (+3)"]
    N3_1(["Meteor (+3)"])
    N3_2["Arkán test (+3)"]
  end
  G2 --> G3
```

## Mit ad az egyes szint?

| Szint | Pont | Választható |
| --- | --- | --- |
| 2 | 1. kör | Erőt adó étkezés, Tudós ösztöne, Utózengő varázs, Szikraszórás |
| 3 | 1. kör | Erőt adó étkezés, Tudós ösztöne, Utózengő varázs, Szikraszórás |
| 4 | 1. kör | Erőt adó étkezés, Tudós ösztöne, Utózengő varázs, Szikraszórás |
| 5 | 1. kör | Erőt adó étkezés, Tudós ösztöne, Utózengő varázs, Szikraszórás |
| 6 | 1. kör | Erőt adó étkezés, Tudós ösztöne, Utózengő varázs, Szikraszórás |
| 7 | 2. kör | Tartalék pajzs, Feltöltő étkezés, Beírt hatalom, Arkán látás, Villanás |
| 8 | 2. kör | Tartalék pajzs, Feltöltő étkezés, Beírt hatalom, Arkán látás, Villanás |
| 9 | 2. kör | Tartalék pajzs, Feltöltő étkezés, Beírt hatalom, Arkán látás, Villanás |
| 10 | 2. kör | Tartalék pajzs, Feltöltő étkezés, Beírt hatalom, Arkán látás, Villanás |
| 11 | 2. kör | Tartalék pajzs, Feltöltő étkezés, Beírt hatalom, Arkán látás, Villanás |
| 12 | alkaszt | Nekromanta vagy Warlock képessége |
| 13 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 14 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 15 | alkaszt | Nekromanta vagy Warlock képessége |
| 16 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 17 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 18 | alkaszt | Nekromanta vagy Warlock képessége |
| 19 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 20 | 3. kör | Mana-pajzs, Végső erő, Elemi mester, Gravitációs örvény |
| 21 | alkaszt | Nekromanta vagy Warlock képessége |
| 22 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 23 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 24 | alkaszt | Nekromanta vagy Warlock képessége |
| 25 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 26 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 27 | alkaszt | Nekromanta vagy Warlock képessége |
| 28 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 29 | 4. kör | Varázsvisszhang, Meteor, Arkán test |
| 30 | alkaszt | Nekromanta vagy Warlock képessége |

## 1. kör – 2–6. szint

5 pont jut 4 képességre, amelyek teljes kiépítése 8 pont lenne.

### Erőt adó étkezés

**Passzív** · SPD (*Empowering Meal*) · várakozás / hatótáv: –

Evés után a következő 3 varázssebzés erősebb.

| Fokozat | Hatás |
| --- | --- |
| +1 | +2 sebzés |
| +2 | +3 sebzés |

*Példa:* Három Varázslövedékre összesen +9 sebzés.

*Kód:* `_cast_ability` sebzésbónusz

### Tudós ösztöne

**Passzív** · SPD-ből átalakítva (*Scholar's Intuition*) · várakozás / hatótáv: –

Az SPD-ben pálcákat ismer fel gyorsabban, itt a felvett ismeretlen tekercseket.

| Fokozat | Hatás |
| --- | --- |
| +1 | 33% esély azonnali felismerésre |
| +2 | 66% esély azonnali felismerésre |

*Példa:* Három ismeretlen tekercsből +2-n átlag kettő rögtön ismert.

*Kód:* `player.identified_scrolls`

### Utózengő varázs

**Passzív** · SPD (*Lingering Magic*) · várakozás / hatótáv: –

Varázslat után a következő fizikai csapás erősebb.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1–2 sebzés |
| +2 | +2 sebzés |

*Példa:* Tőrrel (átlag 3,5) +2-n 5,5.

*Kód:* `_melee_attack` bónusz

### Szikraszórás

**Aktív** · Saját javaslat · várakozás / hatótáv: 9 mp / 8 mp

60 fokos kúpban tüzet szór maga elé.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4 csempe, 2d4 + INT-módosító tűz |
| +2 | 4 csempe, 2d6 + INT-módosító tűz |

*Példa:* 17 INT (+3): +2-n átlag 10 célpontonként.

*Kód:* `kind="nova"` irányszűréssel

## 2. kör – 7–11. szint

5 pont jut 5 képességre, amelyek teljes kiépítése 10 pont lenne.

### Tartalék pajzs

**Passzív** · SPD-ből átalakítva (*Backup Barrier*) · várakozás / hatótáv: 15 mp-enként egyszer

Az SPD-ben az utolsó pálcatöltet után jár. Itt akkor, ha mindhárom alapképesség várakozik; a szinttel nő.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 + szint/3 pajzspont |
| +2 | 5 + szint/2 pajzspont |

*Példa:* 20. szinten +2-n 15 pajzspont.

*Kód:* `player.cooldowns`

### Feltöltő étkezés

**Passzív** · SPD-ből átalakítva (*Energizing Meal*) · várakozás / hatótáv: –

Evés után a várakozások kétszer gyorsabban telnek. Az SPD 5/8 környi pálcatöltésének felel meg.

| Fokozat | Hatás |
| --- | --- |
| +1 | 5 mp-ig |
| +2 | 8 mp-ig |

*Példa:* +2-n minden képesség 8 mp-et nyer.

*Kód:* `player.tick_cooldowns`

### Beírt hatalom

**Passzív** · SPD-ből átalakítva (*Inscribed Power*) · várakozás / hatótáv: –

Tekercs olvasása után a következő varázslatok erősebbek (az SPD-ben +2 pálcaszint).

| Fokozat | Hatás |
| --- | --- |
| +1 | 2 varázslat, +25% sebzés |
| +2 | 3 varázslat, +25% sebzés |

*Példa:* Fejlesztési tekercs után kétszer ennyi varázslatra szól.

*Kód:* `_apply_scroll`

### Arkán látás

**Passzív** · SPD (*Arcane Vision*) · várakozás / hatótáv: –

A varázslattal eltalált ellenfelet falon át is látja.

| Fokozat | Hatás |
| --- | --- |
| +1 | 10 mp |
| +2 | 15 mp |

*Példa:* A menekülő tolvaj követhető.

*Kód:* a `mind_vision` rajzolása egy célpontra

### Villanás

**Aktív** · Saját javaslat · várakozás / hatótáv: 18 mp / 14 mp

Egy látott, szabad csempére teleportál.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4 csempe |
| +2 | 6 csempe |

*Példa:* +2-n két csempével messzebbre visz, mint a Szikraszórás hatótávja.

*Kód:* `kind="dash"`

## 3. kör – 13–20. szint

6 pont jut 4 képességre, amelyek teljes kiépítése 12 pont lenne.

### Mana-pajzs

**Aktív** · SPD-ből átalakítva (*Shield Battery*) · várakozás / hatótáv: 30 mp

Varázserejét pajzsponttá alakítja; cserébe mindhárom alapképessége legalább 4 mp-ig várakozik. Az SPD-ben töltetenként 4/6% max. HP jár.

| Fokozat | Hatás |
| --- | --- |
| +1 | 12% max. HP pajzs |
| +2 | 18% max. HP pajzs |
| +3 | 24% max. HP pajzs |

*Példa:* 150 max. HP: +3-on 36 pajzspont.

*Kód:* pajzspont-mező, `cooldowns`

### Végső erő

**Passzív** · SPD-ből átalakítva (*Desperate Power*) · várakozás / hatótáv: –

Az SPD-ben az utolsó töltet +1/+2/+3 szintű. Itt 30% életerő alatt erősödnek a varázslatok.

| Fokozat | Hatás |
| --- | --- |
| +1 | +15% varázssebzés |
| +2 | +30% varázssebzés |
| +3 | +45% varázssebzés |

*Példa:* Átlag 25-ös lövedék +3-on 36.

*Kód:* `_scaled_damage`

### Elemi mester

**Passzív** · Saját javaslat · várakozás / hatótáv: –

A Varázslövedék, a Fagyhullám és a Láncvillám kockái nőnek.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1d6 |
| +2 | +2d6 |
| +3 | +3d6 |

*Példa:* Varázslövedék 17 INT-tel: 2d6+8 (átlag 15) helyett 5d6+8 (átlag 25,5).

*Kód:* `Ability.dice` futásidőben

### Gravitációs örvény

**Aktív** · Saját javaslat · várakozás / hatótáv: 24 / 22 / 20 mp; 8 csempe

Egy pontra húzza a környező ellenfeleket. Főellenfelet nem mozdít, csak sebez.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 csempe, 1d6, 1 mp gyökér |
| +2 | 3,5 csempe, 2d6, 1,5 mp gyökér |
| +3 | 4 csempe, 3d6, 2 mp gyökér |

*Példa:* Utána a Láncvillám biztosan 3 célpontot talál.

*Kód:* `kind="trap"` + mozgatás

## 4. kör – 22–29. szint

6 pont jut 3 képességre, amelyek teljes kiépítése 9 pont lenne.

### Varázsvisszhang

**Passzív** · Saját javaslat · várakozás / hatótáv: –

A sebző varázslat eséllyel ingyen megismétlődik fél erővel. A visszhang nem visszhangzik.

| Fokozat | Hatás |
| --- | --- |
| +1 | 15% esély |
| +2 | 25% esély |
| +3 | 35% esély |

*Példa:* +3-on átlagosan +17,5% varázssebzés.

*Kód:* `_cast_ability` vége

### Meteor

**Aktív** · Saját javaslat · várakozás / hatótáv: 45 / 40 / 35 mp; 9 csempe

1,2 mp jelzés után 2,5 csempés körben becsapódik; a hőst nem sebzi.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4d8 + 2×INT-módosító tűz |
| +2 | 6d8 + 2×INT-módosító tűz |
| +3 | 8d8 + 2×INT-módosító tűz |

*Példa:* 17 INT: +3-on átlag 42 célpontonként.

*Kód:* `spawn_circle`

### Arkán test

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Testét átjárja a mágia: erősebb varázslat, kevesebb elszenvedett sebzés.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1 INT-módosító, -5% sebzés |
| +2 | +2 INT-módosító, -10% sebzés |
| +3 | +3 INT-módosító, -15% sebzés |

*Példa:* A Varázslövedék kétszer számolja az INT-et: +3-on +6 sebzés.

*Kód:* `ability_mod`, `resist_pct`

## Ajánlott elosztások

Mindegyik 22 pont.

**Elemi romboló** – A legtöbb tiszta varázssebzés.

| Kör | Pontok |
| --- | --- |
| 1. | Erőt adó étkezés +2, Utózengő varázs +1, Szikraszórás +2 |
| 2. | Beírt hatalom +2, Arkán látás +1, Villanás +2 |
| 3. | Végső erő +3, Elemi mester +3 |
| 4. | Varázsvisszhang +3, Meteor +3 |

**Túlélő tudós** – Pajzsok, villanás, terelés.

| Kör | Pontok |
| --- | --- |
| 1. | Erőt adó étkezés +2, Tudós ösztöne +1, Szikraszórás +2 |
| 2. | Tartalék pajzs +2, Feltöltő étkezés +1, Villanás +2 |
| 3. | Mana-pajzs +3, Elemi mester +3 |
| 4. | Meteor +3, Arkán test +3 |

**Harcmágus** – Közel megy; Warlockhoz ajánlott.

| Kör | Pontok |
| --- | --- |
| 1. | Erőt adó étkezés +1, Utózengő varázs +2, Szikraszórás +2 |
| 2. | Tartalék pajzs +2, Beírt hatalom +2, Villanás +1 |
| 3. | Mana-pajzs +3, Elemi mester +3 |
| 4. | Varázsvisszhang +3, Arkán test +3 |

## Erősségek, gyengeségek, kockázatok

**Erősségek**

- A legerősebb területi sebzés.
- Falon át is követi a célpontját.

**Gyengeségek**

- A legkevesebb életerő.
- Várakozás közben alig véd valami.

**Egyensúlyi kockázatok**

- A Beírt hatalom, a Végső erő és a Vérpaktum szorzói **összeadódjanak**, ne szorzódjanak.
- A Varázsvisszhang nem indíthat új visszhangot.

## Megvalósítási jegyzet

- A közös pontrendszer, a pajzspont, a mentés és a képességfa-ablak már kész: `game/data/talents.py` (adatok), `game/core/talents.py` (szabályok), `game/ui/talent_panel.py` (ablak).
- A pontok a hős szintjéből számolódnak, csak a megtanult fokozatok mentődnek. Régi mentésnél ezért visszamenőleg is járnak.
- Ehhez a kaszthoz a képességlista (`CLASS_TREES`) és a hatások megírása hiányzik.
- Az aktív képességek az `Ability` osztályt használják, így a gyorssáv és a kezelőfelület változatlan maradhat.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
