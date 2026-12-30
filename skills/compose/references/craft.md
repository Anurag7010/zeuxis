# Craft: rules with a way to check each

Contents: 1 Choosing · 2 Cutting · 3 Composition · 4 Light · 5 Depth and air · 6 Colour · 7 Finish

## 1 Choosing
- Same light *quality* first (hard with hard, soft with soft). Quality cannot be changed; direction can be flipped, if there is no lettering.
- Softly lit subjects relight best. A hard shadow across a face stays.
- Size at the final scale: `find.py inspect --need`. The softest main photo sets the sharpness of the whole poster.
- Painted figures: a readable outline all round, head, hands and gesture clear at 200 px, finished brushwork. Reject loose sketches,
  bodies cut by a neighbour, and drapery with no visible head: at poster size it is a scrap.
- Smoke, rain, sparks, splashes: photographs on black. Never noise from code.

## 2 Cutting
- Say first, in writing, what belongs: hair with its outline, both hands, both wings, props, hems, whose leg that is. Then trace.
- Keep hair, wings, props and hems whole. Draw `soft` regions from solid hair to well outside the last strand.
- A part hidden in the photo is hidden in the poster too, behind a cloud, smoke or another figure. A cut end is never visible.
- Gaps between fingers and curls: put something calm, mid-tone and unlit behind them. A bright cloud there looks like a scrap.
- Recolour cloth by hue and saturation only (`recolour.py`). Folds are lightness: never touch it. Never on real kits.
- Look at every cut on the background it will have. Magenta finds holes, the real background finds halos.

## 3 Composition
- One shape is boss: 40 to 60 % of the picture, readable as a silhouette at 300 px wide.
- One horizon. Each element was shot from a height that could belong to it: extend parallel edges, they meet on one line.
- Scale needs witnesses: birds, people, floodlights, trees.
- One quiet area, big enough for the title. If every corner is busy, nothing matters.
- Small things in three sizes, overlapping one another. Eight that belong beat fifteen stickers. Same thing twice: flip is not enough.
- Something breaks the frame: an arm, a shoulder, a cloud. In two to four places, not everywhere.

## 4 Light
- One main light, visible or not, decided before anything is placed. Look at `scene.py grey` first.
- A small strong lamp behind the subject makes rims, rays and shadows on what is behind it. It cannot light the face. A large weak one in front does.
- If everything is lit, nothing is. Set `ambient` low, then add.
- Rim light sits on one side and changes width with the form. An even line all round is a sticker.
- Faces: begin low, blur is wide, skin texture stays visible. The user will say "too much" long before "too little".
- A light keeps its hue from shadow to highlight: scale the channels together, tint before clipping.
- Contact: where something touches or lies close to a surface, the shadow is dark and sharp there and softens as it leaves.
- What the photo already has cannot be argued with: `form.existing_light` tells the side. Work with it.

## 5 Depth and air
- Five planes or more. Far to near, each with its own lightness, contrast, saturation and softness. Check with `tones.py`.
- Air takes the colour of the sky behind it and lifts the blacks of far things. Near things keep their black.
- Effects live at a depth: rain far (fine, faint), rain near (long, soft, few). Never one sheet over all.
- Soften the nearest thing. It adds depth.

## 6 Colour
- Two families in opposition, one clearly dominant. Everything brown means no depth.
- Take the cast out of each photo before grading (`looks` tint), or it stays "stuck on".
- Light carries colour, shadows lose it.

## 7 Finish
- `finish.py` puts one grain, one paper and one glow over all. Never grain on single elements.
- Soften the sharp ones to match. Never sharpen or enlarge a face with a model.
