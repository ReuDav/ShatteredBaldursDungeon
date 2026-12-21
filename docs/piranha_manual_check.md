# Akváriumi piráják – kézi tesztútmutató

Ellenőrző szkript: `python helper/piranha_manual_check.py` (opcionálisan
`--seed 4242 --floor 6`). A szkript kiírja a seedet, az akvárium helyét, a
piráják számát és egy rövid játékbeli teendőlistát; játéklogikát nem módosít.

## Előkészítés

1. Válassz egy akváriumos szintet. Akvárium a 6., 12., 18. és 24. szinten lehet
   (a 6. szint a legkorábbi). A seedet a szkript adja meg, vagy használd
   `--seed 4242 --floor 6` értéket, ha van akvárium azon a szinten.
2. Indítás: `python main.py --seed <seed>` (vagy
   `ShatteredBaldursDungeon.exe --seed <seed>`).
3. Kezdj új játékot, nyomd meg a `0` gombot (fejlesztői konzol), írd be:
   `goto <szint>`, majd nyomj Entert. A `0` vagy `Esc` zárja a konzolt.
4. Keresd fel a vizet: az akvárium sekély tava a szobában van. A HUD-on a
   harci napló és a lebegő szövegek segítenek az azonosításban.
5. Tipp: `godmode` begépelésével (vagy a konzolban `godmode`) a hős
   sebezhetetlen lesz, így nyugodtan kipróbálható a harapás. A `goto 6` előtt
   `F2` nem kell, a konzol mindig működik játék közben.

## 1. Vízben maradás

- Sétálj a partra, állj a tó mellé, és várd meg, amíg a pirája közel úszik.
- Menj be a vízbe, majd gyorsan lépj ki a szárazföldre.
- **Elvárt:** a pirája soha nem lép ki a vízből. A parton marad, és ha a hős
  kint van, visszaúszik a korábbi helye felé. Akkor sem jön ki, ha a hős a
  szomszédos száraz csempén áll.

## 2. 1 blokkos harapás

- Állj a part szélére, közvetlenül egy vízcsempe mellé, ahol pirája úszik
  (1 csempe távolság).
- **Elvárt:** a pirája harap (sebzés a naplóban és a HP-sávon), de nem
  mozdul ki a vízből.
- Lépj kettő csempével távolabb a parton.
- **Elvárt:** nincs harapás, és a pirája nem indul el feléd.

## 3. Szárazföldről provokálás

- Állj szárazföldre, 2–3 csempe távolságra a víztől.
- Provokáld a piráját távoli támadással (pl. íj, Szikra-pálca, varázslat,
  szentelt víz) vagy egy képességgel.
- **Elvárt:** a pirája „provoked” állapotba kerül, de a szárazföldi hős felé
  nem indul el. A vízen belül mozoghat, majd visszatér a vízi kiindulóhelyére.
  Ha a hős visszalép a vízbe, akkor már üldözi.

## 4. Sült hús drop

- A hős a partról (vagy a vízben) támadja a piráját, amíg el nem pusztul.
- **Elvárt:**
  - a vízben megjelenik egy **Sült hús** (`meat`) tárgy;
  - a gyűjtőszámláló (killek) **+1**-et lép;
  - a hős XP-t kap (a pirája XP-je 3, a szintlépés a szokott módon működik);
  - a hús a kattintással vagy `E`-vel felvehető, és az ételként megehető.

## Gyors ellenőrzés a meglévő tesztekkel

A játéklogika érintése nélkül, headless módban:

```bash
python -m unittest tests.test_piranha_water -v
```
