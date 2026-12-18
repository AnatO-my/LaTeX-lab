# {{title}}

A0 poster by {{author}}, {{institution}}.

- Columns: `\column{0.5}` widths add up to 1. Blocks: `\block{Title}{content}`.
- Figures: `\begin{tikzfigure}[caption] \includegraphics[width=0.9\linewidth]{name} \end{tikzfigure}`
- The QR code points to the link you gave; change it at the bottom of main.tex.
- A1 instead of A0: change `a0paper` to `a1paper` on the first line.

```
texnew build --open
```
