# Voxel modellek és díszletek

Az új modellek a régiek fölé kerülnek indításkor; a modellszerkesztőben mentett
módosítások (díszleteknél) továbbra is elsőbbséget kapnak.

| Fájl (`game/render3d/`) | Tartalom | Bekötés |
|---|---|---|
| `voxel_weapons_t1/t5/rest.py` | fegyverek (a láncos buzogány, az ostor és a rúnapenge a régi) | `models.py` vége |
| `armor_models.py` | 11 páncél, tárgyként és viselve | `models.py` vége |
| `hero_models.py` | 4 kaszt | `models.py` vége, a páncélok után |
| `potion_models.py` | italok; főzetek és elixírek modelljei az alkímiához | `models.py` vége |
| `scenery_kit.py` | építőkészlet: csak látható felületek, átfedés nélkül | - |
| `scenery_tiles.py` | padlók, falak, foltok, szőnyeg, folyadékok | `scenery.py` |
| `scenery_props.py` | ajtók, lépcsők, bútorok, díszek | `scenery.py` |
| `scenery_speed.py` | kevesebb kirajzolt lap, a bolt a statikus úton | `scenery.py` |
| `scenery.py` | a díszletek bekötése | `renderer3d.py` vége |

Visszavonás: a megfelelő `install` blokk törlése a `models.py`, illetve a
`renderer3d.py` végéről.

- Csempék lapszáma: padló 11-25, egyoldalas fal 24-36 (`MIN_FACES`).
- A csatorna trutyija már csak folt a köveken, és nem lassít
  (`SLUDGE_SPEED_FACTOR = 1.0`), de továbbra is rejti a hőst.
- A börtönben és a törp városban száradt vérfoltok vannak; csak látvány.

## Főzetek és elixírek

Csak modellek, tárgyak még nem tartoznak hozzájuk. Ha az alkímia elkészül, elég
az alábbi kulcsokkal felvenni őket a `CONSUMABLES` táblába; a kép magától jön.

- Főzetek: `brew_infernal`, `brew_blizzard`, `brew_shocking`, `brew_caustic`,
  `brew_aqua`, `brew_unstable`
- Elixírek: `elixir_honey`, `elixir_aqua`, `elixir_might`, `elixir_dragon`,
  `elixir_toxic`, `elixir_icy`, `elixir_arcane`, `elixir_feather`
