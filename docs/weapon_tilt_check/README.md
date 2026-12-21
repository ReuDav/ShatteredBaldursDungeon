# Weapon tilt, grip and two-handed check

Headless in-game capture of the corrected weapon carry angles and two-handed
grips. The images come from the real game renderer (seed 4242, floor 1,
Warrior, 1280x720 logical canvas, no save file written).

## Files

- `one_handed_tilt_idle.png` — dagger, sword, hand axe, mace, spear, bow and
  crossbow at four yaws (front, two three-quarter views, back).
- `one_handed_tilt_attack.png` — sword, hand axe, mace, spear and bow over five
  attack frames (`t` = attack progress).
- `two_handed_idle_yaws.png` — greatsword, broadsword, battle axe, greataxe,
  war hammer, glaive, war scythe and quarterstaff at four yaws.
- `two_handed_attack.png` — greatsword, greataxe, war hammer and glaive over
  five attack frames. Both hands stay on the grip in every frame.
- `weapon_size_compare.png` — top row: one-handed sword, longsword, hand axe,
  mace, spear; bottom row: greatsword, broadsword, battle axe, greataxe,
  glaive. The two-handed row uses the larger 0.78 rig scale and thicker body.
- `kai_glow_tilt.png` — sword and greatsword idle and with Kai's red glow.
- `in_game_sword.png`, `in_game_greatsword.png` — full game frames with HUD.

## Notes

- Close-up sheets crop around the hero after projecting the hero position.
- The hero faces away from the camera at yaw 180; a weapon held in front is
  naturally hidden behind the body from that angle.
- Regenerate with `python helper/weapon_tilt_capture.py`.
