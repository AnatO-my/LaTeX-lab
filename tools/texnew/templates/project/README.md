# Project report / thesis

Built on LaTeX-lab's `otengineering` class with the `eee-report` option
(`oteeereport`: 14pt, double spacing, upper-case major headings, LIST OF
PLATES, IEEE references), plus `otreportpages` for the certification and
dedication pages. See `docs/EEE_REPORT.md` in LaTeX-lab.

* Add a chapter: `texnew add chapter "Literature Review"`
* Plates (photographs): `\begin{plate}...\caption{...}\end{plate}`
* Margins: `\oteeereportsetup{left=1.5in,right=1in}` in the preamble
