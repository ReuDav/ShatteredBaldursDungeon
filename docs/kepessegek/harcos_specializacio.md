# Harcos – specializációk a Tengu maszkja után

Tengu a 10. szinten elejti a maszkját. Használatakor a Harcos véglegesen választ két út közül: **Gladiátor** vagy **Kensai**.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal nyílik. A közös kasztfa: [Harcos skill tree](harcos_skill_tree.md). A tervtől való eltérések: [11_KASZTOK.md](../frissites/11_KASZTOK.md).

## Hogyan működik?

- A maszk **azonnal** megadja az út alaperejét, pont nélkül.
- A 12., 15., 18., 21., 24., 27. és 30. szint pontja az út négy képességére költhető. Ez **7 pont**, a teljes kiépítés 12 lenne, tehát választani kell.
- Bármelyik képesség nyitható elsőként, de mindegyikből legfeljebb +3 lehet.
- A kasztfa 22 pontja és minden megszerzett képessége megmarad. A lecserélt alapképesség helyére az új kerül.

## Összevetés

| | Gladiátor | Kensai |
| --- | --- | --- |
| Lényege | Sorozatos találatokból épít kombót, és azzal végez az ellenféllel. | Páncél nélkül küzd, és a fegyverében tökéletes. |
| Alaperő a maszktól | Kombók | Kai, Járatosság, Páncéltilalom |
| Képességek | Vérző lendület, Halálos védelem, Fejlett kombók, Aréna királya | Izzó penge, Kardszél, Áramló állás, Első csapás |

```mermaid
flowchart TD
  subgraph G0["Tengu maszkja"]
    direction LR
    N0_0["Végleges választás"]
  end
  G0 --> S0["Gladiátor"]
  S0 --> S0_0["Vérző lendület"]
  S0 --> S0_1["Halálos védelem"]
  S0 --> S0_2["Fejlett kombók"]
  S0 --> S0_3(["Aréna királya"])
  G0 --> S1["Kensai"]
  S1 --> S1_0["Izzó penge"]
  S1 --> S1_1(["Kardszél"])
  S1 --> S1_2["Áramló állás"]
  S1 --> S1_3["Első csapás"]
```

## Gladiátor

Sorozatos találatokból épít kombót, és azzal végez az ellenféllel.

### Alaperő – azonnal a maszktól

- **Kombók (már a játékban)** (Meglévő): Minden találat 1 kombópont, 7,5 mp ablakkal. 3 pontonként új kombó nyílik (1–7): Hasítás, Súlyos ütés (+4, 1,2 mp kábítás), Földre sújtás (+6, 2 mp kábítás), Hárítás (-3 AC 6 mp-ig), Lökéshullám (3 csempe), Zúzás (kritikus, +4), Kivégzés (kritikus, +12). A kombó használata nullázza a számlálót.

### Képességek

#### Vérző lendület

**Passzív** · SPD-ből átalakítva (*Cleave*) · várakozás / hatótáv: –

Ölés után hosszabb a kombó ablaka. Az SPD-ben 15 helyett 30/45/60 kör, itt a 7,5 mp ugyanilyen arányban nő.

| Fokozat | Hatás |
| --- | --- |
| +1 | 15 mp |
| +2 | 22,5 mp |
| +3 | 30 mp |

*Példa:* Két terem között sem vész el a kombó.

*Kód:* `gladiator.COMBO_TIMEOUT`, `_on_death`

#### Halálos védelem

**Passzív** · SPD-ből átalakítva (*Lethal Defense*) · várakozás / hatótáv: –

Kombóval ölve gyorsabban visszatér a Pajzslökés, és pajzspontot kap.

| Fokozat | Hatás |
| --- | --- |
| +1 | -50% várakozás, 5% max. HP pajzs |
| +2 | -75% várakozás, 10% max. HP pajzs |
| +3 | azonnal kész, 15% max. HP pajzs |

*Példa:* 280 max. HP: +3-on 42 pajzspont.

*Kód:* `perform_combo` vége

#### Fejlett kombók

**Passzív** · SPD-ből átalakítva (*Enhanced Combo*) · várakozás / hatótáv: –

Három kombó új tulajdonságot kap; a fokozatok összeadódnak.

| Fokozat | Hatás |
| --- | --- |
| +1 | a Súlyos ütés 3 csempét lök |
| +2 | a Hárítás -5 AC-t ad |
| +3 | Földre sújtás, Zúzás és Kivégzés előtt kombópont/3 csempét ugrik |

*Példa:* 21 pontnál a Kivégzés 7 csempéről indítható.

*Kód:* `gladiator.perform_combo`

#### Aréna királya

**Aktív** · Saját javaslat · várakozás / hatótáv: 60 / 55 / 50 mp

Rövid ideig minden találat 2 kombópontot ér.

| Fokozat | Hatás |
| --- | --- |
| +1 | 8 mp |
| +2 | 10 mp |
| +3 | 12 mp |

*Példa:* Karddal (0,95 mp/ütés) +3-on 12 ütés, legfeljebb 24 pont: a 7. kombó is nyitva.

*Kód:* `player.register_combo_hit`

### Korlátok

