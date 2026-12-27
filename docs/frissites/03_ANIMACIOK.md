# Támadási animációk

Minden csak látvány. A találat, a sebzés és az időzítés szabályai a `combat_engine.py`-ban változatlanok; az ütés a sebzés pillanatában ér célba.

| Fájl (`game/render3d/`) | Tartalom |
|---|---|
| `hero_anim.py` | mozdulat minden képességhez, a 7 gladiátor-kombóhoz és a dobáshoz; váltakozó ütéssorozatok |
| `enemy_anim.py` | `RIGS`: minden ellenfél harcmodora |
| `ability_fx.py` | suhintási csík, padlórepedés, jégtüskék, villám, füst, csapda, becsapódás |
| `weapon_pose.py` | fegyverfogás és ütés családonként |

- Az ellenfelek a meglévő modelljük részeit mozgatják, új modell nem töltődik be.
- Új ellenfélhez kell egy sor a `RIGS` táblába. A `tests/test_attack_animations.py` szól, ha hiányzik.
- Effekt kérése: `engine.add_fx(fajta, x, y, élettartam, szín, wait=késleltetés)`.
- A támadó szörny akkor is a célja felé fejezi be az ütést, ha közben ellép (`Entity.attack_facing`).
- A sebesült ellenfél egy pillanatra hátrahőköl (`hurt_time`).
- Kikapcsolt képesség-visszatöltésnél az azonnali varázslat is kap mozdulatot.

## Dobófegyverek

Nincs többé gömb: a fegyver saját modellje repül, heggyel előre, laposan pörögve vagy bukfencezve (`weapon_pose.flight_style`). A dobott fegyverek tartóssága a weather ág szabályai szerint működik.
