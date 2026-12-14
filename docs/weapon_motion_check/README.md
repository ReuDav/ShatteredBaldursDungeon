# Weapon motion check — attack and thrown projectile

Headless capture of the decorated weapons in motion. The renderer was not
changed; these images come from the real game renderer with a fixed seed and
camera.

## Settings

- seed 4242, floor 1, class `harcos`, 1280×720 canvas
- normal zoom: camera distance 9.5, pitch 35° (the game default)
- close-ups: camera distance 3.0, pitch 32° (attack) and 35° (projectile)
- attack: hero holds `cudgel`, `PendingAttack` progress 0.05–0.95 in 7 steps
  (the same object the combat engine creates; react first, the strike lands
  at progress 1.0)
- projectile: `throw_weapon('boomerang')`, 1/60 s steps, about 15 frames

## Files

- `hero_attack_normal_zoom.png` — 7 attack frames at the default camera
- `hero_attack_closeup.png` — the same 7 frames at distance 3.0
- `hero_attack_yaw_angles.png` — one pose at 6 camera yaws, 30° apart
- `projectile_normal_zoom.png` — the boomerang in flight at the default camera
- `projectile_closeup.png` — the same flight cropped and enlarged 4×

## What the capture shows

- The attack swing plays: the cudgel lifts and comes forward over the frames,
  and the hand stays on the haft.
- The boomerang moves about 10 px per frame at normal zoom, tumbles, and lands
  after about 15 frames.
- A fixed pose drawn 4 times while only the game clock moved gave 0 changed
  pixels in the hero crop, so the new faces do not swap order on a still view.

## Second batch: bow, crossbow, spear, javelin, throwing hammer

Same seed, floor, canvas and camera as above.

- `<weapon>_attack_normal_zoom.png` — hit-time frames at the default camera
- `<weapon>_flight_normal_zoom.png` — the thrown javelin and hammer in flight,
  cropped around the projectile and doubled in size
- `<weapon>_yaws_close.png` — one raised pose at 6 yaws, 30° apart, at
  distance 3.0 to look for face-order flicker on the new faces

With the clock and camera fixed, three draws per weapon were byte-identical
at distance 9.5 and 3.0, so no face order swaps at a still view.

## Third batch: remaining bows, crossbows, darts, spears and small throws

Close camera (distance 3.0, pitch 32), seed 4242, floor 1.

- `bows_close_motion.png` — shortbow, longbow, composite longbow: 5 swing
  frames per row
- `crossbows_close_motion.png` — light and heavy crossbow, same frames
- `darts_close_motion.png` — dart, curare, incendiary and tipped dart in
  flight, 6 frames per row, cropped on the projectile
- `spears_close_motion.png` — fishing spear and throwing spear in flight
- `small_thrown_close_motion.png` — bolas, shuriken, throwing stone and the
  sling stone in flight
- `<group>_close_yaws.png` — one raised pose at 4 yaws, 45° apart

The sling stone is ammunition, so it was fired with `fire_projectile` and
never held; it has no yaw sheet.

With the clock and camera fixed, three draws were byte-identical for every
held weapon in this batch. No face-order flicker appeared in the yaw sheets
or the moving frames.

## Fourth batch: remaining melee and compact weapons

Close camera (distance 3.0, pitch 32), seed 4242, floor 1, 5 swing frames per
row and 4 yaw views per row.

- `melee_a_close_motion.png` — club, flail, mace, mage staff
- `melee_b_close_motion.png` — morning star, quarterstaff, war hammer, whip
- `compact_close_motion.png` — sling, knuckleduster, stone gauntlet, pickaxe,
  wand
- `<group>_close_yaws.png` — the same weapons at 4 yaws, 45° apart

With the clock and camera fixed, three draws were byte-identical for all 13
weapons. No face-order flicker appeared in the moving frames or the yaw
sheets.

Limits: one seed, no live user input, and small details are a few pixels at
the default zoom.