- A kombó közelharci; távolsági fegyverrel nem épül.
- Főellenfélnél a Kivégzés azonnali ölése csak 25% életerő alatt lép életbe.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Arénabajnok | Vérző lendület +2, Halálos védelem +1, Fejlett kombók +1, Aréna királya +3 |
| Végtelen kombó | Vérző lendület +3, Halálos védelem +2, Fejlett kombók +2 |

## Kensai

Páncél nélkül küzd, és a fegyverében tökéletes.

### Alaperő – azonnal a maszktól

- **Kai (már a játékban)** (Meglévő): 10 mp-ig minden közelharci találat a fegyver legnagyobb sebzését adja, 75 mp várakozással. Az Erőteljes csapás helyére kerül.
- **Járatosság (már a játékban)** (Meglévő): 2 pont a maszktól, majd 1–1 pont a 10., 15., 20., 25. és 30. szinten. Pontonként +5% pontosság és kritikus, az 5. pont +10%. Ez külön rendszer, nem a skill tree pontjaiból megy.
- **Páncéltilalom (már a játékban)** (Meglévő): Nem viselhet páncélt és sisakot.

### Képességek

#### Izzó penge

**Passzív** · Saját javaslat · várakozás / hatótáv: –

A Kai tovább tart és hamarabb visszatér.

| Fokozat | Hatás |
| --- | --- |
| +1 | 12 mp / 68 mp |
| +2 | 14 mp / 61 mp |
| +3 | 16 mp / 54 mp |

*Példa:* +3-on a Kai az idő 30%-ában aktív (alap: 13%).

*Kód:* `abilities.kai`

#### Kardszél

**Aktív** · Saját javaslat · várakozás / hatótáv: 14 / 12 / 10 mp

6 csempe hosszú vágáshullám; Kai alatt ez is a legnagyobb sebzést adja.

| Fokozat | Hatás |
| --- | --- |
| +1 | 80% fegyversebzés |
| +2 | 110% fegyversebzés |
| +3 | 140% fegyversebzés |

*Példa:* Katana (átlag 8): +3-on 11,2, Kai alatt 18,2.

*Kód:* `spawn_beam`

#### Áramló állás

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Pajzs nélkül, közelharci fegyverrel jobban kitér.

| Fokozat | Hatás |
| --- | --- |
| +1 | -1 AC, 5% teljes kitérés |
| +2 | -2 AC, 10% teljes kitérés |
| +3 | -3 AC, 15% teljes kitérés |

*Példa:* Részben pótolja a hiányzó páncélt.

*Kód:* `ac_breakdown`, `evade_multiplier`

#### Első csapás

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Minden ellenfélen az első találat erősebb.

| Fokozat | Hatás |
| --- | --- |
| +1 | +25% sebzés |
| +2 | +50% sebzés |
| +3 | +75% sebzés, biztos kritikus |

*Példa:* Nagykard (átlag 11): +2-n 16,5.

*Kód:* ellenfelenkénti jelző

### Korlátok

- Kevés a túlélést segítő képessége: a kasztfa Folyékony akaraterő és Utolsó bástya képessége erősen ajánlott.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Vörös penge | Izzó penge +3, Kardszél +1, Első csapás +3 |
| Pengetáncos | Izzó penge +2, Kardszél +2, Áramló állás +3 |

## Egyensúly mind a nyolc útra

Egy célpontra jutó, tartós sebzés másodpercenként. Ez **becslés, nem játékbeli mérés**.

| Út | 12. szint | 20. szint | 30. szint | Életerő (12 / 20 / 30) |
| --- | ---: | ---: | ---: | --- |
| **Gladiátor** | 19,4 | 25,7 | 34,2 | 142 / 210 / 294 |
| **Kensai** | 19,0 | 26,3 | 34,2 | 142 / 210 / 294 |
| Nekromanta | 13,9 | 23,1 | 32,6 | 98 / 150 / 214 |
| Warlock | 10,8 | 19,1 | 29,5 | 98 / 150 / 214 |
| Bérgyilkos | 16,5 | 24,7 | 35,7 | 104 / 156 / 220 |
| Szabadfutó | 18,2 | 29,7 | 45,0 | 104 / 156 / 220 |
| Vadőr | 12,9 | 20,9 | 32,4 | 120 / 180 / 256 |
| Mesterlövész | 14,9 | 24,7 | 39,1 | 120 / 180 / 256 |

**Feltevések:** +2 / +5 / +8-as fegyver (Katana, Tőrkés, Összetett hosszúíj, Szikra-pálca), +1 / +2 / +3 Erő-módosító, 6 / 4 / 2-es ellenfél-AC, a kasztfa sebző képességei a megfelelő szinten kiépítve. A támadások közti idő a fegyver várakozása.

**Ami nincs benne:** több célpont, kábítás, gyógyulás, mozgás közben kihagyott támadás, valamint a Bérgyilkos azonnali kivégzése. Összehasonlításul egy szikla-gólemnek a 12. szinten 83, egy Trónőr démonnak a 24.-en 144 életereje van.

## Megvalósítási jegyzet

- A választóablak és az átváltás megvan: `Game._use_tengu_mask` és `Player.become_subclass`.
- Az alkasztpontok a szintből számolódnak, külön számláló nem kell.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
