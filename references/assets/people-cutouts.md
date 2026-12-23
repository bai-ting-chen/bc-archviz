# People cutouts
Use when: a photographed person is needed. Shared steps: index.md › From search to file. Next, fitting the person into the
render: `references/scene/people.md`.

Choose the person by the light in the photograph (`references/scene/people.md` §4 step 1), never by site.

| Site (`--site`) | People | Height |
|---|---|---|
| `cutoutpeople` | 30: couples, families, mixed ages and backgrounds; a third have their shadow as a layer | 3,800 px and up |
| `skalgubbar` | 400: everyday poses, mostly Scandinavian | 1,400–3,400 px |
| `xoio` | 112: 12 relightable multilight figures, 76 in winter clothes, 24 on skis | 2,000–3,400 px |
| `afrikut` | 126: African men, women and children. Those the site marks as AI-generated are left out; still check hands, faces and cloth at full size | 1,000–5,500 px |
| `nonscandinavia` | 154: varied people | 440–2,000 px |

- Search: `python scripts/assets/people_cutouts.py search <rows> "<pose or object>" [--site xoio]`. Titles name the pose
  ("walking", "umbrella"), never the light: judge that on the sheet. Nonscandinavia's titles are numbers, so list it
  without words. `INCOMPLETE` names a site that could not be searched.
- No thumbnail: Cutoutpeople's shadow-layer files (their titles describe them) and xoio (contact sheets on
  `xoio-air.de/2018/multlight-cutouts/`, `/2019/winter-people-cutout-collection/`, `/2021/winter-cutout-people-skiing/`).
- Fetch: `python scripts/assets/people_cutouts.py fetch <picks>`. It prints the person's height, which must be at least the
  height in the frame. A layered file arrives as one aligned PNG per layer.
