# latexmk settings (created by texnew)
$pdf_mode = 1;          # 1 = pdflatex, 4 = lualatex (change with: texnew engine lualatex)
$out_dir  = 'build';    # PDF and helper files go to build/
$aux_dir  = 'build';
$bibtex_use = 2;        # run biber/bibtex when needed

# ---------------------------------------------------------------- LaTeX-lab
# The OT classes and packages are read from LaTeX-lab, not copied into this
# project. texnew wrote the path below when it created the project; set the
# LATEX_LAB_ROOT environment variable to use another copy without editing it.
use Cwd qw(abs_path);
my $latex_lab = $ENV{'LATEX_LAB_ROOT'} || '{{lab_root}}';
$latex_lab = abs_path($latex_lab) // $latex_lab;
if (-f "$latex_lab/src/classes/otbook.cls" && -d "$latex_lab/src/packages") {
    $latex_lab =~ s{\\}{/}g;
    my $sep = $^O eq 'MSWin32' ? ';' : ':';
    # '.' first, so a file in this project (mymacros.sty, say) wins over LaTeX-lab's.
    $ENV{'TEXINPUTS'} = join($sep, '.', "$latex_lab/src/classes", "$latex_lab/src/packages",
                             ($ENV{'TEXINPUTS'} // ''), '');
} elsif (!-e 'LATEX-LAB.txt') {
    # (A zip from `texnew export` carries LATEX-LAB.txt and the class files themselves.)
    die "LaTeX-lab not found at $latex_lab.\n"
      . "Set LATEX_LAB_ROOT, or edit the path in this project's .latexmkrc.\n";
}

# \include{chapters/x} writes build/chapters/x.aux, so mirror the project's folders into build/.
use File::Find;
use File::Path qw(make_path);
find({ no_chdir => 1, wanted => sub {
    return unless -d $_;
    return if $File::Find::name =~ m{^\./(build|\.git|\.vscode|exports|_removed)(/|$)};
    make_path("build/$File::Find::name");
}}, '.');
