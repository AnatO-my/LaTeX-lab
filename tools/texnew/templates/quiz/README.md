# Quiz bank

Built on LaTeX-lab's `physicsquiz` class. Each question is a file in `bank/`
with an id, topic, difficulty, marks and the correct option.

* Add a question: `texnew add question "Which unit ...?"`, then fill in its options
* Papers from one source: `texnew build --variant student` (also teacher,
  solutions, answerkey); the PDFs go to `build/main-<variant>.pdf`
* Select or shuffle questions with `\quizselectids`, `\quizselectrandom`,
  `\quizdefineversion`; see `docs/PUBLIC_INTERFACES.md` in LaTeX-lab
