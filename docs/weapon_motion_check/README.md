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

Limits: one weapon from each module, one seed, and no live user input. Small
details are a few pixels at the default zoom.
