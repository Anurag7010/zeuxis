# Baroque ceiling (tested)

**One sentence:** two rivals look out of a gilded frame into a sky that opens with light, among painted figures who take sides.
**Use when** there is a duel, a final, a coronation. **Not** for a single quiet portrait or for a photo with hard flash.

## Composition (2400 × 3000)
- Oval or arched frame, opening from 5 to 95 % of the width and 8 to 88 % of the height. A real frame, photographed; mirrored corners need another real piece over the seam.
- Two heads, eyes at 30 to 33 % of the height, 45 to 50 % of the width between their centres, the light in the gap. Looking inwards or out at us, never outwards.
- Shoulders or an arm cross the rim on both sides. Bodies sink into cloud at 60 % of the height; nothing of them shows below.
- Two painted figures, large, clothed, one a side, both moving towards the light, with their shadow on the gilt. More only if each has a job.
- Title in calm sky or cloud at 76 to 90 %.

## Light
- `key`: in the gap, z 330 behind the heads, size 150, reach 1300, strength 3, warm (1, .85, .6). Rays come from what blocks it.
- `faces`: same place, z 1250 in front, size 900, strength .9, only on heroes, no shadows. Dial between .35 and .65.
- `clouds`: z 1000, only clouds and figures.
- `looks`: frame ambient .08 gain .35 (it must be the darkest large thing), clouds ambient .16, heroes ambient .5 to .8, air .16.

## Value plan (L*)
Light 90 or more, opening 55 to 62, whole 34 to 39, 7 to 10 % of the picture above 75. Faces 38 to 45, frame 22 to 28. `--pair face:frame` must hold.

## Sources
Frame: Met, Cleveland, "carved gilt frame", 3000 px of the corner. Figures: Tiepolo ceilings and sketches at the Met (CC0). Sky: two Poly Haven cloud panoramas,
twenty different lobes (`clouds.py`). Heroes: the user, head 900 px high or more, soft light, whole hair.

## Type directions
Belongs: Bodoni Moda capitals, wide, `opsz` 30. Fights: Anton, gold, one figure in front. Quiet: Bodoni italic. Two words, perhaps a date. No venue line over an accent.

## Finish
Frame softened .8 px to match the faces, finish dial 1. Sky cool, gold warm: do not let the clouds turn brown too.

## Common failures
- All brown: cool the sky (`base`), lower the frame's tint. Check `tones.py` with bed and frame.
- Lamp like a sticker: raise `air`, let clouds near it burn out, let the rays meet heads.
- Clouds in rows: vary size by four to one, turn, let them overlap the rim twice.
- Shirt showing under the cloud: `place.fade` on the hero and a cloud across it.

- Faces with a bright outline: the `rim` light is too strong. Strength 1.1, faces .8, and heroes gain up until faces are at 41 or more.

## Worked example
El Clásico v3 (approved): Raphinha and Mbappé (user's photos, not cleared), Tiepolo frame (Met), Jupiter and Fame from two Rijksmuseum paintings, sun by Richard N Horne (CC BY).
Light 78, faces 42 and 41, frame 32, sky 46, title 72. Two painted figures, not seven; nothing in the centre but the light; deep blue sky against gold; title half in cloud.
Settings: rim 1.1, faces .8, Raphinha ambient .43 gain .89, Mbappé .56 and 1.25.
