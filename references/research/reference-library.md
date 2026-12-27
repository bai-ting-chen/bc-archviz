# Reference library


## RES_02 procedure

The Render Reference Library ("rrl") is a tagged library of professional architectural renders. Use it
before a look decision, for what RULES RES_02 assigns to it. It lives in a per-machine folder; ask if
it is in neither place below.

| Copy | Usual location | Search tool |
|---|---|---|
| master (the owner's machine) | `%USERPROFILE%\projects\render-reference-library` | `_tools/find_references.py` |
| published, view-only (everyone else) | wherever the office keeps `render-reference-library` | `library-files/data/find_references.py` |

### 1. Choose the way in

Search with the tool, never by browsing: opening images to find candidates is slow and fills the
context.

| The request gives | Do | Why |
|---|---|---|
| image names, or a picked-list file exported from the library page | `--resolve`, `--resolve-list` | An exact lookup that ignores every filter, so an image the user chose is found even when it is marked cinematic. It never guesses from part of a name. |
| a need in words (a scene condition, an element, a time of day) | plain words, with `field=value` terms to narrow | Words are read through the library's own aliases, and the tool says how it read each one. |
| a look the tags do not record (darkness, contrast, palette, mood) | a wide tag search with `--limit` raised to the whole match (it prints 10 by default), then rank the candidates by measuring the images (`scripts/review/image_statistics.py stats`) | Forcing such a word into a tag returns images that only share the word, and the first 10 are not a ranking. |
| a subject only, or a first visit | `--describe` | One call lists the fields, their values with counts, the aliases and the recorded sets. |

```
python find_references.py --describe
python find_references.py <plain words> [field=value ...] [--limit N]
python find_references.py <list field>=<value> <same field>=<other value> --any
python find_references.py --resolve <file name or company/file> [more names]
python find_references.py --resolve-list <picked list>.md
python find_references.py --used <plain words>
python find_references.py --set <set name>
```

Tell the user which way you took and what you searched for, so a wrong reading is caught before
the references are used.

### 2. Read what the tool answers

- `understood:` says how each word was read: as an alias, a tag, a name or a recorded use. A word it
  reports as not in the library has no images; report that instead of swapping in another meaning.
- Several values in one list field must all hold; `--any` needs one of them. It changes nothing
  between different fields or between plain words, which must always all hold.
- When little or nothing is found it prints the count without each term. Follow those `without ...`
  hints to widen. It also says how many more the two flags below would add; that is information, not advice.
- Results leave out images marked cinematic, which are stylised and mislead a realistic render, and
  match a material or floor only where it is large enough to set up a shader from (major).
  `--include-cinematic` and `--include-minor` lift those when the user asks.
- Images the owner starred or that served as a reference before come first, spread across the render
  companies. `--used` keeps only the second kind; `--set` gives a set the owner made a standard.

### 3. From shortlist to references

1. Narrow or widen until the count is workable. Put the candidates on one contact sheet, choose
   there, and open only the chosen few at full size. Thumbnails are enough for the sheet: `name.ext`
   has `_index_thumbs/name_ext.jpg` in its own folder (every dot becomes an underscore).
2. Name what each chosen image is a reference for. One image often serves several purposes, and the
   user decides per purpose.
3. Report the references used and their purpose. The library's owner decides which become recorded uses.

### 4. Recreating a reference

Solve its camera first, then balance lights region by region; global exposure is the last knob
because it hides which light is wrong ([reference-match.md](../scene/reference-match.md)).

### An older copy

A copy whose tool refuses plain words, `--describe` or `--resolve` predates them. Use `--values`,
`--values <field>` and `field=value` terms, which every copy supports, and tell the user the copy is
out of date. Look up an image the user named with `path=<file name> --include-cinematic`, one call
per name; without the flag a cinematic image is reported as not found. In a library without the
tool, grep its `library.jsonl` to the same shortlist; its `CLAUDE.md` is the tag reference.
