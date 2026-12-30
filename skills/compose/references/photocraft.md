# PhotoCraft

`comp.py build` writes the file; `scripts/pc.py` is the driver under it, for the few things done by hand. Tested on 0.24.6.
PhotoCraft (ArtCraft, MIT/Apache-2.0) is a separate, early program; this plugin is not affiliated with it.

- `from pc import PC; with PC(project) as d: d.x("command.id", **params)`. `photocraft-cli commands` lists over a thousand; `commands ID` shows one.
- Errors come as `PCError` with a clear reason. Paths are relative to the project; nothing outside it can be read.
- Every session is private to its project: several can run at once (four tested: 1 s, 32 MB each).
- New layers land above the active one. `with d.group("NAME")` gathers them. Give every layer a name a person understands.
- An adjustment made while a selection exists takes it as its mask.
- Type is live. Variable fonts take axes by name: `{"wght": 500, "opsz": 30}`.
- .pcraft is the master, .psd the copy. Read the warnings `save` returns and pass them on.

What `comp.py` makes: photos untouched at the bottom of each group, one Color Dodge layer per light clipped to each element, shade on Multiply,
finish on top, an empty group for the user's polish. To change light by hand: opacity of that light layer, or a mask on it.

If PhotoCraft lacks something, make that one layer in Python, place it as a named layer, and write a line in lessons.md.
