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

## Holding, striking and throwing

* `weapon_pose.one_handed_hold` lists every one-handed family as key poses
  (carried, wind-up, strike) in body space; `renderer3d.one_handed_weapon_pose`
  turns them into arm and weapon rotations. The weapon is always emitted at the
  palm. `helper/weapon_fit_harness.py` uses the same function.
* `weapon_pose.weapon_twist` turns the edge forward.
* `weapon_pose.flight_style` decides how a thrown weapon flies: tip first,
  spinning flat, or end over end.

## Start menu and fonts

* `game/ui/menu_backdrop.py` paints the scene behind the menu from the
  computer's clock: hour, season, holiday and a two-hour weather spell.
  `MenuBackdrop(clock=..., weather="rain")` shows any other moment.
* `assets/fonts` holds Uncial Antiqua (headings) and Jersey 10/15/20 (all other
  text), both under the SIL Open Font License. The `-SBD` files are Jersey with
  a few arrows and signs added; `game/ui/theme.py` picks face and size.

## Lists and the dojo

* `game/ui/item_grid.py` is the scrolling, categorised list of the backpack and
  of both halves of the shop counter. It owns tabs, scroll bar and hit boxes.
* `game/ui/dojo.py` is the training hall; `game/render3d/dojo_models.py` holds
  its dummies. Build target: `dojo` (`ShatteredDojo`).


## Attack animations

All of this is display only: hits, damage and timing still come from
`combat_engine.py`. A blow visibly lands at the end of its windup.

- `game/render3d/hero_anim.py`: one `Move` per ability, gladiator combo and
  throw, plus alternating series for ordinary blows (`MOVES`, `_SERIES`).
- `game/render3d/enemy_anim.py`: `RIGS` gives every enemy sprite a fighting
  style. The mesh is split into its connected pieces once, and the pieces
  become limbs; no extra models are loaded. A new enemy sprite needs a line here
  (`tests/test_attack_animations.py` checks it).
- `game/render3d/ability_fx.py`: effects announced with `engine.add_fx(kind,
  x, y, life, color, wait=...)`. Solid pieces (cracks, ice, trap jaws) are
  depth sorted among the creatures through `add_faces`.
- `Entity.attack_facing` keeps a running blow aimed when the monster walks off.
