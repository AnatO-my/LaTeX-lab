# texnew: starting and managing LaTeX-lab documents

`texnew` is a command-line tool in `tools/texnew/` that creates a project folder
from a template, keeps it linked to LaTeX-lab, and handles the routine work
around it: adding chapters, figures, references and kits, building, checking,
reorganising and exporting. It needs Python 3 and MiKTeX (or TeX Live); it has
no Python dependencies.

## Install

Run once, from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File tools\texnew\install.ps1
```

This puts `tools\texnew` on your user `PATH` (ahead of any older copy of
texnew) so `texnew` works in any new terminal. Nothing is copied: texnew runs
from the repository, so pulling LaTeX-lab updates it too.

## How a project stays linked to LaTeX-lab

A project's `.latexmkrc` adds LaTeX-lab's `src/classes` and `src/packages` to
`TEXINPUTS`, as `templates/otbook-project/` does by hand. texnew writes the
LaTeX-lab path into it when the project is created; the `LATEX_LAB_ROOT`
environment variable overrides it. The project folder itself never contains
copies of the OT classes, so improvements to LaTeX-lab reach every project.

Each project records the LaTeX-lab commit it was created with, in
`.texnew.json`:

* `texnew status` shows it and warns when LaTeX-lab has changed since.
* After rebuilding and checking the PDF, `texnew lab --record` records the
  current commit, for example when an edition is finished.
* `texnew lab` prints the LaTeX-lab path, branch and commit, and lists its
  classes and packages.

`texnew export` makes a zip that builds anywhere, including Overleaf: it builds
the project, reads which LaTeX-lab classes and packages the build used (from
`build/main.fls`) and puts copies of them beside `main.tex`, with a
`LATEX-LAB.txt` note naming the commit. Where LaTeX-lab is missing, the
project's `.latexmkrc` sees that note and uses the bundled files.

## Templates

`texnew list` shows them all. Each is built from the matching LaTeX-lab
starter, so a new project looks exactly like the starter.

| Template | Built on | `texnew add` |
| --- | --- | --- |
| `notes` (`note`) | `studentnotes` | section |
| `science` | `otscience`, `otbib` | section |
| `book` | `otbook` (the `templates/otbook-project` layout) | chapter, appendix |
| `engineering` | `otengineering` | section |
| `quiz` | `physicsquiz` | question |
| `workbook` | `otscience` modular workbook | module |
| `project` (`thesis`, `fyp`) | `otengineering[eee-report]`, `otreportpages` | chapter, appendix, abbr, symbol |
| `itreport` (`siwes`) | `otengineering[eee-report]`, `otreportpages`, `otsiwes` | chapter, appendix, abbr, symbol |
| `document` (`report`) | `otscience`, `otbib` | section, appendix |
| `labreport` | `otscience`, `otbib`, `otplots` | section |
| `assignment` | `otscience`, `otpractice` | question |
| `exam` | `exam` class, `otcolors`, `otemphasis` | question |
| `cheatsheet` | `extarticle`, `otcore`, `otcheatsheet` | card |
| `cornell` | `article`, `otcore`, `otcornell` | lecture |
| `journal` | `article`, `otcore`, `otjournal`, `otdeco` | entry |
| `planner` | `article`, `otcore`, `otplanner` | deadline |
| `cv` | `article`, `otcore`, `otcv` | |
| `letter` | KOMA `scrlttr2`, `otcolors` | |
| `poster` | `tikzposter`, `otposter-theme` | |
| `paper` | REVTeX, `elsarticle`, `IEEEtran` or `amsart`; `otnotation[noemphasis]` | section |
| `slides` | `beamer`, `beamerthemeot` | section |

Every template also takes `texnew add figure`, `add table` (optionally
`--from data.csv`) and `add kit`; page documents take `add cover`. `add table`
loads `booktabs` if the project does not; in a letter or poster the table has no number. In a letter the
figure has none either.

Versions from one source:

* `texnew build --variant student` (also `teacher`, `solutions`, `answerkey`)
  builds a `physicsquiz` paper into `build/main-<variant>.pdf`.
* `texnew build --answers` adds the solutions to an `exam`.
* `texnew build --handout` prints `slides` four to a page.

## Kits

`texnew add kit <name>` adds the `\usepackage` and setup lines for a subject
and copies an example file to `examples/kit-<name>.tex`. Every extra is opt-in,
so documents that do not ask for one are unchanged.

| Kit | Lines added | Gives |
| --- | --- | --- |
| `physics` | `otphysics`, `\otphysicssetup{feynman}` | Feynman diagrams, `\otpercenterror` |
| `electronics` | `otcircuits`, `\otcircuitssetup{timing, kmap}` | OT circuits, timing diagrams, Karnaugh maps |
| `chemistry` | `\usepackage[mo]{otchem}` | `\ce`, `\chemfig`, MO diagrams, `otreaction` |
| `maths` | `otmath`, `\otmathsetup{diagrams, euclide}` | commutative diagrams, geometry; add `nicematrix` to the setup for annotated matrices (needs LaTeX 2026-06-01 or newer) |
| `code` | `otcode`, `\otcodesetup{pseudocode}` | code boxes, `algorithmic` pseudocode |
| `minted` | `otcode`, `\otcodesetup{minted, pseudocode}` | Pygments highlighting (needs Python and shell escape) |
| `data` | `otplots`, `\otplotssetup{tables}` | `\otcsvtable`, fitted lines |

## Decorations

`otdeco` is opt-in. `texnew new ... --palette sky --paper dots` or
`texnew style palette=sky paper=dots` loads it and sets its options;
`texnew add cover` (or `new ... --cover`) adds the pastel cover page.
`texnew palettes --preview` draws a cover in every palette. Fonts, headings and
spacing stay with the class.

## Other commands

| Command | Does |
| --- | --- |
| `texnew status` | word counts, TODOs, missing citations and labels, PDF state, LaTeX-lab commit |
| `texnew check` | duplicate or unused labels, missing images, uncited or incomplete references, overfull lines |
| `texnew lint`, `texnew fmt` | `chktex` suggestions; `latexindent` tidying |
| `texnew diff [tag]` | a marked-up PDF of the changes since a commit, tag or export (`latexdiff`) |
| `texnew cite <DOI or arXiv id>` | adds a BibTeX entry to the project's bibliography |
| `texnew parts`, `move`, `rename`, `remove` | reorder or retitle chapters, sections, modules, ... |
| `texnew engine lualatex` | switches the project's engine |
| `texnew accessible archive` | PDF/A output; `on` asks for a tagged PDF where the LaTeX kernel supports it |
| `texnew projects`, `open`, `export`, `sync`, `macros`, `config` | as before |

`texnew <command> -h` describes each command.

## Projects made by texnew 2.x and 3.0

Those projects use their own copy of the earlier `texnew` class and
`texnew-deco.sty`, not LaTeX-lab. They keep building unchanged, and the merged
texnew still handles them: `style`, `add cover`, `add kit` and `sync` use the
files kept in `tools/texnew/legacy/`. To move such a project to LaTeX-lab,
create a new project from the matching template and copy the content across.

## Files

```text
tools/texnew/
  texnew.py            the tool
  texnew.cmd, texnew   launchers for Windows and macOS/Linux
  install.ps1          puts tools/texnew on PATH
  templates/           one folder per template (template.json describes it)
    _common/           .latexmkrc, .gitignore and VS Code settings for every project
    _shared/           mymacros.sty, your shared macros' starting point
  kits/                examples copied by `texnew add kit`
  legacy/              texnew 3.0 class files, for projects made before the merge
```

Your own templates go in `~/.texnew/templates/` (`texnew copy-template`) and
override the built-in ones of the same name.

Tests: `tests/run_texnew_tests.ps1` (suite `texnew` in `tests/run_all_tests.ps1`).
