# Főmenü és betűtípusok

## Élő háttér (`game/ui/menu_backdrop.py`)

320×180-as pixeles jelenet a gép órája szerint: napszak, évszak, holdfázis, kétóránként változó időjárás.

Ünnepek: szilveszter és újév, Mikulás, karácsony, Valentin-nap, március 15., húsvét, május 1., augusztus 20., október 23., halloween, mindenszentek.

A beállítások meglévő kapcsolói ezt a hátteret vezérlik:

- **Időjárás: Automatikus** ki: derült ég, csapadék nélkül.
- **Csapadék-intenzitás:** az eső és a hó sűrűsége.

Próba más időpontra: `MenuBackdrop(clock=lambda: datetime(2026, 7, 10, 15), weather="storm")`.

## A korábbi jelenet

A BG1-hangulatú, zenére változó háttér a kódban maradt: `MainMenu.scene = "classic"`. A hozzá tartozó mérő- és ellenőrző programok (`helper/*weather*`) ezt kapcsolják be. Az eszközei csak akkor töltődnek be, ha használjuk.

## Betűk (`assets/fonts/`, `game/ui/theme.py`)

- Címek: Uncial Antiqua. Kérése: `theme.text(..., title=True)`.
- Minden más: Jersey 10/15/20, néhány hozzárajzolt nyíllal és jellel (`-SBD` fájlok).
- Mindkettő SIL OFL licencű. A licencfájlok maradjanak a mappában.
