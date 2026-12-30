# Kasztok: képességfák és a Tengu maszkja utáni utak

Ág: `feature/kaszt-kepessegfak`. A 1.4.0-s `main`-ből és a `feature/tengu-yog-reaktor` ágból épül, mindkettő tartalma benne van.

Eddig csak a Zsiványnak volt kész fája. Most mind a négy kasztnak van, és mind a nyolc maszkos út választható.

| Kaszt | Utak a maszk után | Részletes leírás |
|---|---|---|
| Harcos | Gladiátor, Kensai | [fa](../kepessegek/harcos_skill_tree.md), [utak](../kepessegek/harcos_specializacio.md) |
| Varázsló | **Nekromanta, Warlock** (új) | [fa](../kepessegek/varazslo_skill_tree.md), [utak](../kepessegek/varazslo_specializacio.md) |
| Kóborló | **Vadőr, Mesterlövész** (új) | [fa](../kepessegek/koborlo_skill_tree.md), [utak](../kepessegek/koborlo_specializacio.md) |
| Zsivány | Bérgyilkos, Szabadfutó | [fa](../kepessegek/zsivany_skill_tree.md), [utak](../kepessegek/zsivany_specializacio.md) |

A fa a `K` gombbal nyílik. A pontok a szintből számolódnak (22 kasztpont, 7 útpont), ezért **régi mentésben is azonnal megvannak**. A korábban félretett Tengu maszkja használható.

## Fájlok

| Fájl | Szerep |
|---|---|
| `game/data/talents.py` | mind a 96 képesség neve, fokozatai, szövege |
| `game/data/abilities.py`, `classes.py` | az új aktív képességek és a négy új út |
| `game/core/class_talents.py` | az új szabályok; a `game/core/talents.py` hívja |
| `game/core/talent_state.py` | a hős pillanatnyi állapota (`player.t`), nem mentődik |
| `game/render3d/talent_fx.py` | effektek |
| `game/ui/class_icons.py` | ikonok |
| `game/ui/living_portrait.py` | páncéltörés, kéreg, lélekjel, rontás és mesterlövészjel az arcképen |
| `tests/test_class_talents.py` | 80 teszt |

## Eltérések a tervtől

- **Csontrobbanás:** a csontváz legnagyobb életerejéből számol.
- **Egyenletes légzés:** a lövedékek érintésre mindig találnak, ezért a találati bónusz szélesebb lövést jelent.
- **Rögtönzött dobás:** a legolcsóbb felszerelést vagy ételt dobja, ha nincs, akkor követ.
- **Csontvázak és szolgák:** a lépcsőn követnek, de a mentésbe nem kerülnek bele, mint a többi szövetséges sem.
- **Lélekszívó:** a szövetségesek találata is számít.
- **Harmatpajzs:** teli életerőnél is ad pajzsot, és a fiolát is tölti.
- **Mesterlövész:** varázspálcát nem használhat. A különleges lövés a Célzott lövés második lenyomása, amíg a jel tart.

## Mi lett kipróbálva

Mind a nyolc út öt szinten, véletlen harcokkal, mentéssel és visszatöltéssel. A Harcos, a Varázsló és a Kóborló 1.4.0-ban készült, 13. szintű mentésből indult, maszkkal a hátizsákban. Három csontváz a helyettesítőben kb. 6 ms-mal lassítja a képkockát (37-ről 43 ms).

Valódi pygame-mel, ablakkal és hanggal még nem futott. Az egyensúlyt sem játszotta végig senki.
