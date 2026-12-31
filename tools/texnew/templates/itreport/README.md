# SIWES / industrial-training report

Built on `otengineering[eee-report]` (departmental report format) with
`otreportpages` (certification, dedication) and `otsiwes` (attachment details
table and logbook summary).

* Attachment details are set once in `\otsiwessetup{...}` and printed by
  `\otsiwesdetails`
* Logbook rows: `\otlogbookweek{week}{period}{activities}` in
  `appendices/01-logbook.tex`
* Add a chapter: `texnew add chapter "Work Done"`
