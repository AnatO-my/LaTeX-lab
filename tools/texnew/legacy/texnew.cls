% =====================================================================
%  texnew.cls - one base class for every texnew document, on KOMA-Script.
%
%  \documentclass[type=labreport, palette=peach, font=charis, paper=dots]{texnew}
%
%  type      document | note | labreport | assignment | book | thesis | itreport
%            | cheatsheet | cornell | cv | journal | planner          (default document)
%  palette   mint | peach | lavender | sky | rose | lemon | sage | coral | print
%  paper     none | dots | grid | lined                           (page background)
%  headings  accent | tape | formal | plain       (default depends on type)
%  font      lm | times | palatino | libertinus | charis | noto   (LuaLaTeX: any installed font
%            with \setmainfont after the class)
%  fontsize  10pt | 11pt | 12pt ...      spacing  single | onehalf | double
%  bib       bibliography file (default refs.bib)
%  bibstyle  numeric | numeric-comp | authoryear | apa | ieee
%  sides     oneside | twoside          lang  english | british | american | french ...
%  icons     true | false (Font Awesome icons: \faIcon{envelope})
%  Any other option is passed to the KOMA-Script class underneath.
%
%  Change options from the command line:  texnew style palette=sky font=times
% =====================================================================
\NeedsTeXFormat{LaTeX2e}[2022-06-01]
\ProvidesClass{texnew}[2026/12/19 v1.0 texnew base class (KOMA-Script)]

