# 3D Stack stílus- és normalizálási specifikáció

Gépi forrás: `assets_raw/3dstack/style_profiles.json` (`style_id = pixel_dungeon_bg_earthy_v1`).  
Minden generált/procedurális próbaasset ugyanezt a presetet és a `stack_commit = d0aab3e20b3f29372ffc14d1d60ad212a010f59e` értéket használja.

## 1. Közös vizuális irány

- **Hangulat:** Pixel Dungeon olvashatóság + Baldur's Gate 1 földszagú, alacsony-fantasy tónus.
- **Arányok:** tömör, kissé stilizált, első pillantásra olvasható sziluett; nagy, tiszta síkok, kevés mikro-részlet; a kategória `target_height` adja az egységes méretarányt.
- **Anyagok:** matt/félmatt fém, bőr, tölgyfa, kő, csont; letisztult, kézzel festett hatás. Kerülendő a műanyág csillogás, neon, fotorealisztikus zaj, sűrű normal-map zaj, túlzott tesszelláció.
- **Prompt:** a közös `prompt` + kategória `prompt`; a negatív prompt a közös `negative_prompt` + kategória `negative_prompt`.
- **Paletta (sRGB):** steel `(132,140,148)`, dark steel `(78,84,92)`, aged gold `(184,146,72)`, leather `(90,62,40)`, oak `(98,72,44)`, stone `(104,102,96)`, bone `(198,188,162)`, charcoal `(32,31,37)`, ooze dark `(40,34,46)`, ooze ridge `(58,48,64)`, eye amber `(198,156,70)`. A Goo/ooze palettában nincs zöld.
- **Anyagparaméterek:** roughness 0.45–0.92, metallic 0–0.45 (lásd a JSON `materials` blokkját).

## 2. Kategória-sablonok

| Kategória | Kind | Max faces | Target height | Prompt-lényeg |
| --- | --- | --- | --- | --- |
| `weapon` | prop | 300 | 0.78 | egykezes vas „esküpenge”, széles olvasható penge, egyszerű keresztvas, bőr markolat, öreg arany gomb |
| `weapon_two_handed` | prop | 360 | 1.18 | kétkezes nehéz nagy Kard, tiszta sziluett, tekert markolat, kopott bronz szerelék |
| `whip` | prop | 300 | 0.74 | tekercsben álló ostor, font bőr ostorcsapó és egyszerű csont nyél |
| `armor` | prop | 420 | 0.72 | réteges bőr-acél mellvért egyszerű köpennyel, széles mellkasi sík |
| `helm` | prop | 420 | 0.52 | BG1-hangulatú szarvas őrsisak, kerek acélbúra, sötét homlokpánt, orrvédő, két rövid csontszarv — kompatibilis a Szarvas sisak / Varázsló-kalap cserével (a kalap sisak alatt eltűnik) |
| `shield` | prop | 280 | 0.64 | kerek fa pajzs vas kerettel és központi dudorral, öreg tölgy deszkák |
| `jewelry` | prop | 180 | 0.18 | vaskos gyűrű/nyaklánc, öreg arany foglalat, egyetlen tompa kő |
| `prop` | prop | 320 | 0.62 | láda/tábla/csontkupac, tölgy deszkák és vas szalagok |
| `creature` | character | 360 | 0.62 | sötét mocsári nyálka (bog ooze), széles alacsony domb, három rövid ág, két borostyán szem, nincs zöld |
| `environment` | environment | 320 | 1.15 | kőfal/pillér, tömör kváderkövek, zöld mohaszőnyeg nélkül |

A teljes prompt- és negatív-prompt szöveg a JSON-ban van; a staging manifestbe a közös + kategória prompt összefűzve kerül.

## 3. Naming és könyvtárak

- Staging: `assets_raw/3dstack/<category>/<asset_id>/` (`brief.json`, `model.glb`, `albedo.png`, `manifest.json`).
- `manifest.json` kötelező mezői: `seed`, `prompt`, `negative_prompt`, `preset`, `stack_commit`, `timestamp`, `category`, `asset_id`, `target_sprite`, `generator`, `provider`, `files`, `sha256`, `texture`, `target_height`, `max_faces`, `max_texture`, `license`.
- Runtime: `assets/models/<category>/<asset_id>.json` + `<asset_id>.png`, index: `assets/models/index.json`, sprite-bindek: `assets/models/registry.json`.
- Asset/sprite aliasok: `creature_3dstack_bog_ooze` → `bog_ooze`; `item_3dstack_oathblade` → `iron_oathblade`; `item_3dstack_antler_helm` / `item_antler_guard_helm` → `antler_guard_helm`. Az `antler_guard_helm` új sisakként az `ARMORS`-ban is szerepel (7 slotos felszerelés, hordható overlay), a próba kard pedig a `item_3dstack_oathblade` aliasan érhető el. A `goo` sprite a meglévő részletes procedurális Goo-modellt tartja meg; a `bog_ooze` asset talp-anchorja `z = 0`, és ugyanazt a renderer-oldali víz-clearance szabályt használja.

## 4. Normalizálás (importer)

1. Forrás: GLB 2.0 (JSON+BIN chunk), glTF, OBJ (+MTL); FBX világos hibával elutasítva.
2. Koordináta: glTF Y-up → játék Z-up `(x, y, z) → (x, -z, y)`; a csúcsok a kategória `target_height`-jére skálázódnak.
3. Orientáció: `yaw = 0`, szemből nézet (−Y elöl); nincs rejtett forgatás.
4. Pivot: X/Y középre igazítva; talp- és víz-anchor `z = 0` (glTF `Y = 0`). A Goo víz feletti emelését a renderer adja (`surface_y + base_clearance`, `z = max(z, anchor_z)`), így az asset talpa nem süllyed a vízbe.
5. Poligonszám-kapu: `max_faces` felett determinisztikus vertex-cluster redukció, majd újra-skálázás az előírt magasságra; figyelmeztetés a runtime JSON `normalization.warnings` mezőjébe.
6. Textúrakapu: `max_texture = 512`; nagyobb PNG PIL-lel LANCZOS-szal kicsinyítve, figyelmeztetéssel.
7. Felülírás-védelem: eltérő tartalmú létező runtime JSON/textúra csak `--force`-szal írható felül; azonos kimenet `up_to_date`, nem ír; a staging generátor szintén csak `--force`-szal cserél.
8. Determinság: a runtime JSON nem tartalmaz timestampet; az index sha256-ot és manifest-hash-eket tárol.

## 5. Játékintegráció

- `game/render3d/asset_registry.py` betölti az `index.json`/`registry.json` fájlt dev és PyInstaller (`_MEIPASS`, exe melletti, cwd, forrásfa) módban; a mesh-t `_MESH_CACHE`-ben tartja; a `sbd-mesh-v1`, `yaw=0`, `z_min=0`, indexelt face-ek, szín- és sha256-ellenőrzés bukása esetén `None`-t ad.
- `models.build_model()` először az asset-registryt kérdezi; ha nincs találat vagy hibás, a meglévő procedurális builderre esik vissza. `has_model()` is figyelembe veszi a bindelt assetet. Az override-ok továbbra is a mesh fölött futnak.
- A procedurális kivételek változatlanok: dobófegyver-lövedék gömb-poolja, inventory-modell yaw-frissítése, kétkezes fegyver piros `X`-e, 5×6 / 5×30 rács, 7 slot, citromsárga legális cél, BG overlay, boltos Ankh/átok és SFX.
