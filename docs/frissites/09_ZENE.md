# Zene: az SPD zenéinek sötét remixei

> **Állapot:** a számok egyenként készülnek. Kész: Törp Király (`city_boss_a.ogg`, 5 perc, `tools/zene/torp_kiraly.py`). A többi helyen a régi zónazene szól. Az alábbi `remixek.py` első eredményei nem váltak be.

16 remix a Shattered Pixel Dungeon zenéiből (szerző: Lumine Thomas Haaristo). A főcímdal kimaradt, a főmenü zenéje változatlan.

## Hogyan készültek

1. A `lejegyzo.py` leírja az eredeti dallamát, basszusát és akkordjait.
2. A `remixek.py` ezt új hangszerelésben játssza el: tompított csellók, lant, hárfa, mély furulya, harsona és kürt, elöl keretdobokkal, kongával és nagydobbal.
3. Az eredeti felvételekből semmi nem szól a remixekben. A tempó lassabb, a hangnem mélyebb, a dallam csak a bevezető után, mély fekvésben lép be.

## A játékban

- Hely: `assets/audio/zene/<név>_a.ogg`. A nevek: `sewers`, `prison`, `caves`, `city`, `halls`, utánuk semmi, `_tense` vagy `_boss`. A győzelem zenéje a `finale_a.ogg`.
- Változat hozzáadásához elég egy `_b.ogg` fájl.
- **Felfedezés:** rendes szinteken. **Feszült:** a boss előtti szinten és a boss-szinten a harc kezdetéig. **Boss:** amíg a boss életcsíkja látszik.
- A játék lemezről olvassa a zenét, nem tölti be egészben a memóriába.
- Ha a `zene` mappa hiányzik, a régi zónazenék szólnak.

## Újrakészítés

Kell hozzá Python, `numpy`, `scipy`, `ffmpeg`, és két közkincs (CC0) hangmintakönyvtár:

```powershell
mkdir hangok; cd hangok
git clone https://github.com/sgossner/VSCO-2-CE vsco
git clone https://github.com/sgossner/VCSL vcsl
cd ..
git clone https://github.com/00-Evan/shattered-pixel-dungeon spd
python tools/zene/remixek.py --zene spd/core/src/main/assets/music --hangok hangok --out zene_kimenet
```

Egy szám hangulata a `PLANS` táblában állítható: `pace` a tempó, `up` a hangnem félhangban, `groove` a dobminta, `voice` a dallam két hangszere. A dobminták a `QUIET`, `DRIVE` és `WAR` táblában vannak.

## Jogok

A remixek feldolgozások: az eredeti szerzemények az SPD részei, amely GPLv3 licencű. Nyilvános kiadásnál tüntesd fel a szerzőt, és tartsd be a GPLv3 feltételeit, vagy kérj engedélyt a szerzőtől.
