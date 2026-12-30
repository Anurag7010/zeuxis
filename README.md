# Zeuxis

**Photo manipulation for Claude Code**

*Real photos in. One impossible picture out.*

![Poster: Raphinha and Kylian Mbappé face each other in front of a sun breaking through clouds, inside a carved gilt frame. A painted Jupiter and a trumpeting winged figure fly in above them. The gold title EL CLÁSICO sinks into the cloud below.](docs/el-clasico.jpg)

You describe a poster. Zeuxis finds the photos, cuts them out, puts them under one light, sets the type and gives you a layered file you can open and change. It never calls an image generator.

The poster above is two football photos, two old paintings from the Rijksmuseum, a carved frame from the Met, four sky photos and a typeface. [All of them are credited](docs/CREDITS.md).

The name comes from a Greek painter who was asked for a picture of Helen of Troy around 400 BC. He couldn't find one model who was good enough, so he took the best features of five.

## Why I made it

A composite poster is slow to make by hand. Most of the time goes into the dull parts: finding a photo that is large enough, tracing hair, working out why the cutout still looks stuck on, then redoing half of it because someone wants the light a bit lower.

An image generator skips all of that and brings its own trouble. The face is almost the player. The crest is almost the crest. You can't say where any of it came from, and asking for a softer light often gets you a different picture.

| The problem | By hand | Image generator | Zeuxis |
|---|---|---|---|
| Faces, kits and crests | Real, because they are photos | Often drawn from memory, and slightly wrong | Stay as photographed. Only light, colour and grain change |
| Where it came from | You keep your own list, or forget to | Usually unknown | Page, author and licence of every asset go into a ledger |
| Finding material | Hours of tabs | Not needed | Searches museums, NASA, Wikimedia Commons, Poly Haven and others, and ranks what fits |
| Light that agrees | Painted by eye, one layer at a time | Often convincing, hard to adjust | One light in one scene. Everything has a depth, so shadows and glow follow it |
| "A bit less light on the faces" | Find the right five layers | A new picture, with other things changed too | One dial. A script then checks that nothing else moved |
| Text | Full control | Accents and spacing often break | Real fonts, checked for accents, spacing and contrast |
| What you get | A layered file | Usually one flat image | `.pcraft`, `.psd` and `.png`, with named layers |

Zeuxis isn't better than a good designer. It does the slow parts and leaves the judgement, and the last few per cent, to a person.

## One light for everything

![Left: the whole scene as grey shapes lit by a single lamp in the middle. Right: the finished poster with the same light.](docs/one-light.jpg)

Bad composites usually fail on light. Zeuxis turns every cutout into a rough 3D shape, gives it a place in depth and lights the lot with one lamp. You can look at that in plain grey, as on the left, before any colour gets in the way. If the light doesn't work there, it won't work in the poster.

## How a poster comes together

![Four steps: the sky with the sun, then the frame and clouds, then the two players, then the painted figures and the title.](docs/build-up.jpg)

1. It writes the idea down in one sentence and picks a recipe.
2. It searches for photos and records where each one came from. If a file is too small, it says so.
3. It traces the subjects, mattes the hair and compares each edge with the original photo.
4. It builds the scene and shows you a rough version with three directions for the type. You choose.
5. It adds the small things: shadows where objects touch, cloud in front of the letters, grain over everything.
6. Scripts look for seams, stray bits, wrong grain and unreadable letters. Four critics who haven't been told the idea look at it too.
7. It builds the layered file and compares it with the version you approved.

![The same title in upright Bodoni, in heavy Anton and in Bodoni italic.](docs/type-directions.jpg)

*The three directions for this poster. The first one won.*

## You talk, it adjusts

![Two pairs of face crops. In the first of each pair the edge of the face glows. In the second the light is soft.](docs/one-note.jpg)

*The note was "the lighting on both men faces is too harsh, too bright on the edges". Before and after, for each player.*

The critics had asked for that harder light. They were wrong, and the skill now says in writing that your eye outranks theirs.

## Three goes at El Clásico

| Version 1 | Version 2 | Version 3 |
|---|---|---|
| ![Version 1: a crowded frame with many painted figures, a stadium and a date](docs/el-clasico-v1.jpg) | ![Version 2: two players in an oval frame over a grey-blue sky](docs/el-clasico-v2.jpg) | ![Version 3: the finished poster](docs/el-clasico-v3.jpg) |
| Made with the older skill Zeuxis replaces. Good energy, but seven painted figures, a stadium and a lot of small text all want attention, and most of it is brown. | The first run of Zeuxis. The light is cleaner and the picture is calmer. It is also flat: the players sit behind a strip of cloud and the title floats. | Two figures instead of seven. Gold against deep blue, bodies that lean into the picture, and a title that sinks into the cloud. |

In side-by-side votes with the order swapped, the AI critics picked version 3 over both earlier ones every time.

## Install

You need [Claude Code](https://code.claude.com/docs) 2.1.292 or later, Python 3.10 or later, and [PhotoCraft](https://github.com/storytold/photocraft/releases) for the layered file. In your shell:

```
claude plugin install zeuxis --marketplace Anurag7010/zeuxis
```

On an older version, in two steps:

```
claude plugin marketplace add Anurag7010/zeuxis
claude plugin install zeuxis@anurag-zeuxis
```

The first poster asks before it sets up its tools in `~/.zeuxis` (about 0.7 GB).

## Your first poster

```
/zeuxis:compose a marble head as a giant behind a small stadium at night, title STILL WATCHING
```

If you have your own photos, name the files. For a real player or anyone well known you have to bring the photo yourself. Zeuxis tells you the size, angle and light it needs.

## What it won't do

- Generate, extend or upscale a picture with an image model. The models it uses only measure depth and edges.
- Reshape or repaint a face, body or kit, or redraw a crest or sponsor.
- Download photos of real players, pick a photo with an unclear licence, or go round a site's limits. Photos you bring yourself are listed as "not cleared" until you clear them.

## Good to know

- I built and tested it on a Mac with 8 GB of memory. Other systems are untested. There, a poster with 34 elements previews in about 12 seconds, builds in about a minute and uses up to 1.8 GB of memory. The layered files take about 0.7 GB of disk.
- Three of the six recipes are marked "untested". That means nobody has finished a poster with them yet.
- The cutout check misses things. In a set of nine known bad cuts it caught seven, so look at the edges yourself.
- You can work on several posters at once, up to four sessions, each in its own folder.
- Some sources ask for credit, and CC BY-SA asks you to share the poster under the same licence. `find.py PROJECT credits` lists what you owe.

## Credits

Every photo, painting and font in the pictures on this page is listed in [docs/CREDITS.md](docs/CREDITS.md). The El Clásico posters are fan edits, not connected with or endorsed by the players, FC Barcelona, Real Madrid, LaLiga or any sponsor.

Zeuxis runs on [PhotoCraft](https://github.com/storytold/photocraft). It isn't affiliated with PhotoCraft, Adobe or Anthropic. Depth comes from Depth Anything V2 Small and mattes from ViTMatte.

The code is under the [MIT licence](LICENSE). The pictures are not: each part keeps the licence of its source.

Want to help? See [CONTRIBUTING.md](CONTRIBUTING.md).
