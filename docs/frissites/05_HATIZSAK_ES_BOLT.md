# Hátizsák és bolt

| Fájl (`game/ui/`) | Tartalom |
|---|---|
| `inventory_panel.py` | felszerelés-panel: forgatható hős, hét hely, fogd és vidd (weather ág) |
| `item_grid.py` | görgethető, kategóriás lista (voxel ág) |

A kettő össze van építve: bal oldalon a hős és a helyek, jobb oldalon a lista. A lapozás és a régi szűrőgomb megszűnt.

- Kategóriák: fejlesztett, fegyver, dobófegyver, páncél, ital, tekercs, étel, egyéb.
- Kezelés: görgő, húzható sáv, `Tab`, `PageUp/PageDown`, `Home/End`, fel és le nyíl.
- A listából görgetés után is lehet tárgyat a helyére húzni.
- A bolt mindkét oldala ugyanilyen listát használ. A 0 aranyas áru alatt „Ingyen” áll.
- Javított hiba: egy görgőlépés eddig kettőnek számított (a listákban és a minitérképen is).
