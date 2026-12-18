# {{title}}

{{course}} - {{session}}. Time allowed: {{duration}}.

## Layout

```
main.tex      cover: institution, course, time, total marks, instructions, grade table
questions/    one file per question, with marks on each part and its solution
figures/      diagrams
```

## Commands (run inside this folder)

```
texnew add question "Projectile motion"   new question with two marked parts and solutions
texnew move question 3 1                  reorder questions (numbers and marks update)
texnew build                              build/main.pdf - the question paper
texnew build --answers                    build/main-answers.pdf - the same paper with solutions
```

Marks go on the parts: `\part[4]`. A question without parts takes them itself: `\titledquestion{Title}[10]`.
The question totals, the total on the cover and the grade table add themselves up.
