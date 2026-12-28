# Zene: a játék saját zenéje

A 15 darab **eredeti szerzemény**. Egyik sem használ felvételt, dallamot vagy feldolgozást más játék zenéjéből. A kotta a `tools/zene/darabok.py` fájlban van, kézzel írva: akkordok, dallamok, pengetések, dobok, felépítés.

## A darabok

| Régió | Felfedezés | Feszült | Boss |
|---|---|---|---|
| Csatorna (d dór) | Zöld víz a boltív alatt | Valami mozog a vízben | A Nyálka ébredése |
| Börtön (e-moll) | Rozsda és imádság | Lánccsörgés | Az árnyék pengéje |
| Barlang (a-moll, 6/8) | Kristályok éneke | Léptek a sötétben | A gép szíve |
| Törp város (g-moll) | Üres trónok csarnoka | Gépek a falban | A Törp Király utolsó udvara |
| Démoni csarnok (c-moll) | Hamu hull a trónra | A falak suttognak | Ezer szem az örvényben |

Minden régiónak saját dallama van. A felfedező zene elénekli, a feszült darabokra töri, a boss-zene rézfúvókkal szólaltatja meg.

## A játékban

- Hely: `assets/audio/zene/<név>_a.ogg`. A nevek: `sewers`, `prison`, `caves`, `city`, `halls`, utánuk semmi, `_tense` vagy `_boss`.
- Változat hozzáadásához elég egy `_b.ogg` fájl, a játék a szint és a seed alapján választ.
- **Felfedezés:** rendes szinteken. **Feszült:** a boss előtti szinten és a boss-szinten a harc kezdetéig. **Boss:** amíg a boss életcsíkja látszik.
- A játék lemezről olvassa a zenét, nem tölti be egészben a memóriába.
- Ha a `zene` mappa hiányzik, a régi zónazenék szólnak. A főmenü zenéje változatlan.

## Hangszerek

Valódi, felvett hangszerek két közkincs (CC0) könyvtárból:

```powershell
mkdir hangok; cd hangok
git clone https://github.com/sgossner/VSCO-2-CE vsco
git clone https://github.com/sgossner/VCSL vcsl
```

Lantregiszteres csembaló, strumstick, népi hárfa, pszaltérium, barokk furulyák, okarina, reneszánsz orgona, vonósok, kürt, harsona, tuba, keretdob, darbuka, nagydob, üllő, gong. A hangminták nem kerülnek a repóba.

## Újrakészítés vagy módosítás

Kell hozzá Python, `numpy`, `scipy` és `ffmpeg`.

```powershell
python tools/zene/szerzo.py --hangok hangok --out zene_kimenet --only city_boss
```

A dallamok így néznek ki: `g4:1.5 d4:.5 | bb4:2 a4:2`, azaz hang és hossz ütésben, az ütemek között `|`. Elírt ütemhosszt a program jelez.

## Egyéb eszközök

- `tools/zene/remix.py --loop fajl.mp3`: kész zenét vág ütemre és hurokba.
- `tools/zene/acestep.py`: a helyben futó ACE-Step 1.5-öt vezérli. Csak saját vagy szabadon felhasználható zenét adj neki.
