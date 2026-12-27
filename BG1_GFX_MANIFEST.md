# BG1:EE read-only graphics/audio extraction manifest

- Source (read-only): `C:\Program Files (x86)\Beamdog\Baldur's Gate - Enhanced Edition`
- Output: `extracted_bg1_ee_gfx/`
- Generated: 2026-12-26 20:29:29
- Key version: `V1  ` · BIF archives: **80** · KEY resources: **36993**
- Extraction mode: full

## Extracted resource types

| Type | Files | Size | Notes |
|---|---:|---:|---|
| `bam` | 14731 | 478.2 MB | Animation frames (BAM/BAMC header parsed) |
| `wed` | 344 | 12.9 MB | Area region/tile placement (WED header parsed) |
| `tis` | 374 | 131.9 MB | Tileset geometry (TIS header parsed) |
| `mos` | 579 | 69.2 MB | Minimap/GUI mosaic (MOS/MOSC header parsed) |
| `are` | 520 | 2.6 MB | Area/actor/container definitions (AREA header parsed) |
| `2da` | 604 | 1.1 MB | Data tables (columns/rows parsed) |
| `plt` | 7 | 280.2 KB | Paperdoll palettes |
| `pvrz` | 0 | 0 B | EE tileset texture pages (BIF + loose data/*.PVRZ) |
| `wav` | 5577 | 245.4 MB | Wave audio resources (RIFF/WAV) |
| `mus` | 12 | 580.1 KB | Music sequence files |

## Dialog strings (`dialog.tlk`)

- File: `C:\Program Files (x86)\Beamdog\Baldur's Gate - Enhanced Edition\lang\en_US\dialog.tlk` · version `V1  ` · language id 0
- Entries: **34000** (34000 parsed)
- Characters: 3,833,360 · spoken entries: 33163 · dump: `extracted_bg1_ee_gfx\tlk\strings_en_US.json`

## Audio

- Music files copied (`music/*.mus`, `music/*.ogg`): **45** (10.3 KB)
- `lang/en_US/sounds`: 157 files, 7.1 MB (.txt: 1, .wav: 156)
- Loose `data/*.PVRZ` files extracted: **0**

## Key resource census (all types in chitin.key)

| Type | Resources | Extracted |
|---|---:|---:|
| `bam` | 14920 | 14731 |
| `wav` | 5577 | 5577 |
| `type_0404` | 2708 | 0 |
| `bmp` | 2264 | 0 |
| `cre` | 2238 | 0 |
| `itm` | 1527 | 0 |
| `dlg` | 1258 | 0 |
| `spl` | 1190 | 0 |
| `bcs` | 1098 | 0 |
| `2da` | 604 | 604 |
| `mos` | 579 | 579 |
| `eff` | 561 | 0 |
| `are` | 520 | 520 |
| `type_0802` | 468 | 0 |
| `tis` | 375 | 374 |
| `wed` | 344 | 344 |
| `type_03fd` | 215 | 0 |
| `type_03fb` | 202 | 0 |
| `stor` | 135 | 0 |
| `ids` | 71 | 0 |
| `chu` | 35 | 0 |
| `type_0405` | 31 | 0 |
| `type_040a` | 19 | 0 |
| `type_0409` | 18 | 0 |
| `mus` | 12 | 12 |
| `pro` | 10 | 0 |
| `plt` | 7 | 7 |
| `type_0403` | 2 | 0 |
| `wmap` | 2 | 0 |
| `game` | 1 | 0 |
| `type_0402` | 1 | 0 |
| `type_0408` | 1 | 0 |

## Parser coverage

- `chitin.key`: header, BIF table, filename table, 14-byte resource entries (resref, type, locator, BIF/locator/tileset masks).
- BIF V1: header + 16-byte file entries (locator, offset, size, type).
- `dialog.tlk`: header + 26-byte string table; strings decoded to `extracted_bg1_ee_gfx/tlk/strings_en_US.json`.
- Header metadata parsed for BAM/BAMC, WED, TIS/TIS2, MOS/MOSC, ARE, 2DA, PVRZ, WAV, PLT.
- Audio: music `.mus`/`.ogg` copied; `lang/*/sounds` indexed by extension (WAV/OGG/ACM); WAV resources extracted from BIFs.

## Sample parsed headers

- `bam` `cmisc1b`: `{'name': 'cmisc1b', 'format': 'BAM ', 'frames': 1, 'cycles': 1, 'version': 'V2  '}`
- `wed` `ar0200`: `{'name': 'ar0200', 'format': 'WED ', 'version': 'V1.3', 'doors': 16, 'regions': 32, 'tiles': 152}`
- `tis` `ar0200`: `{'name': 'ar0200', 'format': '4\x00\x08\x00x\x9c¬¼'}`
- `mos` `ar0200`: `{'name': 'ar0200', 'format': 'MOS', 'version': 'V1  ', 'blocks': 32768690, 'data_offset': 524299}`
- `are` `ar0200`: `{'name': 'ar0200', 'format': 'AREA', 'version': 'V1.0'}`
- `2da` `abclasrq`: `{'name': 'abclasrq', 'format': '2DA', 'header': '2DA V1.0', 'columns': 1, 'rows': 61}`
- `plt` `cifc`: `{'name': 'cifc', 'format': 'PLT V1'}`
- `wav` `ajant01`: `{'name': 'ajant01', 'format': 'WAV'}`
- `mus` `feinen`: `{'name': 'feinen', 'format': 'ô\x00\x00\x00'}`

## Skipped / not extracted

- Non-art/audio resource types (scripts, creatures, items, spells, dialogs, ids, etc.) stay referenced by KEY index only.
- Uncompressed and compressed BAM/MOS raw bytes are extracted as-is; no fallback art is substituted.
- Skip counters: `bcs`: 1098, `bmp`: 2264, `chu`: 35, `cre`: 2238, `dlg`: 1258, `duplicate`: 189, `eff`: 561, `game`: 1, `ids`: 71, `itm`: 1527, `pro`: 10, `spl`: 1190, `stor`: 135, `type_03fb`: 202, `type_03fd`: 215, `type_0402`: 1, `type_0403`: 2, `type_0404`: 2708, `type_0405`: 31, `type_0408`: 1, `type_0409`: 18, `type_040a`: 19, `type_0802`: 468, `wmap`: 2.
