# Visual field study: learn the real thing from many photographs

Use when: the user asks for a visual field study, or something is to be built that [capabilities.md](../scene/capabilities.md) does not list as proven (RULES RES_03): a material, a plant,
weather, furniture, people. It gives the rules of how the real thing looks; how light makes it so and which method builds it: research-loop.md.

A few chosen pictures show what a thing can look like. Many show what is usual, what only some have, and what never happens. That is what a render
gets wrong first, and what the user sees at once.

## Where findings go
**Look in the topic's own page first;** what was learned once is not studied again. So far: lying snow in `references/scene/environment/snow.md`
and `references/materials/vegetation/tree-snow.md`, bark in `references/materials/vegetation/tree-bark.md`, weathering steel in
`references/materials/metal/metal.md`, snow that clings to walls and rails in `references/scene/environment/snow-fall.md`, cracked tiles in
`references/materials/modular/breakage.md`.

**Generic findings go into the topic's section, scene-specific ones stay in the study** (user, 2026-12-26). A rule that holds in any scene is
written into the page a reader of that topic already uses, in that page's own voice, once. What was true of one scene, view, asset or set of
photographs stays in that study's records. The skill has no folder of field studies.

**The photographs are only borrowed** (user, 2026-12-24): no photo library anywhere, since it takes space and does not sync between machines. They stay
in the study's folder while the study runs and are deleted at its end.

**A field study is case by case** (user, 2026-12-26): each study gathers and judges its own photographs, and they belong to that study alone. The skill
keeps the method and the rules learned, in words. No skill page refers to a specific image of a field study: no link, file name, photo id or list
number, and no table keyed on them. Write what is seen ("one thick continuous mass covering a bough"), not where it was seen. A later study that needs
photographs to check against searches its own (step 3). `scripts/workflow/structure_check.py` reports a link to a photograph's page.

## Steps

### 1. Questions first
Write them down before the first search, so that every sheet is read for the same things:
- What changes across the whole, from end to end, and what causes it?
- Sizes, and above all their ratios: part to whole, pattern to part.
- Joints, edges, corners: what happens where two parts meet?
- Relief: how deep, how sharp, how much of it shows in the outline?
- Colour and shine: how far do they vary, on one piece and between pieces?
- Wear, dirt, growth: where, from what cause, where never?
- What does the eye read near by, at mid distance, from far away?
- What gives away a computer picture of it? Look at a dozen previews in shops for 3D models; they are not counted.
- Which cases break each rule?

### 2. How many
| Subject | Photographs |
|---|---|
| a simple material, one product | 200 to 400 |
| a material that ages, a building part, a kind of weather | 400 to 1,000 |
| living things, and whatever differs from one to the next | thousands |

The numbers count **usable** photographs. Of what a search brings, a quarter to three quarters show nothing useful, so collect two to four times as many.

One study of trees: 5,650 photographs of about 5,000 trees by two lookers in seven and a half hours; the first rules stood after 300. Before a study of
more than about 300 tell the user the number and the time and wait for their word.

### 3. Collect
`$P` is `scripts/research/visual_field_study/`; run its scripts with the host Python of [machine-setup.md](../workflow/machine-setup.md). One folder for each study,
`<study>/_wip/visual-field-study-<subject>/`.
```
python $P/collect_photos.py categories "cor-ten steel"
python $P/collect_photos.py <folder> claude commons 'deepcat:"COR-TEN-Steel buildings"' 60
python $P/record_looks.py <folder> drop claude commons "<search>"      a search that missed, by its titles
```
| Source | Good for | Search |
|---|---|---|
| `commons` | everything built, landscapes, products | `deepcat:"<category>"` for a category and all below it, in random order, or with a word added. Plain words find every building that is mentioned beside them. Try the subject's other names in `categories` (corten, cor-ten, weathering steel) |
| `inaturalist`, `gbif` | living things, with place and date | scientific name |
| `openverse` | materials, streets, interiors | words that people use for it ("corten", not "weathering steel"); about ten searches a day of 20 photographs |

- **Spread the searches:** climates, ages, makers, near and far, dry and wet, good and neglected. One search gives one kind of picture. But ask
  each for many (50 or more): every search counts against the service's limit, and fifteen small ones closed Commons for the day.
- Read the titles that are printed, and take back at once what missed.
- The scripts wait between requests and as long as a service asks. **Never get round a limit, a block or a check for robots:** another source, or another
  day. They send a generic client name; put nothing about the user or the project into a search. For what is built, only Commons and Openverse
  apply: with both closed, study what you have, go on another day, or ask the user for photographs and for makers' pages of finished work.
- One script at a time: all of them write `photos.csv`.
- **Ordinary photographs carry no scale.** Look early for a data set of known size (trunks with their girth, samples with a ruler) and propose it to the user with
  link, licence and size.

**Stop at the research gate (RULES GAT_01), also for a small study:** show the questions, the searches with what they brought, one sheet, and what is still
missing. The user may add photographs and links. Then look.

