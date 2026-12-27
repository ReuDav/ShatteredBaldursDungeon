# Mi maradt az ütközéseknél

| Fájl | Döntés |
|---|---|
| `game/core/combat_engine.py` | a weather ág szabályai, hozzá a voxel ág látványhívásai |
| `game/render3d/renderer3d.py` | a weather ág gyorsított rajzolása; a támadó szörny ebbe kapja a mozgó csontvázat |
| `renderer3d._draw_thrown_weapon` | az eldobott fegyver a saját modelljével repül, nem gömbként |
| `game/render3d/scenery_speed.py` | a saját vetítés törölve, mert a weather ágé tartalmazza; az alapozó réteg átült az ő rendszerébe |
| `game/game.py` | mindkét oldal kezelése: minitérkép, fogd és vidd, görgethető listák |
| `game/ui/hud.py`, `inventory_panel.py` | a weather ág panelje, benne a voxel ág listája |
| `game/ui/main_menu.py` | a weather ág elrendezése és beállításai, a voxel ág hátterével |
| `helper/build_exe.py` | a weather ág céljai (`SBD_Dojo`, `spawn_audit`) |
| `helper/dojo_main.py`, `tests/test_dojo.py` | a weather ág változata, új tesztekkel |
| `main.py` | a `--dojo` az eredeti dojót indítja |

Törölt fájl: `game/ui/dojo.py`.

## Ellenőrzés

- 1014 teszt futott, pygame-helyettesítővel. 31 bukik, ugyanaz a 31, mint az összeolvasztás előtti weather ágon. Ezek többnyire a helyettesítő hiányai vagy a Gitben nem lévő `extracted_bg1_ee_gfx/` miatt buknak; a valódi pygame-mel újra meg kell nézni őket.
- A tesztek közül azokat írtuk át, amelyek a szándékosan megváltozott működést ellenőrizték: a hátizsák szűrőgombja, a gömbként repülő dobófegyver, a menü időjárás-jelenete.
- Mind a 63 fegyver átment a fegyverillesztés-vizsgálaton.
- Valódi pygame, ablak és Windows alatt még nem futott.
