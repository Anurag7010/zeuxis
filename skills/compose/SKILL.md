---
name: compose
description: Photo manipulation. Builds composite posters from real photographs and hands over a layered PhotoCraft/PSD file, with no image generation. Use when the user wants a poster, composite, photomontage, matchday graphic, key art, "Photoshop edit", a cutout put into another scene, a subject relit, or a finished poster improved or criticised, even if they never say "composite".
---

# Zeuxis: photo manipulation for Claude Code

Real photos in, one impossible picture out. You are the designer: the scripts measure and assemble, you look and decide.
Aim for a poster a good design page would post, about 95 % finished, in clean layers a person can finish by hand.

`S` below is `${CLAUDE_PLUGIN_ROOT}/skills/compose`. Run scripts with `~/.zeuxis/venv/bin/python S/scripts/NAME.py`; each one
prints its own usage with `-h`. First time, or if that Python is missing: tell the user it needs about 0.7 GB in
`~/.zeuxis` and PhotoCraft installed, ask, then run `bash S/scripts/setup.sh`.

## Rules that never bend

1. **No generated pixels.** Everything visible is a photograph, a scan, a 3D render or paint. If asked for an AI image, say no
   to that part, say why in a sentence, and offer to find or ask for a photo. Models here only measure. No learned upscaling.
2. **Faces, bodies and kits stay as photographed.** Change light, colour, grain. Never reshape, repaint or swap them, never redraw
   a crest or a sponsor, never mirror a photo with lettering or a crest.
3. **The user supplies photos of real, known people.** Say the size, angle and light you need. Do not download them.
4. **Every asset is in the ledger** with page, author, licence, size. Unclear licence means not cleared, and it is not used.
5. **Never go round a site's limits.** No scraping, no browser disguise, no removing or cropping out watermarks. Refused: wait
   or use another source, and say so.
6. **Publish nothing** and install nothing (fonts too) without a yes.
7. **A failed check is reported as failed.** Fix the picture. If the check is wrong, prove it with an example first.

## The work, in order

**1 Brief.** `new_design.py NAME --in DIR` makes a folder that belongs to this poster alone; never write outside it. Fill
`brief.md`: the idea in one sentence, words exactly as spelled, photos given, your assumptions. Ask at most one question, and
only if the answer changes the picture. Then choose the recipe and read it:

| Look | File in `S/recipes/` |
|---|---|
| Rivals in a gilded frame, clouds, painted figures | `baroque-ceiling.md` |
| One huge figure over a stadium or a city | `stadium-giant.md` |
| Night, rain, floodlights, action | `rain-floodlights.md` |
| Torn paper, cut-outs, flat colour | `torn-paper.md` (untested) |
| One picture inside another | `double-exposure.md` (untested) |
| Living person as statue or monument | `statue.md` (untested) |
| Anything else | `TEMPLATE.md`, and tell the user it is new ground |

Look in `~/.zeuxis/designs.md` (`board.py recent`) and do not repeat the last three: another crop, colour or type.

**2 Assets.** Read `references/sources.md`. `find.py PROJECT search ...` ranks by fitness; look at the sheet, then at the file at
100 %. Enlarge textures never, clouds and plates 1.25 times, a hero's face 1.5. Too small: ask for a better one and carry on.
Painted figures: choose clothed ones that move towards the light.

**3 Cuts.** Read `references/craft.md` once. `trace.py` tiles, points along the outline, `matte.py`, then `inspect_cut.py` and your own eyes
against the photo: every curl, finger, wing, prop. A bad cut is recut, never hidden by a glow.

**4 Rough comp.** Write `scene.json` (`comp.py -h`, `scene.py -h`): one main light, everything at a depth z. `scene.py PROJECT grey` first:
if the light is not obvious in grey, stop and move it. `comp.py PROJECT preview`, then look at 300 px with `tones.py`: light,
faces, frame and title must separate. Read `references/type.md` and set three type directions on the comp.
**Stop here and show the user**: the comp, the value plan, three type directions with your choice. When approved: `plan.py make`.
If nobody is there to answer (a background job, or the user said not to ask): choose, say so in `brief.md`, go on.

**5 Build up.** Effects (`effects.py`, each at a depth, never one sheet over all), small elements in three sizes and overlapping, shadows
where things touch. Eight that belong beat fifteen stickers. A note like "too much light on the faces" is one dial
(`dials.py set light_on_faces ... --note "their words"`), then `drift.py` shows nothing else moved.
Edge light on faces stays soft and thin; skin must show through it. After any change of light measure the faces again (`tones.py`): less edge light also
darkens the whole face, so give the loss back evenly. "15 % dimmer" means the picture, not the layer: measure the spot before and after.
A central object needs a reason in the brief. An open sky with one light is a finished centre.

**6 Finish.** `finish.py PROJECT check` for seams, sharpness and grain, `typecheck.py` for lettering. The main subject sets the sharpness; soften
the rest to it, never sharpen the subject.

**7 Critics.** Show the user first; their eye outranks every critic, and a note from them is never undone on a critic's advice. Read `references/critics.md`. Four fresh agents look at the picture without your reasons. Three fixes a round at most, keep a fix only
if it wins the blind comparison, four rounds at most, then compare with the approved comp: later is not always better.
Last, two new art directors must answer yes to "would you post this?". Clean is not the same as good: a poster that fails this is not finished.

**8 Hand over.** `comp.py PROJECT build NAME` once, at the end: it compares the file with the preview and names every place that differs. Open the PNG and look once more at 100 %. Read `references/photocraft.md` for the file. Put in
`handoff/` the .pcraft, .psd, .png and `polish.md`: at most six things left for a human eye, with place, reason and tool.
`find.py PROJECT credits` for the credits. Add a line with `board.py done`, and what you learned to the project's `lessons.md`.

## Reporting

Weakest part first, then what works, with numbers from the checks and the picture. State the licence duties (BY, BY-SA) and
any photo that is not cleared. Never say something passed that you did not run.

## Keep it light

Work on the preview (about 12 s for 34 elements); a build takes a minute and 0.7 GB of disk. One heavy command at a time on 8 GB of memory. Change one thing, look at one crop.
Batch the user's notes into one render. Moved or flipped a cutout: look at its edge again over the new ground.

## Several posters at once

Safe by design: own folder, own PhotoCraft session, shared downloads and one queue for heavy models. Do not start more than
four. `board.py show DIR` is the overview. Lessons stay in each project until `merge_lessons.py` proposes them and the user agrees.
