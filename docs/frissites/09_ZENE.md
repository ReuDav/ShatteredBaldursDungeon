# Zene: remixek és a készítésük

## A játékban

- A remixek helye: `assets/audio/remix/<név>_<a|b>.ogg`. Ha a mappa hiányzik, minden a régi zenékkel szól.
- Nevek: `sewers`, `prison`, `caves`, `city` (törp város), `halls` (démoni csarnok), és mindháromféle hangulatban: sima, `_tense`, `_boss`.
- Mikor melyik szól:
  - **sima:** felfedezés,
  - **`_tense`:** a boss előtti szinten és a boss-szinten, amíg nem kezdődik el a harc,
  - **`_boss`:** amíg a boss életcsíkja látszik.
- A változatot a szint száma és a seed választja. Új változat hozzáadásához elég egy `_c.ogg` fájl.
- A remixeket a játék lemezről folyamatosan olvassa (`pygame.mixer.music`), nem tölti be egészben. Egy 6 perces szám betöltve kb. 65 MB memória lenne.
- Kiválasztott stílus: felfedezés **A** (Mélység), feszült **A** (Üldözés), boss **B** (Végítélet). Minden régióban ez a három szól.
- A többi változat a `tools/zene/tartalek/` mappában van. A játék nem játssza le, és az exe-be sem kerül bele. Bármelyik visszatehető az `assets/audio/remix/` mappába.
- A főmenü zenéje változatlan, a két menüremix is a tartalékban van.

## Remixelés videokártya nélkül

Kell hozzá Python, `numpy` és az `ffmpeg`. A `scipy` nem kötelező, de gyorsít.

```powershell
python tools/zene/remix.py --src "D:\zene\SPD OST Deluxe" --out zene_kimenet
```

A program lelassítja és mélyebbre hangolja a felvételt, ütemenként kiolvassa belőle az akkordokat, és ezekre új szólamokat játszik: vonósok, kórus, mély alaphang, hárfa, rézfúvók, háborús dobok. A hangszerek számítógéppel előállítottak. A darab végén túlnyúló hangok a darab elején szólnak tovább, ezért a hurok illesztése nem hallatszik.

| Kapcsoló | Mire jó |
|---|---|
| `--style ambient/tense/boss/menu` | hangulat; alapból a fájlnév dönti el |
| `--variant a` vagy `b` | csak az egyik változat |
| `--loop fajl.mp3` | kész zenét vág ütemre és hurokba |
| `--plan spd_terv.json` | a 15 szám és a menü terve az SPD nyílt forráskódjában lévő zenékhez |

## Remixelés mesterséges intelligenciával

Az **ACE-Step 1.5** ingyenes, MIT licencű, saját gépen fut. NVIDIA kártya ajánlott.

1. Töltsd le a windowsos csomagot: <https://github.com/ace-step/ACE-Step-1.5>
2. Indítsd el a `start_api_server.bat` fájlt.
3. Futtasd:

```powershell
python tools/zene/acestep.py --src "D:\zene\SPD OST Deluxe" --minta "D:\zene\Dwarf King remix.mp3" --out zene_ai
```

A `--minta` a hangzás mintája. Az `--erosseg 0.4` azt adja meg, mennyire maradjon meg az eredeti: 0.2 szabadabb, 0.6 hűbb. A kész számokat a program ütemre vágja és hurokba zárja. A jól sikerülteket nevezd át a fenti nevekre, és tedd a remix mappába.

## Jogok

A mellékelt remixek az SPD nyilvános, GPLv3 licencű forráskódjában lévő zenékből készültek. A játék nyilvános terjesztése előtt nézd meg ennek és az OST-nek a feltételeit.
