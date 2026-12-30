# Type: plan it in the rough comp, not at the end

Run `board.py recent` first. A face used on either of the last two posters is out, whatever the recipe suggests: Anton on everything is a habit, not a choice.

**Leave a place for it.** In the plan, one calm area at least as wide as the title and twice its height. If there is none,
the comp is wrong, not the font. Never lay a title over a crowd, a stand or tree branches and then darken behind it.

**Three directions, always.** One that belongs to the world of the picture, one that fights it, one quiet. Show them on the
same comp, name the one you would use, and say why in one sentence.

| Look | Belongs | Fights | Quiet |
|---|---|---|---|
| Baroque, statue | high-contrast roman (Bodoni Moda, Playfair Display) | heavy condensed (Anton) | small wide capitals (Cinzel) |
| Stadium giant | heavy condensed (Anton, Bebas Neue) | didone italic, very large | mono or grotesk, tiny, one corner |
| Rain, night | condensed, a little tracked | hand-painted or stencil | thin grotesk, wide tracking |
| Torn paper | grotesk bold in cut blocks | typewriter | hand-written, once |

**Size.** One line should be boss: the title at least four times the next line. Two sizes and one family are usually enough.
**Accents are ink.** Á, É and Ñ need room above. Measure ink to ink, never by line height: at least half the height of the
smaller capitals between lines. `typecheck.py` does this.
**Hairlines.** Didones lose their thin strokes on busy ground and at small size: use a lower optical size (`opsz`), or more weight.
**Into the scene.** Let one thing pass in front of a letter or behind it: cloud over the feet, a trumpet across, a head before
the O. Under 30 % of any letter, and never the part that tells it from another letter (the foot of an L makes it an I).
**Colour.** Take it from the light, not white: a large pale title counts as light in the light table.
**Small lines.** 4.5:1 against what is right behind them, 4 % of the width from the edge, 1.8 % of the height or more.
**Kern** the title by hand: round beside round goes closer, straight beside straight wider. L A, T O and A V are the usual gaps.

Fonts must have an open licence (OFL, Apache), sit in `assets/fonts` with that licence, and be in the ledger. PhotoCraft uses
installed fonts only: **ask the user before installing one**. The preview needs only the file. Type stays live text.
Check every round: `typecheck.py PROJECT RENDER.png`. Spelling is compared with the brief letter by letter.
