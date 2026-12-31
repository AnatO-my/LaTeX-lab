# Workbook

LaTeX-lab's modular `otscience` workbook pattern: `main.tex` is the combined
root, `setup.tex` is shared, and every module in `modules/` can also be built
on its own (`latexmk modules/01-foundations.tex` in this folder).

* Add a module: `texnew add module "Coordinate Systems"`