% ---------------------------------------------------------------- options
\newcommand\texnew@type{document}
\newcommand\texnew@palette{mint}
\newcommand\texnew@paper{none}
\newcommand\texnew@headings{auto}
\newcommand\texnew@font{lm}
\newcommand\texnew@bib{refs.bib}
\newcommand\texnew@bibstyle{auto}
\newcommand\texnew@spacing{auto}
\newcommand\texnew@fontsize{auto}
\newcommand\texnew@sides{auto}
\newcommand\texnew@lang{british}
\newif\iftexnew@icons
\DeclareKeys[texnew]{
  type     .store = \texnew@type,
  palette  .store = \texnew@palette,
  paper    .store = \texnew@paper,
  headings .store = \texnew@headings,
  font     .store = \texnew@font,
  bib      .store = \texnew@bib,
  bibstyle .store = \texnew@bibstyle,
  spacing  .store = \texnew@spacing,
  fontsize .store = \texnew@fontsize,
  sides    .store = \texnew@sides,
  lang     .store = \texnew@lang,
  icons    .if    = texnew@icons,
}
\newcommand\texnew@komaoptions{}
\DeclareUnknownKeyHandler[texnew]{%
  \ifx\relax#2\relax
    \xdef\texnew@komaoptions{\texnew@komaoptions,#1}%
  \else
    \xdef\texnew@komaoptions{\texnew@komaoptions,#1=#2}%
  \fi}
\ProcessKeyOptions[texnew]
% Don't let texnew's own options (paper=, font=, lang= ...) reach packages that have keys of the same name
\def\@classoptionslist{}
\def\@unusedoptionlist{}

% \texnewIfType{labreport,thesis}{true}{false} - also usable in your own files
\ExplSyntaxOn
\cs_new_protected:Npn \texnewIfType #1 { \clist_if_in:nVTF {#1} \texnew@type }
% \texnew@auto\macro{value for these types}{types}{otherwise}: fill an option left at "auto"
\cs_new_protected:Npn \texnew@auto #1#2#3#4
  { \str_if_eq:VnT #1 {auto} { \clist_if_in:nVTF {#3} \texnew@type { \tl_set:Nn #1 {#2} } { \tl_set:Nn #1 {#4} } } }
\ExplSyntaxOff

\texnewIfType{cheatsheet}{\texnew@auto\texnew@fontsize{9pt}{cheatsheet}{9pt}}{}
\texnewIfType{cv}{\texnew@auto\texnew@fontsize{10pt}{cv}{10pt}}{}
\texnew@auto\texnew@fontsize{12pt}{labreport,thesis,itreport}{11pt}
\texnew@auto\texnew@sides{twoside}{book}{oneside}
\texnewIfType{book}{\texnew@auto\texnew@headings{tape}{book}{tape}}
  {\texnew@auto\texnew@headings{formal}{thesis,itreport}{accent}}
\texnew@auto\texnew@spacing{onehalf}{labreport,thesis,itreport}{single}
\texnew@auto\texnew@bibstyle{authoryear}{book,thesis,itreport}{numeric-comp}

% ---------------------------------------------------------------- base class
\texnewIfType{book,thesis}{\def\texnew@base{scrbook}}{%
  \texnewIfType{itreport}{\def\texnew@base{scrreprt}}{\def\texnew@base{scrartcl}}}
\edef\texnew@baseoptions{fontsize=\texnew@fontsize, paper=a4, \texnew@sides,
  numbers=noendperiod\texnew@komaoptions}
\texnewIfType{book,thesis,itreport}{\edef\texnew@baseoptions{\texnew@baseoptions, open=any}}{}
\texnewIfType{note,assignment,cheatsheet,cornell,cv,journal,planner}
  {\edef\texnew@baseoptions{\texnew@baseoptions, parskip=half}}{}
\texnewIfType{cheatsheet,planner}{\edef\texnew@baseoptions{\texnew@baseoptions, paper=landscape}}{}
\expandafter\PassOptionsToClass\expandafter{\texnew@baseoptions}{\texnew@base}
\expandafter\LoadClass\expandafter{\texnew@base}

% ---------------------------------------------------------------- engine, language, fonts
\RequirePackage{iftex}
\RequirePackage[dvipsnames]{xcolor}
\RequirePackage{amsmath, amssymb, amsthm, mathtools}
\expandafter\PassOptionsToPackage\expandafter{\texnew@lang}{babel}
\RequirePackage{babel}

\newcommand\texnew@fontwarning[1]{\ClassWarningNoLine{texnew}{Font `#1' not found; using Latin Modern}}
\ifPDFTeX
  \RequirePackage[T1]{fontenc}
  \ExplSyntaxOn
  \str_case:VnF \texnew@font
    {
      {times}      { \RequirePackage{newtxtext} \RequirePackage{newtxmath} }
      {palatino}   { \RequirePackage{newpxtext} \RequirePackage{newpxmath} }
      {libertinus} { \RequirePackage{libertinus} }
      {charis}     { \IfFileExists{charissil.sty} { \RequirePackage{charissil} }
                       { \texnew@fontwarning{charis} \RequirePackage{lmodern} } }
      {noto}       { \IfFileExists{noto.sty} { \RequirePackage{noto} }
                       { \texnew@fontwarning{noto} \RequirePackage{lmodern} } }
    }
    { \RequirePackage{lmodern} }
  \ExplSyntaxOff
  % Yoruba and other Nigerian letters with a dot below, typed directly (tone marks on top of
  % them need LuaLaTeX: texnew engine lualatex)
  \DeclareUnicodeCharacter{1EB8}{\d{E}}\DeclareUnicodeCharacter{1EB9}{\d{e}}
  \DeclareUnicodeCharacter{1ECC}{\d{O}}\DeclareUnicodeCharacter{1ECD}{\d{o}}
  \DeclareUnicodeCharacter{1E62}{\d{S}}\DeclareUnicodeCharacter{1E63}{\d{s}}
  % Separate combining marks (tones typed as their own character) can't work under pdfLaTeX:
  % say so plainly instead of LaTeX's generic error.
  \newcommand\texnew@needlua{\ClassError{texnew}{A tone mark or dot typed as a separate character
    needs LuaLaTeX}{Switch this project with:  texnew engine lualatex}}
  \DeclareUnicodeCharacter{0300}{\texnew@needlua}\DeclareUnicodeCharacter{0301}{\texnew@needlua}
  \DeclareUnicodeCharacter{0304}{\texnew@needlua}\DeclareUnicodeCharacter{0323}{\texnew@needlua}
\else
  \RequirePackage{fontspec}
  \RequirePackage{unicode-math}
  % \texnew@otf{Main font}{Math font}
  \newcommand\texnew@otf[2]{%
    \IfFontExistsTF{#1}{\setmainfont{#1}}{\texnew@fontwarning{#1}}%
    \IfFontExistsTF{#2}{\setmathfont{#2}}{\setmathfont{Latin Modern Math}}}
  \ExplSyntaxOn
  \str_case:VnF \texnew@font
    {
      {times}      { \texnew@otf {TeX~Gyre~Termes} {TeX~Gyre~Termes~Math} }
      {palatino}   { \texnew@otf {TeX~Gyre~Pagella} {TeX~Gyre~Pagella~Math} }
      {libertinus} { \texnew@otf {Libertinus~Serif} {Libertinus~Math}
                     \IfFontExistsTF {Libertinus~Sans} { \setsansfont {Libertinus~Sans} } { } }
      {charis}     { \texnew@otf {Charis~SIL} {Libertinus~Math} }
      {noto}       { \texnew@otf {Noto~Serif} {Libertinus~Math}
                     \IfFontExistsTF {Noto~Sans} { \setsansfont {Noto~Sans} } { } }
    }
    { \setmathfont {Latin~Modern~Math} }
  \ExplSyntaxOff
\fi
\RequirePackage{microtype}

% ---------------------------------------------------------------- page layout
\ExplSyntaxOn
\str_case:VnF \texnew@type
  {
    {thesis}     { \PassOptionsToPackage {left=1.5in, right=1in, top=1in, bottom=1in} {geometry} }
    {itreport}   { \PassOptionsToPackage {left=1.5in, right=1in, top=1in, bottom=1in} {geometry} }
    {book}       { \PassOptionsToPackage {inner=30mm, outer=25mm, top=25mm, bottom=25mm} {geometry} }
    {note}       { \PassOptionsToPackage {margin=20mm} {geometry} }
    {cheatsheet} { \PassOptionsToPackage {margin=8mm, landscape} {geometry} }
    {planner}    { \PassOptionsToPackage {margin=12mm, landscape} {geometry} }
    {cv}         { \PassOptionsToPackage {margin=17mm} {geometry} }
    {cornell}    { \PassOptionsToPackage {left=62mm, right=15mm, top=20mm, bottom=22mm,
                     marginparwidth=44mm, marginparsep=6mm} {geometry} }
  }
  { \PassOptionsToPackage {margin=25mm} {geometry} }
\ExplSyntaxOff
\RequirePackage[a4paper]{geometry}
\RequirePackage{setspace}
\ExplSyntaxOn
\str_case:Vn \texnew@spacing
  { {onehalf} { \onehalfspacing } {double} { \doublespacing } }
\ExplSyntaxOff
\RequirePackage{scrlayer-scrpage}
\pagestyle{plain.scrheadings}
% \setheader{left text}{right text}: a running header on every page after the first
\newcommand\setheader[2]{\ihead{#1}\ohead{#2}\cfoot*{\pagemark}\pagestyle{scrheadings}}

% ---------------------------------------------------------------- content packages
\RequirePackage{graphicx}
\graphicspath{{figures/}}
\RequirePackage{booktabs}
\RequirePackage{caption}
\RequirePackage{subcaption}
\RequirePackage{float}
\RequirePackage{enumitem}
\RequirePackage{siunitx}
\sisetup{separate-uncertainty = true}
\RequirePackage{csquotes}
\ExplSyntaxOn
\str_case:VnF \texnew@bibstyle
  {
    {apa}  { \PassOptionsToPackage {style=apa} {biblatex} }
    {ieee} { \PassOptionsToPackage {style=ieee} {biblatex} }
  }
  { \exp_args:Ne \PassOptionsToPackage {style=\texnew@bibstyle} {biblatex} }
\ExplSyntaxOff
\RequirePackage[backend=biber]{biblatex}
\ifx\texnew@bib\@empty\else\expandafter\addbibresource\expandafter{\texnew@bib}\fi

% ---------------------------------------------------------------- palette, decorations, macros
\RequirePackage{texnew-deco}
\usetikzlibrary{patterns.meta}
\deco@defpalette{print}{FFFFFF}{FFFFFF}{D9D9D9}{C8C8C8}{333333}
\expandafter\palette\expandafter{\texnew@palette}
\tcbuselibrary{breakable}
% Boxes in the palette's colours: keyidea, warning, summary
\newtcolorbox{keyidea}[1][Key idea]{breakable, colback=deco-top, colframe=deco-accent!75,
  fonttitle=\bfseries, title=#1, arc=1.5mm, boxrule=.6pt}
\newtcolorbox{warning}[1][Watch out]{breakable, colback=deco-tapeA!10, colframe=deco-tapeA!70!black,
  fonttitle=\bfseries, title=#1, arc=1.5mm, boxrule=.6pt}
\newtcolorbox{summary}[1][Summary]{breakable, colback=deco-tapeB!12, colframe=deco-tapeB!55!black,
  fonttitle=\bfseries, title=#1, arc=1.5mm, boxrule=.6pt}

\iftexnew@icons\else\texnewIfType{cv}{\texnew@iconstrue}{}\fi
\iftexnew@icons
  \IfFileExists{fontawesome7.sty}{\RequirePackage{fontawesome7}}
    {\IfFileExists{fontawesome5.sty}{\RequirePackage{fontawesome5}}
      {\providecommand\faIcon[2][]{}\ClassWarningNoLine{texnew}{No Font Awesome package found; icons are left out}}}
\fi

% ---------------------------------------------------------------- headings
\ExplSyntaxOn
\str_case:Vn \texnew@headings
  {
    {accent} { \addtokomafont{disposition}{\color{deco-accent}} }
    {tape}   { \addtokomafont{disposition}{\color{deco-accent}} \def\texnew@tapeheadings{} }
    {plain}  { \setkomafont{disposition}{\normalfont\bfseries} }
    {formal} { \setkomafont{disposition}{\normalfont\bfseries} \def\texnew@formalheadings{} }
  }
\ExplSyntaxOff
% tape: the chapter (or section) number sits on a strip of washi tape
\newcommand\texnew@tapenumber[1]{%
  \tikz[baseline=0pt]{\washi[angle=-4, length=1.45cm, width=.95cm, color=deco-tapeA, opacity=.7]{(.55em,.36em)}%
    \node[anchor=base, inner sep=0pt] at (.55em,0) {#1};}\hspace{.7em}}
\ifdefined\texnew@tapeheadings
  \ifdefined\chapter
    \renewcommand*{\chapterformat}{\texnew@tapenumber{\thechapter}}
  \else
    \renewcommand*{\sectionformat}{\texnew@tapenumber{\thesection}}
  \fi
\fi
% formal: "CHAPTER ONE" centred over an upper-case title, as many universities require
\newif\iftexnew@appendix
\ifdefined\texnew@formalheadings\ifdefined\chapter
  \RequirePackage{fmtcount}
  \AddToHook{cmd/appendix/after}{\global\texnew@appendixtrue}
  \RedeclareSectionCommand[beforeskip=0pt, afterskip=1.5\baselineskip]{chapter}
  \setkomafont{chapter}{\normalfont\bfseries\large}
  \renewcommand*{\chapterformat}{%
    \MakeUppercase{\chapapp}~\iftexnew@appendix\thechapter\else\NUMBERstring{chapter}\fi}
  \renewcommand*{\chapterlinesformat}[3]{%
    \centering\if\relax\detokenize{#2}\relax\else#2\par\nobreak\vspace{.4\baselineskip}\fi
    \MakeUppercase{#3}\par}
\fi\fi

% ---------------------------------------------------------------- page backgrounds (paper=...)
\newcommand\texnew@paperpicture{}
\ExplSyntaxOn
\str_case:Vn \texnew@paper
  {
    {dots}  { \renewcommand\texnew@paperpicture
                { \fill[pattern={Dots[distance=5mm, radius=.5pt]}, pattern~color=deco-accent!35]
                    (0,0) rectangle (\paperwidth,-\paperheight); } }
    {grid}  { \renewcommand\texnew@paperpicture
                { \draw[deco-accent!16, line~width=.3pt, step=5mm] (0,0) grid (\paperwidth,-\paperheight); } }
    {lined} { \renewcommand\texnew@paperpicture
                { \foreach \y in {28,36,...,284} { \draw[deco-tapeB!45, line~width=.35pt] (0,-\y~mm) -- (\paperwidth,-\y~mm); }
                  \draw[deco-tapeA!60, line~width=.5pt] (16mm,0) -- (16mm,-\paperheight); } }
  }
\ExplSyntaxOff
\texnewIfType{cornell}{%
  \renewcommand\texnew@paperpicture{%
    \draw[deco-accent!45, line width=.6pt] ({58mm},-14mm) -- ({58mm},{-\paperheight+16mm});
    \draw[deco-accent!45, line width=.6pt] (12mm,-14mm) -- ({\paperwidth-12mm},-14mm);}}{}
\ifx\texnew@paperpicture\@empty\else
  \AddToHook{shipout/background}{%
    \ifdeco@coverpage\global\deco@coverpagefalse\else
      \put(0,0){\begin{tikzpicture}[overlay]\texnew@paperpicture\end{tikzpicture}}%
    \fi}
\fi

% ---------------------------------------------------------------- per-type extras
% books, theses, reports: unnumbered front-matter chapter that still appears in the contents
\ifdefined\chapter\newcommand{\frontchapter}[1]{\addchap{#1}}\fi

% lists of abbreviations and symbols (thesis, itreport, book): preamble/abbreviations.tex
\texnewIfType{thesis,itreport,book}{%
  \IfFileExists{preamble/abbreviations.tex}{%
    \RequirePackage{acro}%
    \acsetup{make-links=true, list/display=all, list/heading=addchap, list/template=tabular}%
    \input{preamble/abbreviations.tex}}{}}{}

% assignment: \question{Title} and the solution environment
\texnewIfType{assignment}{%
  \newcounter{question}%
  \newcommand{\question}[1]{\refstepcounter{question}%
    \section*{Question~\thequestion\ifx\relax#1\relax\else: #1\fi}}%
  \newenvironment{solution}{\par\noindent\textbf{\color{deco-accent}Solution.}\ }{\hfill$\blacksquare$\par\medskip}%
}{}

% cheatsheet: compact cards in columns
\texnewIfType{cheatsheet}{%
  \RequirePackage{multicol}%
  \setlength{\columnsep}{4mm}%
  \setlist{nosep, leftmargin=*}%
  \pagestyle{empty}%
  \setcounter{secnumdepth}{0}%
  \AtBeginDocument{%
    \setlength{\abovedisplayskip}{2pt}\setlength{\belowdisplayskip}{2pt}%
    \setlength{\abovedisplayshortskip}{1pt}\setlength{\belowdisplayshortskip}{1pt}}%
  \newtcolorbox{card}[1]{enhanced, breakable, colback=white, colframe=deco-accent!70,
    colbacktitle=deco-accent!85, coltitle=white, fonttitle=\bfseries\small, title=#1,
    boxrule=.5pt, arc=1.2mm, left=1.5mm, right=1.5mm, top=1mm, bottom=1mm,
    before skip=1.5mm, after skip=1.5mm}%
  \newcommand\cheatsheettitle[2]{%
    \noindent\begin{tikzpicture}
      \node[fill=deco-top, draw=deco-accent!40, rounded corners=1.5mm, inner sep=2.5mm,
            minimum width=\linewidth, text width=\dimexpr\linewidth-5mm\relax, align=left] (t)
        {{\Large\sffamily\bfseries\color{deco-accent}#1}\hfill{\small\color{deco-accent!80}#2}};
      \washi[length=2.6cm, width=6mm, angle=-4]{(t.north west)}
    \end{tikzpicture}\par\smallskip}%
}{}

% cornell notes: cues in the left column, a summary at the end of each lecture
\texnewIfType{cornell}{%
  \reversemarginpar
  \newcommand\cue[1]{\marginpar{\raggedleft\footnotesize\color{deco-accent}#1}}%
  \newcommand\lecture[2]{\section{#1}\cue{\textbf{#2}}}%
  \newtcolorbox{lecturesummary}[1][Summary]{enhanced, breakable, colback=deco-top,
    colframe=deco-accent!55, title=#1, fonttitle=\bfseries\small, boxrule=.5pt, arc=1mm,
    grow to left by=\dimexpr\marginparwidth+\marginparsep\relax, before skip=4mm, after skip=6mm}%
}{}

% journal (lab notebook): dated entries
\texnewIfType{journal}{%
  \newcommand\entry[2]{\section{#2}\vspace{-.5\baselineskip}{\small\sffamily\color{deco-accent!80}#1}\par\medskip}%
}{}

% cv: header, contact line, entries
\texnewIfType{cv}{%
  \setcounter{secnumdepth}{0}%
  \pagestyle{empty}%
  \RedeclareSectionCommand[beforeskip=-1.2\baselineskip, afterskip=.6\baselineskip]{section}%
  \renewcommand*{\sectionlinesformat}[4]{%
    \Ifstr{#1}{section}{#4\par\nobreak\vspace{-.55\baselineskip}%
      {\color{deco-accent!45}\rule{\linewidth}{.7pt}}}{\@hangfrom{\hskip #2#3}{#4}}}%
  \newcommand\cvheader[2]{%
    \begin{tikzpicture}
      \node[anchor=west, inner sep=0pt] (n) at (0,0)
        {\fontsize{26}{30}\selectfont\sffamily\bfseries\color{deco-accent}#1};
      \node[anchor=north west, inner sep=0pt] at ([yshift=-2mm]n.south west) {\large\color{deco-accent!75}#2};
      \washi[length=3.4cm, width=7mm, angle=-5, pattern=dots]{([xshift=-4mm, yshift=1mm]n.north west)}
    \end{tikzpicture}\par\medskip}%
  \newcommand\cvcontact[2]{\ifx\relax#2\relax\else\mbox{{\color{deco-accent}\faIcon{#1}}\,\,#2}\hspace{1.2em}\fi}%
  \newcommand\cventry[4]{%
    \noindent\begin{minipage}[t]{.2\linewidth}\small\color{deco-accent!85}#1\end{minipage}%
    \begin{minipage}[t]{.8\linewidth}\textbf{#2}\ifx\relax#3\relax\else, \textit{#3}\fi
      \ifx\relax#4\relax\else\par\small#4\fi\end{minipage}\par\medskip}%
  \newcommand\cvskills[2]{\noindent\begin{minipage}[t]{.2\linewidth}\small\bfseries#1\end{minipage}%
    \begin{minipage}[t]{.8\linewidth}\small#2\end{minipage}\par\smallskip}%
}{}

% ---------------------------------------------------------------- links, then your macros
\texnewIfType{thesis,itreport}{\PassOptionsToPackage{hidelinks}{hyperref}}
  {\PassOptionsToPackage{colorlinks=true, linkcolor=deco-accent!85!black, citecolor=deco-accent!85!black,
     urlcolor=deco-accent!85!black}{hyperref}}
\RequirePackage{hyperref}
\RequirePackage[capitalise, noabbrev]{cleveref}
\IfFileExists{mymacros.sty}{\RequirePackage{mymacros}}{}

\endinput
