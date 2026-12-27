# Modellek

Minden modell kódból épül, üreges, és csak a látható lapokat tartalmazza. Külső modellfájl nem kell hozzájuk.

| Fájl (`game/render3d/`) | Tartalom |
|---|---|
| `voxel_weapons_t1.py`, `voxel_weapons_t5.py`, `voxel_weapons_rest.py` | fegyverek |
| `armor_models.py` | 11 páncél, tárgyként és viselve |
| `hero_models.py` | a négy kaszt |
| `potion_models.py` | italok, főzetek, elixírek |
| `dojo_models.py` | edzőbábuk |

- **Fegyverek:** az ívelt pengék simák, az orgyilkos penge hullámos, a katana markolata fekete-fehér. A láncos buzogány, az ostor és a rúnapenge szándékosan a régi.
- **Hősök:** illeszkednek a páncélokhoz és a fegyverekhez. A varázsló nő. Az új pixeles portrék az `assets/portraits/` mappában vannak.
- **Italok:** 6 főzet és 8 elixír modellje is kész az alkimista üsthöz. Tárgyként még nem léteznek; egy `brew_…` vagy `elixir_…` kulcsú új tárgy magától megkapja a modelljét.

A modulok a `models.py` végén, `install(...)` hívással kapcsolódnak be. A sorrend számít: a páncélok a hősök előtt jönnek.
