<div align="center">

<img src=".claude-plugin/icon.png" alt="Zeuxis logo" width="120">

# Zeuxis

**Real photos in. One impossible picture out.**

A photo manipulation plugin for [Claude Code](https://code.claude.com/docs).<br>
Describe a poster and get a layered file made from real photographs, with no image generation.

[![Version](https://img.shields.io/badge/version-2.0.0-c9a227?style=flat-square)](https://github.com/Anurag7010/zeuxis/commits/main) [![Licence: MIT](https://img.shields.io/badge/code-MIT-1f3a6e?style=flat-square)](LICENSE) [![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-d97757?style=flat-square)](https://code.claude.com/docs) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org) [![Tested on macOS](https://img.shields.io/badge/tested_on-macOS-555?style=flat-square&logo=apple&logoColor=white)](#requirements)

[Quick start](#quick-start) · [Why](#why-i-made-it) · [How it works](#how-it-works) · [Showcase](#showcase-el-clásico) · [FAQ](#faq) · [Credits](docs/CREDITS.md)

<br>

<img src="docs/el-clasico.jpg" alt="Poster: Raphinha and Kylian Mbappé face each other in front of a sun breaking through clouds, inside a carved gilt frame. A painted Jupiter and a trumpeting winged figure fly in above them. The gold title EL CLÁSICO sinks into the cloud below." width="640">

<sub>Two football photos, two old paintings from the Rijksmuseum, a carved frame from the Met, four sky photos and a typeface. <a href="docs/CREDITS.md">Full credits</a></sub>

</div>

---

You describe a poster. Zeuxis finds the photos, cuts them out, puts them under one light, sets the type and gives you a layered file you can open and change.

- **Real material.** Every element is a photograph, a scan, a 3D render or paint. No image model draws anything.
- **One light.** Objects sit at different depths in one scene, so shadows, haze and glow agree.
- **Layers you can edit.** You get `.pcraft`, `.psd` and `.png` files with named layers. Each light has its own.
- **Sources on record.** The page, author and licence of every asset go into a ledger.
- **Notes in plain words.** "Too much light on the faces" turns one dial, and a script checks that nothing else moved.

## Quick start

**1. Install the plugin**

```bash
claude plugin install zeuxis --marketplace Anurag7010/zeuxis
```

<details>
<summary>On an older version of Claude Code</summary>

```bash
claude plugin marketplace add Anurag7010/zeuxis
claude plugin install zeuxis@anurag-zeuxis
```

</details>

**2. Ask for a poster** in a new Claude Code session

```text
/zeuxis:compose a marble head as a giant behind a small stadium at night, title STILL WATCHING
```

**3. Pick a direction.** It shows you a rough version with three options for the type, and carries on once you've chosen.

> [!NOTE]
> The first poster asks before it sets up its tools in `~/.zeuxis` (about 0.7 GB). If you have your own photos, name the files. For a real player or anyone well known you have to bring the photo yourself, and Zeuxis tells you the size, angle and light it needs.

### Requirements

| You need | Version or note |
|---|---|
| **Claude Code** | 2.1.292 or later |
| **Python** | 3.10 or later |
| **[PhotoCraft](https://github.com/storytold/photocraft/releases)** | Writes the layered file |
| **Computer** | Built and tested on a Mac with 8 GB of memory. Other systems are untested |

## Why I made it

A composite poster is slow to make by hand. Most of the time goes into the dull parts: finding a photo that is large enough, tracing hair, working out why the cutout still looks stuck on, then redoing half of it because someone wants the light a bit lower.

An image generator skips all of that and brings its own trouble. The face is almost the player. The crest is almost the crest. You can't say where any of it came from, and asking for a softer light often gets you a different picture.

| | By hand | Image generator | **Zeuxis** |
|---|---|---|---|
| **Faces, kits, crests** | Real, because they are photos | Often drawn from memory, and slightly wrong | Stay as photographed. Only light, colour and grain change |
| **Sources** | You keep your own list, or forget to | Usually unknown | Recorded for every asset |
| **Finding material** | Hours of tabs | Not needed | Searches museums, NASA, Wikimedia Commons, Poly Haven and others |
| **Light that agrees** | Painted by eye, one layer at a time | Often convincing, hard to adjust | One light in one scene |
| **"A bit less light on the faces"** | Find the right five layers | A new picture, with other things changed too | One dial |
| **Text** | Full control | Accents and spacing often break | Real fonts, checked for accents, spacing and contrast |
| **Result** | A layered file | Usually one flat image | `.pcraft`, `.psd` and `.png` |

Zeuxis isn't better than a good designer. It does the slow parts and leaves the judgement, and the last few per cent, to a person.

## How it works

<p align="center">
<img src="docs/build-up.webp" alt="Four steps: the sky with the sun, then the frame and clouds, then the two players, then the painted figures and the title." width="100%">
</p>

| Step | What happens |
|---|---|
| **1. Idea** | It writes the idea down in one sentence and picks a recipe |
| **2. Photos** | It searches open collections and records where each photo came from. If a file is too small, it says so |
| **3. Cuts** | It traces the subjects, mattes the hair and compares each edge with the original photo |
| **4. Rough version** | It builds the scene and shows you three directions for the type. You choose |
| **5. Detail** | It adds shadows where objects touch, cloud in front of the letters and grain over everything |
| **6. Checks** | Scripts look for seams, stray bits, wrong grain and unreadable letters. Four critics who haven't been told the idea look at it too |
| **7. File** | It builds the layers and compares the result with the version you approved |

### One light for everything

<p align="center">
<img src="docs/one-light.webp" alt="Left: the whole scene as grey shapes lit by a single lamp in the middle. Right: the finished poster with the same light." width="82%">
</p>

Bad composites usually fail on light. Zeuxis turns every cutout into a rough 3D shape, gives it a place in depth and lights the lot with one lamp. You can look at that in plain grey, as on the left, before any colour gets in the way. If the light doesn't work there, it won't work in the poster.

### Three directions for the type

<p align="center">
<img src="docs/type-directions.webp" alt="The same title in upright Bodoni, in heavy Anton and in Bodoni italic." width="100%">
<br><sub>The first one won.</sub>
</p>

### You talk, it adjusts

> *"the lighting on both men faces is too harsh, too bright on the edges"*

<p align="center">
<img src="docs/one-note.webp" alt="Two pairs of face crops. In the first of each pair the edge of the face glows. In the second the light is soft." width="100%">
<br><sub>Before and after that note, for each player.</sub>
</p>

The critics had asked for that harder light. They were wrong, and the skill now says in writing that your eye outranks theirs.

## Showcase: El Clásico

The same idea, three times.

<table>
<tr>
<th width="33%">Version 1</th>
<th width="33%">Version 2</th>
<th width="33%">Version 3</th>
</tr>
<tr>
<td><img src="docs/el-clasico-v1.jpg" alt="Version 1: a crowded frame with many painted figures, a stadium and a date"></td>
<td><img src="docs/el-clasico-v2.jpg" alt="Version 2: two players in an oval frame over a grey-blue sky"></td>
<td><img src="docs/el-clasico-v3.jpg" alt="Version 3: the finished poster"></td>
</tr>
<tr>
<td valign="top">Made with the older skill Zeuxis replaces. Good energy, but seven painted figures, a stadium and a lot of small text all want attention, and most of it is brown.</td>
<td valign="top">The first run of Zeuxis. The light is cleaner and the picture is calmer. It is also flat: the players sit behind a strip of cloud and the title floats.</td>
<td valign="top">Two figures instead of seven. Gold against deep blue, bodies that lean into the picture, and a title that sinks into the cloud.</td>
</tr>
</table>

In side-by-side votes with the order swapped, the AI critics picked version 3 over both earlier ones every time.

## Recipes

A recipe holds the composition, light, sources and usual mistakes for one kind of poster. You don't have to pick one. Zeuxis chooses from your idea, and tells you when it's on new ground.

| Recipe | For | Status |
|---|---|---|
| [Baroque ceiling](skills/compose/recipes/baroque-ceiling.md) | Rivals in a gilded frame, clouds, painted figures | Tested |
| [Stadium giant](skills/compose/recipes/stadium-giant.md) | One huge figure over a stadium or a city | Built once, finish still rough |
| [Rain and floodlights](skills/compose/recipes/rain-floodlights.md) | Night, rain, action | Built once, finish still rough |
| [Torn paper](skills/compose/recipes/torn-paper.md) | Cut-outs, flat colour | Untested |
| [Double exposure](skills/compose/recipes/double-exposure.md) | One picture inside another | Untested |
| [Statue](skills/compose/recipes/statue.md) | A living person as a monument | Untested |

## What it won't do

- Generate, extend or upscale a picture with an image model. The models it uses only measure depth and edges.
- Reshape or repaint a face, body or kit, or redraw a crest or sponsor.
- Download photos of real players, pick a photo with an unclear licence, or go round a site's limits. Photos you bring yourself are listed as "not cleared" until you clear them.

## FAQ

<details>
<summary><b>How long does a poster take to render?</b></summary>
<br>

On a Mac with 8 GB of memory, a poster with 34 elements previews in about 12 seconds and builds in about a minute. It uses up to 1.8 GB of memory, and the layered files take about 0.7 GB of disk.

</details>

<details>
<summary><b>Can I trust the automatic checks?</b></summary>
<br>

Not completely. In a set of nine known bad cuts, the cutout check caught seven. Look at the edges yourself.

</details>

<details>
<summary><b>Can I publish what I make?</b></summary>
<br>

That depends on the photos. `find.py PROJECT credits` lists who you have to credit. CC BY-SA also asks you to share the poster under the same licence. Photos you brought yourself are yours to clear.

</details>

<details>
<summary><b>Can I work on several posters at once?</b></summary>
<br>

Yes, in up to four sessions. Each poster gets its own folder.

</details>

<details>
<summary><b>Where does the name come from?</b></summary>
<br>

From a Greek painter who was asked for a picture of Helen of Troy around 400 BC. He couldn't find one model who was good enough, so he took the best features of five.

</details>

## Contributing

Small, tested changes are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has the setup and the three rules. If something breaks, [open an issue](https://github.com/Anurag7010/zeuxis/issues) with the command and the picture.

## Licence and credits

The code is under the [MIT licence](LICENSE). The pictures are not: each part keeps the licence of its source, listed in [docs/CREDITS.md](docs/CREDITS.md).

Zeuxis runs on [PhotoCraft](https://github.com/storytold/photocraft), with depth from Depth Anything V2 Small and mattes from ViTMatte. It isn't affiliated with PhotoCraft, Adobe or Anthropic. The El Clásico posters are fan edits, not connected with or endorsed by the players, FC Barcelona, Real Madrid, LaLiga or any sponsor.
