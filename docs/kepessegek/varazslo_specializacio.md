# Varázsló – specializációk a Tengu maszkja után

Tengu a 10. szinten elejti a maszkját. Használatakor a Varázsló véglegesen választ két út közül: **Nekromanta** vagy **Warlock**.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal nyílik. A közös kasztfa: [Varázsló skill tree](varazslo_skill_tree.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## Hogyan működik?

- A maszk **azonnal** megadja az út alaperejét, pont nélkül.
- A 12., 15., 18., 21., 24., 27. és 30. szint pontja az út négy képességére költhető. Ez **7 pont**, a teljes kiépítés 12 lenne, tehát választani kell.
- Bármelyik képesség nyitható elsőként, de mindegyikből legfeljebb +3 lehet.
- A kasztfa 22 pontja és minden megszerzett képessége megmarad. A lecserélt alapképesség helyére az új kerül.

## Összevetés

| | Nekromanta | Warlock |
| --- | --- | --- |
| Lényege | Holttestekből csontvázsereget emel, és hátulról irányítja. | Megjelöli áldozatai lelkét, és abból él, amit kitép belőlük. |
| Alaperő a maszktól | Csontidézés, Hű szolgák | Lélekjel, Életszívás |
| Képességek | Csonthad, Lélekszolgák, Sötét kötelék, Csontrobbanás | Lélekszívó, Lélekfaló, Vérpaktum, Rontás |

```mermaid
flowchart TD
  subgraph G0["Tengu maszkja"]
    direction LR
    N0_0["Végleges választás"]
  end
  G0 --> S0["Nekromanta"]
  S0 --> S0_0["Csonthad"]
  S0 --> S0_1["Lélekszolgák"]
  S0 --> S0_2(["Sötét kötelék"])
  S0 --> S0_3(["Csontrobbanás"])
  G0 --> S1["Warlock"]
  S1 --> S1_0["Lélekszívó"]
  S1 --> S1_1["Lélekfaló"]
  S1 --> S1_2(["Vérpaktum"])
  S1 --> S1_3(["Rontás"])
```

## Nekromanta

Holttestekből csontvázsereget emel, és hátulról irányítja.

### Alaperő – azonnal a maszktól

- **Csontidézés** (Saját javaslat): Aktív, a Fagyhullám helyére kerül. 6 csempén belüli holttestből csontvázat emel; holttest nélkül a jelenlegi életerő 10%-áért. Várakozás 10 mp, élettartam 60 mp, egyszerre legfeljebb 2 csontváz. A csontváz: 24 + 3 × szint HP, 1d6 + szint/8 sebzés 1,6 mp-enként, AC 8 - szint/6.
- **Hű szolgák** (Saját javaslat): Passzív. A 10 csempénél messzebb kerülő csontváz magától a hőshöz teleportál, és a szintek között követi.

### Képességek

#### Csonthad

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Nagyobb és szívósabb sereg.

| Fokozat | Hatás |
| --- | --- |
| +1 | legfeljebb 3 csontváz |
| +2 | legfeljebb 3 csontváz, +20% HP |
| +3 | legfeljebb 4 csontváz, +20% HP |

*Példa:* 20. szinten 84 HP helyett 101 HP darabonként.

*Kód:* `team="player"` lények, a tükörkép mintájára

#### Lélekszolgák

**Passzív** · SPD-ből átalakítva (*Necromancer's Minions*) · várakozás / hatótáv: –

Az SPD-ben a Warlock lélekjelölt áldozataiból lesz szellem; itt a hős vagy a csontvázai által megölt bármely ellenfélből. A szellem 20 mp-ig harcol, nem számít a korlátba, egyszerre legfeljebb 2.

| Fokozat | Hatás |
| --- | --- |
| +1 | 13% esély |
| +2 | 27% esély |
| +3 | 40% esély |

*Példa:* Tíz ölésből +3-on átlag négy szellem.

*Kód:* `_on_death`, `wraith` sablon

#### Sötét kötelék

**Aktív** · Saját javaslat · várakozás / hatótáv: 14 / 12 / 10 mp

Minden csontvázat a hőshöz teleportál és meggyógyít.

| Fokozat | Hatás |
| --- | --- |
| +1 | 25% max. HP gyógyítás |
| +2 | 35% max. HP gyógyítás |
| +3 | 45% max. HP gyógyítás |

*Példa:* 20. szint, 84 HP-s csontváz: +3-on 38 HP.

*Kód:* `_recall_skeleton`

#### Csontrobbanás

**Aktív** · Saját javaslat · várakozás / hatótáv: 12 / 11 / 10 mp

Feláldozza a célponthoz legközelebbi csontvázat, amely 2,5 csempén belül robban.

| Fokozat | Hatás |
| --- | --- |
| +1 | a csontváz HP-jának 30%-a |
| +2 | a csontváz HP-jának 40%-a |
| +3 | a csontváz HP-jának 50%-a |

*Példa:* 101 HP-s csontvázból +3-on 50 sebzés.

*Kód:* `spawn_circle`

### Korlátok

- Az idézettek nem adnak XP-t és zsákmányt.
- Szentelt víz és főellenfelek körsebzése gyorsan letarolja a sereget.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Seregvezér | Csonthad +3, Lélekszolgák +1, Sötét kötelék +3 |
| Robbantó | Csonthad +3, Lélekszolgák +1, Csontrobbanás +3 |

## Warlock

Megjelöli áldozatai lelkét, és abból él, amit kitép belőlük.

### Alaperő – azonnal a maszktól

- **Lélekjel** (SPD-ből átalakítva): Az SPD Soul Mark képlete. Sebző varázslat 1,07 - 0,92^(n+1) eséllyel jelöl, ahol n = szint/5 lefelé kerekítve; a jel 10 + n mp-ig tart. 12. szinten 29%, 20.-on 41%, 30.-on 51% az esély.
- **Életszívás** (SPD): A jelölt ellenfélen okozott fizikai sebzés 40%-a (5 sebzésenként 2 HP) gyógyítja. Varázslat alapból nem gyógyít.

### Képességek

#### Lélekszívó

**Passzív** · SPD-ből átalakítva (*Soul Siphon*) · várakozás / hatótáv: –

Az SPD-ben a társak fizikai sebzése is gyógyít ilyen hatékonysággal; itt a saját varázslat is.

| Fokozat | Hatás |
| --- | --- |
| +1 | 13% hatékonyság |
| +2 | 27% hatékonyság |
| +3 | 40% hatékonyság |

*Példa:* A 40% életszívásból: 30 varázssebzés +3-on 4,8 HP.

*Kód:* `apply_damage` forrás szerint

#### Lélekfaló

**Passzív** · SPD (*Soul Eater*) · várakozás / hatótáv: –

Jelölt ellenfél fizikai sebzése jóllakottságot ad; halálakor eséllyel működésbe lépnek az evéshez kötött képességek.

| Fokozat | Hatás |
| --- | --- |
| +1 | 0,33 mp/sebzés, 10% esély |
| +2 | 0,67 mp/sebzés, 20% esély |
| +3 | 1 mp/sebzés, 30% esély |

*Példa:* Jól illik az Erőt adó és a Feltöltő étkezéshez.

*Kód:* `player.hunger`

#### Vérpaktum

**Aktív** · Saját javaslat · várakozás / hatótáv: 25 / 22 / 20 mp

Jelenlegi életerejéből fizetve erősíti a következő 3 varázslatát. Megölni nem tudja magát vele.

| Fokozat | Hatás |
| --- | --- |
| +1 | 12% HP, +30% sebzés |
| +2 | 10% HP, +45% sebzés |
| +3 | 8% HP, +60% sebzés |

*Példa:* 150 HP-ból +3-on 12 HP az ára.

*Kód:* `_cast_ability`

#### Rontás

**Aktív** · Saját javaslat · várakozás / hatótáv: 18 / 16 / 14 mp; 9 csempe

Elátkoz egy ellenfelet 8 mp-re: gyengébben üt, és 2 mp-enként sebződik (4-szer). Jelet is tesz rá.

| Fokozat | Hatás |
| --- | --- |
| +1 | -15% sebzés, 1d4 alkalmanként |
| +2 | -25% sebzés, 2d4 alkalmanként |
| +3 | -35% sebzés, 3d4 alkalmanként |

*Példa:* +3-on átlag 4 × 7,5 = 30 sebzés.

*Kód:* `weaken` + időzített sebzés

### Korlátok

- A gyógyuláshoz közel kell mennie és fegyverrel ütnie.
- Élettelen célpontot (kristály, csontváz, gépezet) nem lehet lélekjellel ellátni.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Vérmágus | Lélekszívó +3, Vérpaktum +3, Rontás +1 |
| Átokhozó | Lélekszívó +2, Lélekfaló +1, Vérpaktum +1, Rontás +3 |

## Egyensúly mind a nyolc útra

Egy célpontra jutó, tartós sebzés másodpercenként. Ez **becslés, nem játékbeli mérés**.

| Út | 12. szint | 20. szint | 30. szint | Életerő (12 / 20 / 30) |
| --- | ---: | ---: | ---: | --- |
| Gladiátor | 19,4 | 25,7 | 34,2 | 142 / 210 / 294 |
| Kensai | 19,0 | 26,3 | 34,2 | 142 / 210 / 294 |
| **Nekromanta** | 13,9 | 23,1 | 32,6 | 98 / 150 / 214 |
| **Warlock** | 10,8 | 19,1 | 29,5 | 98 / 150 / 214 |
| Bérgyilkos | 16,5 | 24,7 | 35,7 | 104 / 156 / 220 |
| Szabadfutó | 18,2 | 29,7 | 45,0 | 104 / 156 / 220 |
| Vadőr | 12,9 | 20,9 | 32,4 | 120 / 180 / 256 |
| Mesterlövész | 14,9 | 24,7 | 39,1 | 120 / 180 / 256 |

**Feltevések:** +2 / +5 / +8-as fegyver (Katana, Tőrkés, Összetett hosszúíj, Szikra-pálca), +1 / +2 / +3 Erő-módosító, 6 / 4 / 2-es ellenfél-AC, a kasztfa sebző képességei a megfelelő szinten kiépítve. A támadások közti idő a fegyver várakozása.

**Ami nincs benne:** több célpont, kábítás, gyógyulás, mozgás közben kihagyott támadás, valamint a Bérgyilkos azonnali kivégzése. Összehasonlításul egy szikla-gólemnek a 12. szinten 83, egy Trónőr démonnak a 24.-en 144 életereje van.

## Megvalósítási jegyzet

- A maszk már minden kasztnál a `SUBCLASSES` bejegyzéseiből kínál utat; két új bejegyzés kell `parent="varazslo"` értékkel, valamint a `SUBCLASS_TREES` és a hatások.
- Az alkasztpontok a szintből számolódnak, külön számláló nem kell.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
