### 2.4 Ládák (`Chests`), zsákmány (`Loot`) és tárgyak

#### 2.4.1 Ládatípusok és nyitási szabályok

A ládák a `game/core/world.py` / `game/core/dungeon_generator.py` / `game.py` együttműködésében működnek:

- **Közönséges láda:** a láda előtti járható mezőre lépve automatikusan kinyílik; kattintás vagy `E` is nyitja; a napló tételesen kiírja a tartalmat (tárgyak, arany).
- **Zárt láda (szintkulcs):** a szintkulccsal (`floor_key`) nyitható; minden 5. szinten (5, 10, 15, 20, 25) 3 Erő italából 2 a zárt ládában van, a kulcs a szinten található; a `tests/test_update_systems.py` és `tests/test_final_polish.py` ellenőrzi.
- **Mimic:** a ládák **1%-a** Mimic (`mimic=rng.random() < 0.01`); jobb loottal jelenik meg (README és `tests/test_update_systems.py`); a kinyitáskor kel életre.
- **Csontkupac:** 18% eséllyel ellenséges **wraith** kel ki belőle; az átkutatott csonthalom `ÁTKUTATVA` jelzést kap, nem fosztható ki újra.
- **Előre fejlesztett fegyverek a lootban:** `UPGRADE_CHANCES = ((1, 0.10), (2, 0.030), (3, 0.010))`, mélység-függő bónusszal; a fejlesztett tárgy saját `+N` kulccsal kerül a hátizsákba és a boltba.
- **Fejlesztési tekercs:** minden páratlan szinten (1., 3., 5., …) biztos a rajt közeli padlón; 8% eséllyel láda is tartalmaz.
- **Erő itala:** állandó +1 STR; minden 5. szinten 3 darab közül 2 a szintkulccsal nyitható zárt ládában.

A ládákra, Mimic-re, csontkupacra és szintkulcsra utaló kódrészletek:

{{GREP:game/core/dungeon_generator.py:chest|CHEST|mimic|MIMIC|floor_key|upgrade_scroll|locked|rng\.random}}
{{GREP:game/game.py:chest|CHEST|mimic|skeleton_pile|csont|open_chest|ÁTKUTATVA}}

#### 2.4.2 Loot táblák, súlyok és esélyek

- **Zónánkénti szörny- és loottáblák:** `game/data/zones.py` (`ZONES[i].monsters` súlyozott lista) és `game/data/items.py` (`ZONE_LOOT`, `GEAR_POOLS`).
- **Ital-súlyok:** `POTION_SPAWN_WEIGHTS` — alapértelmezésben minden ital 8-as súllyal, kivéve az ott felülírt kulcsokat (`strength_potion: 1`, `might: 4`, …).
- **Felszerelés-készletek:** `GEAR_POOLS` és `ZONE_LOOT` a kaszttól független fegyver-/páncélzsákmányt adják.
- **Árak:** központi `item_buy_price` / `item_sell_price` (tier, kocka, AC, hatótáv, fejlesztési szint alapján); az Ankh kizárólag a boltosnál vásárolható.

A tárgykonstansok és táblák forrásból (ugrási pontok):

{{GREP:game/data/items.py:^CURSE_CHANCE|^MAX_CURSE|^MAX_UPGRADE|^UPGRADE_CHANCES|^POTION_SPAWN_WEIGHTS|^ZONE_LOOT|^GEAR_POOLS|^GEAR_SYNERGIES|^PROFICIENCY_|^POTION_KEYS|^SCROLL_KEYS|^FOOD_KEYS|^KEYS|^STARTER_|^THROWN_WEAPONS|^RANGED_AMMO_MODELS|^ENCHANTMENTS|^WEAPON_PROFICIENCY}}

#### 2.4.3 Fegyverek (`WEAPONS`)

Minden fegyver `Weapon` dataclass példány a `game/data/items.py`-ban (kulcs, név, kategória, kocka, hatótáv, sebesség, STR-igény, ár, modell stb.). A teljes tábla:

{{GEN:weapon_table}}

Fegyver-kategóriák és a kétkezes szabályok (a kódból):

{{GREP:game/data/items.py:_TWO_HANDED|_TWO_HANDED_GRIP|_ONE_HANDED_BLADES|_RANGED =|_ARCANE|tier|reach|two_handed|STR_REQ|str_req}}

