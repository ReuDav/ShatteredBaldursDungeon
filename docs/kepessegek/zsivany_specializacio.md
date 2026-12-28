# Zsivány – specializációk a Tengu maszkja után

Tengu a 10. szinten elejti a maszkját. Használatakor a Zsivány véglegesen választ két út közül: **Bérgyilkos** vagy **Szabadfutó**.

> **Állapot:** **kész, a játékban működik.** A képességfa a `K` gombbal nyílik. A közös kasztfa: [Zsivány skill tree](zsivany_skill_tree.md).

## Hogyan működik?

- A maszk **azonnal** megadja az út alaperejét, pont nélkül.
- A 12., 15., 18., 21., 24., 27. és 30. szint pontja az út négy képességére költhető. Ez **7 pont**, a teljes kiépítés 12 lenne, tehát választani kell.
- Bármelyik képesség nyitható elsőként, de mindegyikből legfeljebb +3 lehet.
- A kasztfa 22 pontja és minden megszerzett képessége megmarad. A lecserélt alapképesség helyére az új kerül.

## Összevetés

| | Bérgyilkos | Szabadfutó |
| --- | --- | --- |
| Lényege | Láthatatlanul készül fel egyetlen, halálos csapásra. | Megállíthatatlan: ami másokat lelassít, rajta nem fog. |
| Alaperő a maszktól | Árnyékköpeny, Felkészülés, Kivégzés, Árnyékvillanás | Szabad lélek, Lendület, Szabadfutás |
| Képességek | Fokozott halálosság, A gyilkos karja, Fejvadász, Nyomtalanul | Fürge páncél, Lövedéklendület, Gyors lopakodás, Átsuhanás |

```mermaid
flowchart TD
  subgraph G0["Tengu maszkja"]
    direction LR
    N0_0["Végleges választás"]
  end
  G0 --> S0["Bérgyilkos"]
  S0 --> S0_0["Fokozott halálosság"]
  S0 --> S0_1["A gyilkos karja"]
  S0 --> S0_2["Fejvadász"]
  S0 --> S0_3["Nyomtalanul"]
  G0 --> S1["Szabadfutó"]
  S1 --> S1_0["Fürge páncél"]
  S1 --> S1_1["Lövedéklendület"]
  S1 --> S1_2["Gyors lopakodás"]
  S1 --> S1_3(["Átsuhanás"])
```

## Bérgyilkos

Láthatatlanul készül fel egyetlen, halálos csapásra.

### Alaperő – azonnal a maszktól

- **Árnyékköpeny** (Saját javaslat): Aktív, a Füstbomba helyére kerül. Legfeljebb 10 mp láthatatlanság, támadásra megszakad. Várakozás 30 mp a láthatatlanság végétől.
- **Felkészülés** (SPD): Láthatatlanul 1 / 3 / 5 / 9 mp után 1–4. fokra ér. A következő csapás +10 / 20 / 35 / 50% sebzésű, 3. fokon 2, 4. fokon 3 dobásból a legjobbat veszi. A felkészült csapás mindig talál.
- **Kivégzés** (SPD): A felkészült csapás azonnal megöli a 3 / 10 / 20 / 50% életerő alatti ellenfelet. Főellenfélnél ezek ötöde: 0,6 / 2 / 4 / 10%.
- **Árnyékvillanás** (SPD): A csapás előtt 1 / 2 / 3 / 4 csempéről a célpont mellé villan.

### Képességek

#### Fokozott halálosság

**Passzív** · SPD (*Enhanced Lethality*) · várakozás / hatótáv: –

Magasabb a kivégzési küszöb fokonként.

| Fokozat | Hatás |
| --- | --- |
| +1 | 4 / 13 / 27 / 67% |
| +2 | 5 / 17 / 33 / 83% |
| +3 | 6 / 20 / 40 / 100% |

*Példa:* +3-on 9 mp felkészülés után minden közönséges ellenfél egy csapás.

*Kód:* kivégzés az `apply_damage` előtt

#### A gyilkos karja

