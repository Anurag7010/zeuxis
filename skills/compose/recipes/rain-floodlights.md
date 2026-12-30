# Rain and floodlights (built once; the finish was judged raw, not yet good enough to publish)

**One sentence:** one player in the second of the strike, floodlights burning behind the rain.
**Use when** there is one action, one body, night. **Not** for faces alone (use the ceiling) or a photo taken in sun with hard shadows across the body.

## Composition (2400 × 3000)
- One figure, 45 to 60 % of the height, off centre, moving into the empty side. Low camera: horizon at 58 to 68 % of the height, below the hips.
- Two lamps, unequal: one near the figure's back at a third of the width, one far. The figure covers part of a beam.
- Ball large and clear of the body. Feet on the ground with a wet reflection or in spray, never cut and never floating.
- Title at the bottom over dark ground, or huge behind the figure.

## Light
- `key`: at the near lamp, z 150, size 130, reach 1500, cold (.86, .93, 1), strength 2. `second`: at the far lamp, z 100, weaker.
- `faces`: soft, large, from the camera side, z 1300, strength up to 2.2, only heroes: the figure has to leave the dark.
- `air` .03 or less. A clear, wet night is black between the lamps. Fog hides everything and turns grey.
- `looks`: back ambient .2 gain .3 sat .45, heroes ambient .2 gain 1, effects ambient .12.

## Value plan (L*)
Lamps 90 or more, small. Figure's lit side 50 to 65, sky 5 to 12, ground 10 to 18, whole 18 to 26, 2 to 5 % of the picture above 75.

## Sources
Pitch with floodlights at night, taken from the grass: Wikimedia `category:Floodlights`, `category:Football pitches at night`. Player: the user, or for an unbranded piece a US military sports
photo (public domain; check the crest). Rain, drops, sparks, smoke: `effects.py fetch`.

## Rain
Three depths or it is a filter: `rain_far` z 120 fine, opacity .6; drops round the body z 560; `rain_near` z 900 soft 1.6, few, long. Brightest beside the lamps, none across the eyes.

## Type directions
Belongs: Anton or Bebas, tight, very large, the figure in front. Fights: thin wide capitals. Quiet: one small line on the dark side.

## Finish
Cold shadows, one warm accent (sparks, ball or kit). Finish dial 1. Plate behind softened 2 to 3 px.

## Common failures
- Grey soup: `air` down, `base` darker, lamp haze only near the lamps.
- Figure stuck on: no contact. Shadow and reflection at the foot, spray in front of the shoe, rim from the lamp side only.
- Sparks everywhere: one place with a reason, or none.
