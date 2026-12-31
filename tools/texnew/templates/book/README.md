# Book

Built on LaTeX-lab's `otbook` class, following its `templates/otbook-project`
layout. Chapter files hold only chapter content.

* Add a chapter: `texnew add chapter "Title"`; an appendix: `texnew add appendix "Title"`
* Reorder: `texnew move chapter 3 1`; retitle: `texnew rename chapter 2 "New title"`
* Book boxes: `chapteroverview`, `chaptergoals`, `reflectionbox`, `designrule`;
  epigraphs with `\otbookepigraph{quote}{who}`; margin notes with `\otremark{...}`