- **Kétkezes fegyverek** (`_TWO_HANDED`, `_TWO_HANDED_GRIP`): nagykard, csatabárd, pallos, hadikalapács, alabárd, nagy csatabárd, háborús kasza és társaik; mellettük a pajzs „pihen” (nem ad AC-t, a pajzs-összhangok nem aktívak, a 3D modellen sem látszik).
- **Fegyver-dőlésszög és fogás:** a 3D megjelenítés (`game/render3d/melee_detail.py`, `models.py`, `weapons_ranged.py`, `thrown_detail.py`) állítja be a dőlésszöget és a kétkezes fogást; a viselkedést a `tests/test_weapon_grip_tilt.py` és `helper/weapon_tilt_capture.py` ellenőrzi.
- **STR-követelmény:** minden hiányzó STR pont a fegyvernél −3 találat büntetés.
- **Páncél és pajzs STR-igény:** hiányzó pontonként +1 AC romlás (max +4 páncélnál, max +3 pajzsnál).

#### 2.4.4 Páncélok, pajzsok, fogyóeszközök, italok, tekercsek, élelmek

{{GEN:gear_tables}}

- **Páncélrétegek a 3D modellen:** vászon, bőr, szegecselt, lánc, pikkely, lemez; páncélcsere után a sziluett azonnal frissül.
- **Különleges felszerelés-összhangok (`GEAR_SYNERGIES`):** Pajzsfal (−1 AC), Kétkezes súly (+2 sebzés), Vadász összhang (+2 találat), Rúnaösszhang (+2 sebzés), Védőfal (−1 AC), Orgyilkos összhang (+1 találat).
- **Italok:** a Gyógyital kivételével minden ital ismeretlenként indul (`*szín* színű varázsital`), az első korty felismeri; a kártékony italok (Folyékony láng, Mérgező gáz, Bénító gáz, Maró gáz) ismertként csak eldobhatók; a Levitáció 20 mp; az Elmevízió 20 mp.
- **Élelmek:** `FOOD_KEYS = ("ration", "bread", "meat", "fruit")`; az éhség és az ételfogyasztás 2 mp cooldownnal jár (a README „Éhség, ajtók és eldobott tárgyak” szakasza).
- **Fejlesztési tekercs (`upgrade_scroll`):** a kiválasztott fegyver vagy páncél +1 szintet kap a **+20-as plafonig**; a plafonon a tekercs nem fogy el, a választó `MAX` jelzést mutat; fegyvernél +1 sebzés és +1 támadásbónusz szintenként, páncélnál −1 AC, két szintenként −1 STR-igény.
- **Átok:** `CURSE_CHANCE = 0.07`, `MAX_CURSE = 3`, a jelölés `!curseN` (a `curse_mark` parser szerint); a drop/átokértékek ±1..±3 sávja a megőrzött követelmény, a kód `MAX_CURSE = 3`-at és a `+1..+3` upgrade-sávot (`UPGRADE_CHANCES`) erősíti meg.

A fegyver- és páncélgyártás, árazás, upgrade és átok logikája:

{{GREP:game/data/items.py:def with_upgrade|def split_upgrade|def upgrade_roll|def roll_upgrade|def curse|def apply_curse|def item_buy_price|def item_sell_price|def item_visual|def item_display_name|def gear_synergy|def random_weapon|def random_armor}}

#### 2.4.5 Különleges tárgyak: BG1 Horned Helmet és Tengu-maszk

- **Horned Helmet (`horned_helmet`):** a Harcos (és a Gladiátor/Kensai) kezdő sisakja; 3D modellje a `game/render3d/horned_helmet_model.py`. A megőrzött követelmény: `>= 200` lap, kisebb szarvak, látható arc; az ellenőrzést `tests/test_horned_helmet.py` és `helper/horned_helmet_capture.py` támogatja.

{{GREP:game/render3d/horned_helmet_model.py:>= 200|polygon|tri|face|horn|lap|assert|def }}

- **Tengu-maszk (`tengus_mask`):** Tengu halálakor fixen esik (10. szint), nem jelenik meg a hősön, a hátizsákból használható, és véglegesen Gladiátor vagy Kensai alkasztot választ; füst-effekttel eltűnik; azonnal frissíti az inventory-t, a bal oldali kiírást és a mentésfájlokat.

{{GREP:game/core/combat_engine.py:tengu_mask|Tengu-maszk|mask}}
{{GREP:game/core/player.py:tengu_mask|mask|gladiator|kensai|choose_subclass}}
{{GREP:game/core/save_txt.py:tengu_mask|gladiator|kensai|subclass|mask}}
{{GREP:game/ui/hud.py:tengu_mask|maszk|Gladiátor|Kensai}}
