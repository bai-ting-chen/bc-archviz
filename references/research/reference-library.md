# Reference library


## RES_02 procedure

Profile the Render Reference Library slice before a look decision. It is a tagged image library in
a per-machine folder; ask if it is in neither place below.

| Copy | Usual location | Search tool |
|---|---|---|
| master (the owner's machine) | `%USERPROFILE%\projects\render-reference-library` | `_tools/find_references.py` |
| published, view-only (everyone else) | wherever the office keeps `render-reference-library` | `library-files/data/find_references.py` |

1. Search by tag with the tool, never by browsing: opening images to find candidates is slow and
   fills the context.
   ```
   python find_references.py --values                # the fields
   python find_references.py --values materials      # a field's values, with image counts
   python find_references.py space=interior light_dir=side materials=concrete-rough floor=timber
   python find_references.py features=streetscape time=dusk architect=snohetta --limit 6
   ```
   It prints full image paths with their tags, starred images (the owner's picks) first, spread
   across the render companies. It leaves out images marked cinematic, which are stylised and
   mislead a realistic render, and it matches a material or floor only where it is large enough to set up a
   shader from (major); `--include-cinematic` and `--include-minor` lift those when the user asks.
   A wrong field or value is refused with the closest valid ones, so correct the term and rerun.
2. Narrow or widen the terms until the count is small, then open only the 5-10 printed paths.
3. In a library without the tool, grep its `library.jsonl` to the same shortlist; its `CLAUDE.md`
   is the tag reference.

Recreating a reference: solve its camera first, then balance lights region by region;
global exposure is the last knob because it hides which light is wrong.
