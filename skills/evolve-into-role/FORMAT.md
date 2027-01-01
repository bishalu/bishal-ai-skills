# Format card

Each kind of emphasis has one job, so the reader learns it once. A mark with no job here comes off.

| Mark | Its one job | Never |
|---|---|---|
| **Bold** | Structure: name, headings, employers, skill labels, titles. In a bullet: the strongest number or name | More than one in a bullet, or more than about half the bullets. Descriptive phrases |
| *Italic* | Convention: journal names and species, such as *Nature* and *E. coli* | Emphasis, whole sentences, job titles |
| Underline | Nothing. Links are clickable without it | Anywhere |
| Capitals | Section headings | Anything else, apart from acronyms |
| Colour | The header band, and one dark shade for structure | Body text, a second accent, or carrying meaning alone: it must survive a grey printer |
| Monospace | Dates, places and project links in the right column | Body text |

**The skim test.** Read only what is marked, top to bottom, for ten seconds. It should say who this is, where they worked, and three or four
reasons to interview them.

## The header band

Each application gets a band behind the name, role and contact lines in that company's colours. It is on the `header:` line of the variant in
`content.md`:

`header: ground #101828, name #ffffff, role #7cc4ff, text #dde3ea, ink #1d3557, rule #c3ccd6`

1. Open the company's own site: take a screenshot, and read the colours from its stylesheet rather than guessing from the picture.
2. `ground` is its darkest brand colour, `role` its accent, `name` and `text` its light tones, `ink` a dark brand shade for headings on white,
   `rule` a pale one. The build stops when any text falls under 4.5:1 contrast.
3. Keep it short, about a tenth of page 1, with no bright rule under it: a line that carries no information should not be the loudest mark.
4. **Colours only.** Its logo, name, slogan, typeface and layout stay its own: the page should feel at home beside the site, never look issued by it.
5. The text stays live, in the same order as the plain header, because application software reads it first.

**Leave the band off** when the application asks for plain text, when the field is conservative (law, government, many hospitals), when the
company has no clear colours, or when a recruiter will send the resume to several companies. The plain header is the default there.
