# Contributing

Small, tested changes are welcome. Three things keep Zeuxis what it is:

1. **No generated pixels.** A model may measure (depth, normals, mattes). It may not draw. A change that adds an image model will be declined.
2. **Every picture has a source.** Any photo in a pull request needs its page, author and licence. No photos of real players, no crests, no sponsors.
3. **A check is never loosened to make something pass.** If a check is wrong, add the example that proves it to the tests, then fix the check.

Set up with `bash skills/compose/scripts/setup.sh`, then:

```
~/.zeuxis/venv/bin/python -m pip install pytest
~/.zeuxis/venv/bin/python -m pytest -q tests
claude plugin validate . --profile directory --strict
claude plugin eval . --no-publish --judge-model sonnet      # paid; the small default judge fails some correct answers
```

A new recipe starts from `skills/compose/recipes/TEMPLATE.md` and says "not yet tested on a finished poster" until one has been made with it.
Raise `version` in `.claude-plugin/plugin.json` with every release.