### 4. Two looks, apart
Two lookers who share no photograph: Claude and Codex, if the ai-work-modes skill is installed; otherwise a fresh subagent. The list gives an image to one
looker only. **Each writes its findings to a file before it sees anything of the other's:** `findings-<looker>.md`. Give the second one the questions,
its own sheets and what step 5 asks of a looker, never your notes or renders. If it cannot run the scripts, you record for it: which photographs were useless,
their light, and first of all you fetch the ones it wants to see large, before it writes.

### 5. Look, sheet by sheet
```
python $P/build_sheets.py <folder> claude 2                       two sheets of 24
python $P/build_sheets.py <folder> claude 1 6                     six on a sheet, for whole subjects
python $P/record_looks.py <folder> seen claude-001 13 14          looked at; 13 and 14 are useless: they answer none of the questions
python $P/record_looks.py <folder> large 5 8                      fetch at full size, open them, then:
python $P/record_looks.py <folder> opened 5 8
```
- **Open every sheet and read it against the questions.** A sheet nobody opened is not `seen`. Open about one photograph in ten at full size: relief, edges and
  wear do not show on a preview.
- Write each statement with its photograph numbers and what it is: **measured** in the photograph, **observed** on many, or **guess**. Photographs carry no
  scale: a size in centimetres is a guess unless something of known size stands beside it; ratios can be measured,
  and light and dark of a place with `scripts/review/image_statistics.py patch`. A width of a few pixels is what the photograph can show, not a limit
  for the thing.
- **Note the light** (`light "overcast wet" 5 8`) before a word about colour. Warm low sun colours everything; such photographs serve for structure
  or state only, never as a colour target.
- Note what they show (`view whole 5`, `view joint 8`): the list outlives the pictures, and later somebody needs all joints.
- What seems a rule may be two things counted as one (in the study of trees, moss was first counted as a kind of bark). Look for the exception.
- Few useful ones on a sheet: the search is wrong, change it.
- The first hundreds show the kinds of thing and the general rules. After that search **by question**, not by variety: all joints, all feet, all wet ones.
- 24 on a sheet are too small to count on. Count by eye on a large photograph, on an enlarged strip; a count by lightness read about twice as many as the eye.

### 6. When to stop
When 300 more photographs, chosen to break the rules, change none (100 for a simple material). Say so, with the counts. Whatever ends before that is
called "first rules", in its title too.

### 7. Bring the two together
1. Exchange the findings, in a large study after the first few hundred each, not only at the end. Each looks for photographs that contradict the other's:
   in the study of trees this challenge changed more rules than another thousand photographs did.
2. Settle every objection by opening those photographs again: who was right, and what the rule says now. Keep the table in `comparison.md`, with what stays
   open. A judgement that changes: `record_looks.py <folder> verdict usable 118`.

### 8. Result
- **`rules.md`, about 1,000 words:** the rules in the order in which the eye notices them, each with its evidence, how to check it on a render, and its exceptions;
  the few numbers that one case sets for itself; at most twelve questions for judging a render.
- **The clean set:** `record_looks.py <folder> keep 5 8 ...` puts photographs into `kept/` with page, author and licence: six to ten in the light of the
  later render, overcast if that is open, for every later comparison and as the real control of the neutral check; and those on which a settled
  objection rests.
- **The counts,** as `record_looks.py <folder> counts` prints them, also when they are below the plan. A subject is counted once for each page; several pages may show the same
  object, so say "at most".
- Show the user the rules, the counts and the clean set before anything is built.
- **Last of all,** when every objection is settled and the user has seen the result: the generic rules go into the topic's own page, by "Where
  findings go" above, and that page is named there. Then delete the study's folder with all photographs, `kept/` too.

## Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Most of a sheet shows something else | plain words, or a category that holds whole buildings and people | `deepcat:` with a narrower category; `drop` by the titles |
| `0 new` | the category has another name, the words find nothing, or everything found is on the list | look the name up with `categories`; other words |
| A state of a thing brings nothing useful (a thin cover, a walked path) | it has no category of its own, and plain words find pages that only mention it: 81 rows for two snow states were buildings without snow, satellite images and book scans | look every category name up with `categories` before the run, since a guessed name costs a search and brings 0; take the broad category and find the state while looking |
| `keeps refusing`, `asks to wait … hours` | the service's limit | another source, or another day |
| Certificate errors though the site opens in a browser | Python finds no certificate bundle | set `SSL_CERT_FILE` to the file `python -c "import certifi; print(certifi.where())"` names |
| Good-looking finds that are another material (glass or concrete under "cracked tile"), or a collage | the search goes by words | name the material of each before counting; what is not the subject may serve for form only |
| The same object again and again | one famous piece on many pages | narrower categories; both lookers may see it, but say so in the counts |
| Rules that fit every photograph and help nobody | no numbers, no exceptions | ratios, and photographs that break the rule |
