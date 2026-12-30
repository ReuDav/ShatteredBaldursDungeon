# Feladat: kasztok képességfáinak átvétele

Te a **ShatteredBaldursDungeon** (Python 3 + pygame, saját szoftveres 3D megjelenítő) kódolóügynöke vagy. Repó: `ReuDav/ShatteredBaldursDungeon`. Magyarul válaszolj. A gép Windows.

Az új munka a **`feature/kaszt-kepessegfak`** ágon van, és az 1.5.0-s `main`-re (2b636d4) épül. Kód, tesztek és leírás is van benne.

Újdonság: a Harcos, a Varázsló és a Kóborló képességfája, a Gladiátor és a Kensai négy-négy új képessége, valamint négy új út a Tengu maszkja után: **Nekromanta, Warlock, Vadőr, Mesterlövész**. Eddig csak a Zsivány fája volt kész.

A dolgod: az ágat ellenőrizni a valódi pygame-mel, a hibákat kijavítani, PR-t nyitni és minden exe-t újraépíteni.

## 0. Szabályok

- A `main` ágat ne módosítsd, és ne pusholj rá.
- Ne használj `git push --force`-ot, `git reset --hard`-ot vagy `git clean`-t.
- Ütközésnél egész fájlra ne használj `--ours` vagy `--theirs` kapcsolót.
- A mentések formátuma ne változzon.
- Tesztet ne törölj és ne lazíts csak azért, hogy átmenjen.
- A leírt részeket ne írd meg újra. Az `extracted_bg1_ee_gfx/` mappát ne töröld és ne commitold.

## 1. Átvétel

```powershell
git status
git fetch origin
git switch feature/kaszt-kepessegfak
```

Ha a gépen van nem commitolt munka, előbb commitold a **saját** ágára. Ha a saját ágadon olyan commit van, ami nincs a `main`-ben, olvaszd be ebbe az ágba.

Olvasd el: `docs/frissites/11_KASZTOK.md` és a `docs/kepessegek/` leírásait.

## 2. Minden a helyén van?

| Újdonság | Fájlok | Hol van bekötve |
|---|---|---|
| Képességfák | `game/data/talents.py`, `game/core/class_talents.py`, `game/core/talent_state.py` | `game/core/talents.py` hívja, `combat_engine`, `player.t` |
| Új utak a maszk után | `game/data/classes.py`, `game/data/abilities.py` | `player.become_subclass`, `game._use_tengu_mask` |
| Képességek effektjei és ikonjai | `game/render3d/talent_fx.py`, `game/ui/class_icons.py` | `ability_fx.py`, `talent_icons.py` |
| Új állapotok az arcképen | `game/ui/living_portrait.py` | `DRAWN`, `GOOD` |
| Szabályok tesztjei | `tests/test_class_talents.py` | 80 teszt |

## 3. Ellenőrzés valódi pygame-mel

Ez a munka egy pygame-helyettesítővel lett kipróbálva, ablak és hangkártya nélkül. Ez a lépés ezért kötelező.

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m unittest discover -s tests -t .
python main.py --smoke-test
python main.py --dojo --smoke-test
python main.py --new-floor-viewer --smoke-test
```

Ha egy teszt elbukik, futtasd a `main` ágon is (`git worktree add ../sbd-alap origin/main`). Ami ott is bukik, azt jelentsd. Ami csak itt bukik, annak az okát javítsd.

Kézzel nézd meg, és írd le, mit láttál:

1. **Régi mentés:** a felhasználó varázslós mentésének **másolatát** töltsd be. A `K` ablakban legyenek elkölthető pontok, és a Tengu maszkja működjön. Próbáld ki a Nekromantát és a Warlockot is.
2. **Többi kaszt:** új játékban a Harcos, a Kóborló és a Zsivány fája, és mind a nyolc út.
3. **Képességek:** minden aktív képességnek legyen látható effektje, ikonja és várakozási ideje.
4. **Csontvázak:** kövessék a hőst a lépcsőn, és ne akadjanak el ajtóban.
5. **Mentés és betöltés** után a fokozatok és az út maradjanak meg.
6. **Egyensúly:** játssz egy-egy harcot a 12., a 18. és a 24. szinten. Ha valami feltűnően erős vagy gyenge, azt írd le, de az értékeket ne írd át kérdés nélkül.
7. **FPS és memória** a 3., a 12. és a 24. szinten, három csontvázzal és nélkülük, a `../sbd-alap` mappával összevetve. Mindkét számot add meg.

## 4. Feltöltés

```powershell
git push origin feature/kaszt-kepessegfak
```

Exe, `build/`, `dist/` és napló ne kerüljön bele. Nyiss pull requestet a `main` felé, de **ne olvaszd be**, azt én döntöm el.

## 5. Minden exe újraépítése

Csak akkor kezdd el, ha a 3. pont rendben van. Előtte zárd be a futó példányokat.

```powershell
python helper/build_exe.py --check
python helper/build_exe.py --build                # a közös program: játék és minden eszköz
python helper/build_exe.py --build --target all   # a külön exe-k is
```

| Cél | Exe |
|---|---|
| `game` | `ShatteredBaldursDungeon` |
| `floor` | `ShatteredFloorViewer` |
| `new_floor` | `ShatteredNewFloorViewer` |
| `item` | `ShatteredItemViewer` |
| `entity` | `ShatteredEntityViewer` |
| `icon` | `icon_viewer` |
| `weapon_fit` | `weapon_fit_harness` |
| `editor` | `ShatteredModelEditor` |
| `spawn_audit` | `SBD_SpawnAudit` |
| `dojo` | `SBD_Dojo` |

- Ha a gépen más, itt nem szereplő exe is van, azt is építsd újra, és vedd fel a `BUILD_TARGETS` közé.
- Ellenőrizd mindegyik módosítási idejét, és indítsd el mindet egyszer.
- A játékban és a dojóban nézd meg az új betűket. Ha rendszerbetű látszik, az `assets/fonts` nem került a csomagba.
- Hiba esetén a `build.log` és az `error.log` alapján javíts, majd építsd újra az adott célt.

## 6. Zárójelentés

Írd le röviden: a feltöltött commit és a PR linkje, hány teszt futott és melyik bukott, az FPS-ek előtte és utána, az elkészült exe-k, mit javítottál, és mi maradt nyitva.
