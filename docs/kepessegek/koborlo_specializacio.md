# Kóborló – specializációk a Tengu maszkja után

Tengu a 10. szinten elejti a maszkját. Használatakor a Kóborló véglegesen választ két út közül: **Vadőr** vagy **Mesterlövész**.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal nyílik. A közös kasztfa: [Kóborló skill tree](koborlo_skill_tree.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## Hogyan működik?

- A maszk **azonnal** megadja az út alaperejét, pont nélkül.
- A 12., 15., 18., 21., 24., 27. és 30. szint pontja az út négy képességére költhető. Ez **7 pont**, a teljes kiépítés 12 lenne, tehát választani kell.
- Bármelyik képesség nyitható elsőként, de mindegyikből legfeljebb +3 lehet.
- A kasztfa 22 pontja és minden megszerzett képessége megmarad. A lecserélt alapképesség helyére az új kerül.

## Összevetés

| | Vadőr | Mesterlövész |
| --- | --- | --- |
| Lényege | A természet a szövetségese: a fű elrejti, védi és gyógyítja. | Egyetlen jól irányzott lövés dönt; közelre egykezes penge marad. |
| Alaperő a maszktól | Erdő szeme, Burjánzás, Erdő gyermeke | Fegyverzet, Páncélátütés, Mesterlövészjel |
| Képességek | Kéregbőr, Harmatpajzs, Tartós hegyek, Erdő haragja | Sasszem, Közös bűbáj, Egyenletes légzés, Fejlövés |

```mermaid
flowchart TD
  subgraph G0["Tengu maszkja"]
    direction LR
    N0_0["Végleges választás"]
  end
  G0 --> S0["Vadőr"]
  S0 --> S0_0["Kéregbőr"]
  S0 --> S0_1["Harmatpajzs"]
  S0 --> S0_2["Tartós hegyek"]
  S0 --> S0_3(["Erdő haragja"])
  G0 --> S1["Mesterlövész"]
  S1 --> S1_0["Sasszem"]
  S1 --> S1_1["Közös bűbáj"]
  S1 --> S1_2["Egyenletes légzés"]
  S1 --> S1_3(["Fejlövés"])
```

## Vadőr

A természet a szövetségese: a fű elrejti, védi és gyógyítja.

### Alaperő – azonnal a maszktól

- **Erdő szeme** (SPD): Passzív. Átlát a magas füvön, mintha üres csempe lenne.
- **Burjánzás** (SPD-ből átalakítva): Aktív, a Csapda helyére kerül. 6 csempén belül 3x3-as magas füvet növeszt, a benne álló ellenfeleket 1 mp-re legyökerezteti. Várakozás 16 mp. Az SPD-ben elültetett magok körül nő a fű; magok itt nincsenek.
- **Erdő gyermeke** (SPD-ből átalakítva): Passzív. Fűben állva a Bénító, Méreg, Maró és Láng ital felhője nem árt neki. Az SPD-ben egyetlen növény sem ártalmas a Vadőrre.

### Képességek

#### Kéregbőr

**Passzív** · SPD-ből átalakítva (*Barkskin*) · várakozás / hatótáv: –

Fűre lépve kéregpáncélt kap, amely minden találatból levon, és másodpercenként 1-gyel fogy. Az SPD a szint 50/100/150%-áig ad páncélt; itt a sebzések kisebbek, ezért ennek ötöde jár.

| Fokozat | Hatás |
| --- | --- |
| +1 | 0 – szint 10%-a |
| +2 | 0 – szint 20%-a |
| +3 | 0 – szint 30%-a |

*Példa:* 30. szint, +3: találatonként 0–9 levonás.

*Kód:* `flat_dr`

#### Harmatpajzs

**Passzív** · SPD (*Shielding Dew*) · várakozás / hatótáv: –

Teljes életerőnél a harmatcsepp pajzspontot ad, legfeljebb a megadott határig.

| Fokozat | Hatás |
| --- | --- |
| +1 | 20% max. HP |
| +2 | 40% max. HP |
| +3 | 60% max. HP |

*Példa:* 200 max. HP: +3-on legfeljebb 120 pajzspont.

*Kód:* `dew.py`

#### Tartós hegyek

**Passzív** · SPD (*Durable Tips*) · várakozás / hatótáv: –

A bevont, gyújtó- és curare dárdák tovább bírják.

| Fokozat | Hatás |
| --- | --- |
| +1 | 2x tartósság |
| +2 | 3x tartósság |
| +3 | 4x tartósság |

*Példa:* Bevont dárda: 2 találat helyett +3-on 8.

*Kód:* `thrown_uses`

#### Erdő haragja

**Aktív** · Saját javaslat · várakozás / hatótáv: 45 / 40 / 35 mp

Fűben állva távolsági találatai eséllyel gyökereztetnek (1 mp) és mérgeznek.

| Fokozat | Hatás |
| --- | --- |
| +1 | 8 mp, 25% esély |
| +2 | 10 mp, 35% esély |
| +3 | 12 mp, 45% esély |

*Példa:* Rövidíj 0,9 mp/lövés: +3-on 12 mp alatt 13 lövésből átlag 6.

*Kód:* `_hit_with_projectile`

### Korlátok

- Fű nélküli szinteken a Burjánzásra szorul.
- A fű éghető: tűz ellen óvatosan kell használni.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Őstölgy | Kéregbőr +3, Harmatpajzs +3, Erdő haragja +1 |
| Mérgező erdő | Kéregbőr +2, Tartós hegyek +2, Erdő haragja +3 |

## Mesterlövész

Egyetlen jól irányzott lövés dönt; közelre egykezes penge marad.

### Alaperő – azonnal a maszktól

- **Fegyverzet** (Saját javaslat): **Csak lőfegyvert és egykezes közelharci fegyvert viselhet.** Lőfegyver: Rövidíj, Vadász íj, Hosszúíj, Összetett hosszúíj, Számszeríj, Kis és Nagy számszeríj, Parittya. Kétkezes közelharci fegyver, dobófegyver, pálca és bot nem használható. A lőfegyver és az egykezes között azonnal vált.
- **Páncélátütés** (SPD-ből átalakítva): Lövései figyelmen kívül hagyják a sebzéslevonást, és a célpont AC-ját legalább 8-nak veszik. Az SPD-ben a lövés teljesen átüti a páncélt.
- **Mesterlövészjel** (SPD-ből átalakítva): A Célzott lövés 4 mp-re megjelöli a célt (az SPD-ben dobófegyver teszi). A jel elkölthető egy különleges lövésre: **íj** – azonnali lövés 66,7% sebzéssel; **parittya** – 3 lövés 50–50% sebzéssel; **számszeríj** – 2 mp célzás, biztos találat, távolsággal növő sebzés: 1,2 × 1,125^(táv - 1), legfeljebb 3x.

### Képességek

#### Sasszem

**Passzív** · SPD (*Farsight*) · várakozás / hatótáv: –

Messzebbre lát.

| Fokozat | Hatás |
| --- | --- |
| +1 | +25% látótáv |
| +2 | +50% látótáv |
| +3 | +75% látótáv |

*Példa:* Az alap 10 csempe +3-on 17,5. A lövés hatótávja nem nő.

*Kód:* `update_fov` sugár

#### Közös bűbáj

**Passzív** · SPD-ből átalakítva (*Shared Enchantment*) · várakozás / hatótáv: –

Az SPD-ben a dobófegyver örökli az íj bűbáját; itt a viselt egykezes fegyver.

| Fokozat | Hatás |
| --- | --- |
| +1 | 33% esély |
| +2 | 67% esély |
| +3 | 100% esély |

*Példa:* Lángoló íjjal a tőr is gyújthat.

*Kód:* `_proc_enchantment`

#### Egyenletes légzés

**Passzív** · Saját javaslat · várakozás / hatótáv: –

1 mp mozdulatlanság után pontosabb és erősebb a lövése.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1 találat, +10% sebzés |
| +2 | +2 találat, +20% sebzés |
| +3 | +3 találat, +30% sebzés |

*Példa:* Nagy számszeríj (átlag 13): +3-on 16,9.

*Kód:* állásidő a hősön

#### Fejlövés

**Aktív** · Saját javaslat · várakozás / hatótáv: 40 / 35 / 30 mp

1,5 mp célzás után biztosan találó lövés. Sebzéskor a célzás megszakad, és a várakozás fele elvész.

| Fokozat | Hatás |
| --- | --- |
| +1 | 12 csempe, 250% fegyversebzés |
| +2 | 14 csempe, 300% fegyversebzés |
| +3 | 16 csempe, 350% fegyversebzés |

*Példa:* Nagy számszeríj +5 (átlag 18): +3-on 63.

*Kód:* `Ability.windup`, `kind="projectile"`

### Korlátok

- Meglévő két- és dobófegyvereit eladhatja vagy eltárolhatja, de nem veheti kézbe.
- A legtöbb sebzése állva jön ki, ezért a bekerítés a gyengéje.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Egy lövés, egy halott | Sasszem +2, Egyenletes légzés +3, Fejlövés +2 |
| Kétfegyveres felderítő | Sasszem +1, Közös bűbáj +3, Egyenletes légzés +2, Fejlövés +1 |

## Egyensúly mind a nyolc útra

Egy célpontra jutó, tartós sebzés másodpercenként. Ez **becslés, nem játékbeli mérés**.

| Út | 12. szint | 20. szint | 30. szint | Életerő (12 / 20 / 30) |
| --- | ---: | ---: | ---: | --- |
| Gladiátor | 19,4 | 25,7 | 34,2 | 142 / 210 / 294 |
| Kensai | 19,0 | 26,3 | 34,2 | 142 / 210 / 294 |
| Nekromanta | 13,9 | 23,1 | 32,6 | 98 / 150 / 214 |
| Warlock | 10,8 | 19,1 | 29,5 | 98 / 150 / 214 |
| Bérgyilkos | 16,5 | 24,7 | 35,7 | 104 / 156 / 220 |
| Szabadfutó | 18,2 | 29,7 | 45,0 | 104 / 156 / 220 |
| **Vadőr** | 12,9 | 20,9 | 32,4 | 120 / 180 / 256 |
| **Mesterlövész** | 14,9 | 24,7 | 39,1 | 120 / 180 / 256 |

**Feltevések:** +2 / +5 / +8-as fegyver (Katana, Tőrkés, Összetett hosszúíj, Szikra-pálca), +1 / +2 / +3 Erő-módosító, 6 / 4 / 2-es ellenfél-AC, a kasztfa sebző képességei a megfelelő szinten kiépítve. A támadások közti idő a fegyver várakozása.

**Ami nincs benne:** több célpont, kábítás, gyógyulás, mozgás közben kihagyott támadás, valamint a Bérgyilkos azonnali kivégzése. Összehasonlításul egy szikla-gólemnek a 12. szinten 83, egy Trónőr démonnak a 24.-en 144 életereje van.

## Megvalósítási jegyzet

- A maszk már minden kasztnál a `SUBCLASSES` bejegyzéseiből kínál utat; két új bejegyzés kell `parent="koborlo"` értékkel, valamint a `SUBCLASS_TREES` és a hatások.
- Az alkasztpontok a szintből számolódnak, külön számláló nem kell.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
