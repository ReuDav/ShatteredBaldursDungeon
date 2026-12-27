# Díszlet és sebesség

| Fájl (`game/render3d/`) | Tartalom |
|---|---|
| `scenery_kit.py` | építőkészlet: átfedés nélküli, csak látható felületek |
| `scenery_tiles.py` | padlók, falak, foltok, szőnyeg, folyadékok |
| `scenery_props.py` | ajtók, lépcsők, bútorok, díszek |
| `scenery_speed.py` | a bolt a statikus rajzolásban, takart lapok kihagyása, alapozó réteg a kövek közé |
| `scenery.py` | bekötés a `renderer3d.py` végén |

- Minden zóna falai és padlói Shattered Pixel Dungeon stílusúak.
- A csatornában öt foltos padló van. Az iszap nem lassít (`SLUDGE_SPEED_FACTOR = 1.0`).
- A börtönben és a törp városban száradt vérfoltok vannak.
- A távoli és a már elhagyott termek a weather ág egyszerűsített, sötétített rajzát kapják. A díszlet ehhez alkalmazkodik.

## Mért képidők

Egy processzormagon, pygame-helyettesítővel, 1280×720-ban, forgó kamerával. Csak egymáshoz viszonyítva érvényesek, a valódi FPS-t a játékos gépén kell megmérni.

| Szint | weather ág | egyesítve |
|---|---|---|
| 1 | 27,3 ms | 23,6 ms |
| 7 | 51,9 ms | 49,3 ms |
| 12 | 22,8 ms | 22,7 ms |
| 17 | 20,7 ms | 20,9 ms |
| 22 | 45,5 ms | 40,0 ms |

Álló kameránál a különbség −1,4 és +2,3 ms között volt, tehát ott az egyesített változat néhol kicsit lassabb.
