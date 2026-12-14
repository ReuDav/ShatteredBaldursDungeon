# Round-shield depth baseline

These images are a fixed reference for the round-shield sorting artifact.
The game still uses a painter's algorithm: each face gets one average depth,
so a shield that overlaps the hero, a wall or the floor can draw in the wrong
order. The renderer was not changed to make these images.

## Files

| File | What it shows |
|---|---|
| `world_held_front.png` | Round shield equipped, default camera angle |
| `world_held_side.png` | Same scene, camera orbited 55 degrees |
| `world_ground_round.png` | Round shield on the floor beside the hero |
| `inventory_tooltip.png` | Live inventory with the round-shield tooltip |
| `preview_angles.png` | Inventory preview at 0, 45 and 90 degrees (round and epic shield) |
| `settings.json` | Game version, seed, camera values and source hashes |

## Reproduce

```text
python helper/shield_depth_capture.py
```

Fixed values: seed 4242, floor 1, hero class `harcos`, camera distance 4.0,
pitch 35 degrees, default yaw -16 degrees, logical view 1280x552, SDL dummy
drivers. The dungeon layout, item colors and camera are deterministic, so two
runs on the same commit should produce the same images.

The game uses the installed pygame and its own flat-shading palette. A
different pygame version or a changed model/renderer file (see the hashes in
`settings.json`) can change the pixels. Compare only images with matching
hashes.

## What to measure later

1. Look for shield faces drawn in front of the torso or behind the floor that
   should be occluded. Mark the rim, boss and studs.
2. Record the artifact positions in the two world images and in the preview
   sheet.
3. After a depth-aware renderer candidate exists, capture the same images and
   compare pixel by pixel plus by eye. A correct result removes the incorrect
   face order; it must not change colors, lighting or outlines.
4. Keep the painter fallback and check the inventory preview separately.
