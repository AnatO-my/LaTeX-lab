# {{title}}

Slides by {{author}}, {{date}}.

## Layout

```
main.tex       title slide, outline, closing slide - compile this one
preamble.tex   theme (Madrid, 16:9) and packages
sections/      one file per section, each holding its frames
figures/       images
refs.bib       references
```

## Commands (run inside this folder)

```
texnew add section "Results"     new section file with a first frame
texnew move section 3 2          reorder sections
texnew build --open              compile and open the PDF
texnew build --handout           build/main-handout.pdf: 4 slides per A4 page, no animations
```

The theme is LaTeX-lab's `\usetheme{ot}` (in preamble.tex): OT colours, section divider slides and a progress bar. `\usetheme[sectionpages=false]{ot}` drops the dividers; `\usetheme{Madrid}` gives a classic look.