**Passzív** · SPD (*Assassin's Reach*) · várakozás / hatótáv: –

Messzebbről villan a célponthoz.

| Fokozat | Hatás |
| --- | --- |
| +1 | 1 / 3 / 4 / 6 csempe |
| +2 | 2 / 4 / 6 / 8 csempe |
| +3 | 2 / 5 / 7 / 10 csempe |

*Példa:* +3-on a terem túlsó végéből.

*Kód:* `shadow_step` mozgatás

#### Fejvadász

**Passzív** · SPD (*Bounty Hunter*) · várakozás / hatótáv: –

A felkészült csapással megölt ellenfél zsákmányesélye nő.

| Fokozat | Hatás |
| --- | --- |
| +1 | +2 / 4 / 8 / 16% |
| +2 | +4 / 8 / 16 / 32% |
| +3 | +6 / 12 / 24 / 48% |

*Példa:* Az alap 16% +3-on, 4. fokon 64%.

*Kód:* `roller.chance(0.16)`

#### Nyomtalanul

**Passzív** · Saját javaslat · várakozás / hatótáv: –

Felkészült csapással ölve rövidül az Árnyékköpeny várakozása.

| Fokozat | Hatás |
| --- | --- |
| +1 | -30% várakozás |
| +2 | -50% várakozás |
| +3 | -70% várakozás |

*Példa:* 30 mp helyett +3-on 9 mp.

*Kód:* `player.cooldowns`

### Korlátok

- A tárgy- és tekercsadta láthatatlanság is tölti a felkészülést.
- Főellenfél láthatatlanul is támad, ezért ellenük a 4. fokot nehéz elérni.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Kivégző | Fokozott halálosság +3, A gyilkos karja +2, Nyomtalanul +2 |
| Fejvadász | Fokozott halálosság +2, A gyilkos karja +1, Fejvadász +3, Nyomtalanul +1 |

## Szabadfutó

Megállíthatatlan: ami másokat lelassít, rajta nem fog.

### Alaperő – azonnal a maszktól

- **Szabad lélek** (Saját javaslat): Passzív. **Semmi nem gyökerezteti le és nem lassítja:** hatástalan rá a Lassulás, a Legyökerezve, a Sántulás, a háló, a mocsár és a jég lassítása. A kábulás, a teljes fagyás és a bénítás továbbra is hat rá.
- **Lendület** (SPD): Mozgás közben másodpercenként 1 lendület, legfeljebb 10. Állva gyorsan fogy (mp-enként kétharmadára).
- **Szabadfutás** (SPD-ből átalakítva): Aktív, az Árnyéklépés helyére kerül. A lendületet elkölti: pontonként 2 mp-ig 2x sebesség és szint/2 százalékpont teljes kitérés. Utána 10 + 4 × elköltött lendület mp várakozás (10 lendületnél 20 mp futás, 50 mp várakozás).

### Képességek

#### Fürge páncél

**Passzív** · SPD-ből átalakítva (*Evasive Armor*) · várakozás / hatótáv: –

Szabadfutás közben a páncél követelménye feletti Erő-pontonként nő a kitérés.

| Fokozat | Hatás |
| --- | --- |
| +1 | +1 százalékpont/pont |
| +2 | +2 százalékpont/pont |
| +3 | +3 százalékpont/pont |

*Példa:* 16 STR, láncing (12): +3-on +12 százalékpont. Az összes kitérés plafonja 60%.

*Kód:* `evade_multiplier`

#### Lövedéklendület

**Passzív** · SPD-ből átalakítva (*Projectile Momentum*) · várakozás / hatótáv: –

Szabadfutás közben erősebbek a dobófegyverek. Az SPD +50/100/150% pontosságot ad; itt a lövedék mindig talál, amihez hozzáér, ezért a találati köre nő ugyanennyivel.

| Fokozat | Hatás |
| --- | --- |
| +1 | +15% sebzés, 1,5x találati kör |
| +2 | +30% sebzés, 2x találati kör |
| +3 | +45% sebzés, 2,5x találati kör |

*Példa:* Kunai (átlag 5,5): +3-on 8,0.

*Kód:* `throw_weapon`

#### Gyors lopakodás

**Passzív** · SPD (*Speedy Stealth*) · várakozás / hatótáv: –

Láthatatlanul jobban gyűlik és nem fogy a lendület; a fokozatok összeadódnak.

| Fokozat | Hatás |
| --- | --- |
| +1 | másodpercenként 2 lendület |
| +2 | a szabadfutás ideje nem telik |
| +3 | láthatatlanul mindig 2x sebesség |

*Példa:* A Beírt lopakodás 5 mp-e +1-en 10 lendület.

*Kód:* `speed_multiplier`

#### Átsuhanás

**Aktív** · Saját javaslat · várakozás / hatótáv: 12 / 10 / 8 mp

Egyenesen átfut az ellenfeleken, és mindegyiket megvágja.

| Fokozat | Hatás |
| --- | --- |
| +1 | 3 csempe, 60% fegyversebzés |
| +2 | 4 csempe, 80% fegyversebzés |
| +3 | 5 csempe, 100% fegyversebzés |

*Példa:* Négy ellenfélen +3-on négy teljes csapás.

*Kód:* `kind="dash"` + vonalsebzés

### Korlátok

- Kevés az életereje, és a szabadfutás után akár 50 mp-ig a megszokott sebességével kell boldogulnia.
- A 2x sebesség és a futás (1,65x) nem szorzódik össze: a nagyobb számít.

### Ajánlott elosztások (7 pont)

| Név | Pontok |
| --- | --- |
| Szélvész | Fürge páncél +3, Gyors lopakodás +1, Átsuhanás +3 |
| Pengehajító | Fürge páncél +1, Lövedéklendület +3, Gyors lopakodás +2, Átsuhanás +1 |

## Egyensúly mind a nyolc útra

Egy célpontra jutó, tartós sebzés másodpercenként. Ez **becslés, nem játékbeli mérés**.

| Út | 12. szint | 20. szint | 30. szint | Életerő (12 / 20 / 30) |
| --- | ---: | ---: | ---: | --- |
| Gladiátor | 19,4 | 25,7 | 34,2 | 142 / 210 / 294 |
| Kensai | 19,0 | 26,3 | 34,2 | 142 / 210 / 294 |
| Nekromanta | 13,9 | 23,1 | 32,6 | 98 / 150 / 214 |
| Warlock | 10,8 | 19,1 | 29,5 | 98 / 150 / 214 |
| **Bérgyilkos** | 16,5 | 24,7 | 35,7 | 104 / 156 / 220 |
| **Szabadfutó** | 18,2 | 29,7 | 45,0 | 104 / 156 / 220 |
| Vadőr | 12,9 | 20,9 | 32,4 | 120 / 180 / 256 |
| Mesterlövész | 14,9 | 24,7 | 39,1 | 120 / 180 / 256 |

**Feltevések:** +2 / +5 / +8-as fegyver (Katana, Tőrkés, Összetett hosszúíj, Szikra-pálca), +1 / +2 / +3 Erő-módosító, 6 / 4 / 2-es ellenfél-AC, a kasztfa sebző képességei a megfelelő szinten kiépítve. A támadások közti idő a fegyver várakozása.

**Ami nincs benne:** több célpont, kábítás, gyógyulás, mozgás közben kihagyott támadás, valamint a Bérgyilkos azonnali kivégzése. Összehasonlításul egy szikla-gólemnek a 12. szinten 83, egy Trónőr démonnak a 24.-en 144 életereje van.

**Figyelem:** a Szabadfutó azért emelkedik ki, mert a leggyorsabb fegyver minden fejlesztési pontból a legtöbbet nyeri. Ez a mostani játékban is így van, a képességektől függetlenül. Javaslat: a 0,7 mp-nél gyorsabb fegyverek a fejlesztési bónusznak csak a felét kapják a sebzéshez.

## Megvalósítási jegyzet

- Adatok: `SUBCLASSES` és `SUBCLASS_TREES`; hatások: `game/core/talents.py`.
- Az alkasztpontok a szintből számolódnak, külön számláló nem kell.

## Források

- Shattered Pixel Dungeon 3.3.8 eredeti forráskódja: `actors.properties` (képességleírások) és a kapcsolódó Java-fájlok.
- [Pixel Dungeon Wiki – Heroes](https://pixeldungeon.fandom.com/wiki/Heroes). Ez a régi Pixel Dungeon hőseit írja le, ezért csak összevetésre szolgált; a számok a forráskódból valók.
- A saját játék: `game/data/classes.py`, `game/data/abilities.py`, `game/data/items.py`, `game/core/status.py`.
