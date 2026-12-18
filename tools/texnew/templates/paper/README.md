# {{title}}

Paper by {{author}} in {{journal}} style.

```
texnew add section "Related work"   new section
texnew cite 10.1103/PhysRevB.xx.xxx  add a reference by DOI (BibTeX, as journals expect)
texnew build --open
texnew export --flat                one .tex with everything pasted in, plus the .bbl - what
                                    journals and arXiv ask for
```

Check the journal's author guide for the exact class options (for example `prb` vs `prl`,
`preprint` vs `reprint`): they are on the first line of main.tex.
