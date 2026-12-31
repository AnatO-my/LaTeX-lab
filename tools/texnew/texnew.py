#!/usr/bin/env python3
"""
texnew - start and manage LaTeX-lab documents from folder templates.

texnew lives in LaTeX-lab (tools/texnew). Every project it creates reads the OT
classes and packages from LaTeX-lab through its .latexmkrc, and records which
LaTeX-lab commit it was started with.

  Create      texnew                                   (asks step by step)
              texnew labreport "Simple Pendulum" --palette peach --cover --engine lualatex
  Write       texnew add chapter|section|question|card|lecture|entry "Title"
              texnew add figure plot.png --into 3      texnew add table "Readings" --from data/run1.csv
              texnew add kit physics|electronics|chemistry|maths|code|minted|data
              texnew add abbr SIWES "..."   add symbol "\\lambda" "wavelength"   add deadline 2027-01-15 "..."
              texnew add cover --palette rose
  Cite        texnew cite 10.1103/PhysRev.47.777
  Compile     texnew build --open   build --answers (exams)   build --handout (slides)   watch
  Look        texnew style palette=sky font=times paper=dots     texnew engine lualatex
              texnew accessible on|archive|off                   texnew palettes --preview
  Check       texnew status   check   lint   fmt   diff [tag|export.zip]
  Reorganise  texnew parts   move chapter 3 1   rename chapter 2 "New"   remove chapter 4
  Projects    texnew projects   open 2   export [--flat]   sync --all   macros
  LaTeX-lab   texnew lab        (where it is, which commit, what it offers)

Run `texnew <command> -h` for details on any command.
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

VERSION = "4.0.0"

HERE = Path(__file__).resolve().parent
BUILTIN_TEMPLATES = HERE / "templates"
DEFAULT_MACROS = BUILTIN_TEMPLATES / "_shared" / "mymacros.sty"
HOME_DIR = Path.home() / ".texnew"
USER_TEMPLATES = HOME_DIR / "templates"
SHARED_MACROS = HOME_DIR / "shared" / "mymacros.sty"
CONFIG_PATH = HOME_DIR / "config.json"
LAST_LIST = HOME_DIR / "last-projects.json"

PROJECT_FILE = ".texnew.json"
MACROS_NAME = "mymacros.sty"
DECO_NAME = "texnew-deco.sty"
SHARED_DIR = BUILTIN_TEMPLATES / "_shared"
LEGACY_DIR = HERE / "legacy"           # texnew 2.x/3.0 class files, for projects made before the merge
KITS_DIR = HERE / "kits"
OTDECO = "otdeco"
PALETTES = ["ot", "mint", "peach", "lavender", "sky", "rose", "lemon", "sage", "coral"]
LEGACY_PALETTES = PALETTES[1:]
FONTS = ["lm", "times", "palatino", "libertinus", "charis", "noto"]
PAPERS = ["none", "dots", "grid", "lined"]
CLASS_KEYS = {          # what `texnew style` may change on the \documentclass[...]{texnew} line
    "palette": PALETTES + ["print"], "font": FONTS, "paper": PAPERS,
    "headings": ["accent", "tape", "formal", "plain"], "spacing": ["single", "onehalf", "double"],
    "bibstyle": ["numeric", "numeric-comp", "authoryear", "apa", "ieee"], "sides": ["oneside", "twoside"],
    "fontsize": None, "lang": None, "bib": None, "icons": ["true", "false"],
}
LATEXMK_MODE = {"pdflatex": 1, "lualatex": 4, "xelatex": 5}
COMMON = "_common"
TEMPLATE_META = "template.json"
TEX_LIKE = {".tex", ".bib", ".sty", ".cls"}
NOT_CONTENT = {"build", ".git", "_removed", "exports"}   # never scanned, watched or exported
RAW_KEYS = {"slug", "path", "number"}                     # placeholders never TeX-escaped
WATCH_EXT = {".tex", ".bib", ".sty", ".cls", ".png", ".jpg", ".jpeg", ".pdf", ".eps", ".csv", ".dat"}
LATEX_FLAGS = ["-interaction=nonstopmode", "-file-line-error", "-synctex=1"]

DEFAULT_CONFIG = {
    "author": "",            # your name on every new project
    "student_id": "",        # matric number, shown on lab reports, assignments, theses
    "institution": "",       # e.g. Obafemi Awolowo University, Ile-Ife
    "department": "",        # e.g. Department of Physics and Engineering Physics
    "projects_root": "",     # if set, projects go to <root>/<books|notes|...>/
    "git": False,            # git init + first commit in new projects
    "editor": "code",        # command used by `texnew open`
    "latexmk": True,         # set false to always compile with pdflatex + biber directly
    "semester": "",          # e.g. Fall 2026 - shown on note covers
    "palette": "ot",         # otdeco colours: ot, mint, peach, lavender, sky, rose, lemon, sage, coral
    "font": "lm",            # projects made by texnew 3.0 only (LaTeX-lab classes set their own fonts)
    "latex_lab": "",         # LaTeX-lab folder, if texnew is run from outside it
    "engine": "pdflatex",    # pdflatex, or lualatex for Unicode text (Yoruba tone marks) and system fonts
}
NOT_PLACEHOLDERS = {"projects_root", "git", "editor", "latexmk", "latex_lab"}

COMMANDS = {"new", "add", "build", "watch", "clean", "status", "diff", "lint", "fmt", "check", "style", "engine", "accessible", "parts", "move", "rename", "remove",
            "cite", "projects", "open", "export", "sync", "macros", "palettes", "list", "config",
            "copy-template", "version", "lab"}


# =========================================================================== small helpers

def die(msg: str, code: int = 1) -> "NoReturn":  # type: ignore[name-defined]
    print(f"texnew: {msg}", file=sys.stderr)
    sys.exit(code)


def is_terminal() -> bool:
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except Exception:
        return False


def ask(prompt: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    try:
        answer = input(f"{prompt}{hint}: ").strip()
    except EOFError:
        answer = ""
    return answer or default


def confirm(prompt: str, default: bool = False) -> bool:
    answer = ask(f"{prompt} {'[Y/n]' if default else '[y/N]'}").lower()
    return default if not answer else answer.startswith("y")


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "untitled"


def humanize(stem: str) -> str:
    s = re.sub(r"[-_]+", " ", stem).strip()
    return s[:1].upper() + s[1:]


_TEX_ESCAPES = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def tex_escape(text: str) -> str:
    return "".join(_TEX_ESCAPES.get(ch, ch) for ch in str(text))


def tex_unescape(text: str) -> str:
    return re.sub(r"\\([&%$#_{}])", r"\1", text)


_PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def render(text: str, values: dict, tex: bool = False) -> str:
    """Replace {{key}} with values[key]; unknown keys are left as they are."""
    def repl(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            return m.group(0)
        val = str(values[key])
        return tex_escape(val) if tex and key not in RAW_KEYS else val
    return _PLACEHOLDER.sub(repl, text)


def today_string() -> str:
    d = _dt.date.today()
    return f"{d.day} {d:%B} {d.year}"


def plural(kind: str) -> str:
    special = {"appendix": "appendices", "thesis": "theses", "slides": "slides", "abbr": "abbreviations"}
    if kind in special:
        return special[kind]
    return kind[:-1] + "ies" if re.search(r"[^aeiou]y$", kind) else kind + "s"


def split_list(text: str) -> list[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


def strip_comment(line: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", line)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def which(name: str) -> str | None:
    return shutil.which(name)


# =========================================================================== LaTeX-lab

def _is_lab(path: Path) -> bool:
    return (path / "src" / "classes" / "otbook.cls").is_file() and (path / "src" / "packages").is_dir()


def lab_root() -> Path | None:
    """The LaTeX-lab copy to use: $LATEX_LAB_ROOT, else the one texnew lives in, else `texnew config latex_lab`."""
    candidates = []
    if os.environ.get("LATEX_LAB_ROOT"):
        candidates.append(Path(os.environ["LATEX_LAB_ROOT"]).expanduser())
    candidates.append(HERE.parent.parent)
    try:
        configured = json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("latex_lab")
    except (OSError, ValueError):
        configured = None
    if configured:
        candidates.append(Path(configured).expanduser())
    for c in candidates:
        if _is_lab(c):
            return c.resolve()
    return None


def need_lab() -> Path:
    root = lab_root()
    if not root:
        die("LaTeX-lab not found. texnew normally lives in LaTeX-lab/tools/texnew;\n"
            "       otherwise set LATEX_LAB_ROOT or run: texnew config latex_lab C:/path/to/LaTeX-lab")
    return root


def _git(root: Path, *args: str) -> str:
    if not which("git"):
        return ""
    r = subprocess.run(["git", "-C", str(root), *args], stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


def lab_info(root: Path | None = None) -> dict:
    root = root or lab_root()
    if not root:
        return {}
    info = {"root": root.as_posix()}
    commit = _git(root, "rev-parse", "HEAD")
    if commit:
        info.update(commit=commit, branch=_git(root, "rev-parse", "--abbrev-ref", "HEAD"),
                    dirty=bool(_git(root, "status", "--porcelain", "--untracked-files=no")))
    return info


def lab_texinputs() -> None:
    """Let TeX find LaTeX-lab's classes and packages when texnew runs it directly (no latexmk)."""
    root = lab_root()
    if not root:
        return
    sep = os.pathsep
    extra = [".", (root / "src" / "classes").as_posix(), (root / "src" / "packages").as_posix()]
    current = os.environ.get("TEXINPUTS", "")
    if extra[1] in current:
        return
    os.environ["TEXINPUTS"] = sep.join(extra + ([current] if current else [])) + sep


def uses_legacy_class(root: Path, proj: dict) -> bool:
    """Projects made by texnew 2.x/3.0 use the texnew class (or texnew-deco) from their own folder."""
    main = root / proj.get("main", "main.tex")
    text = main.read_text(encoding="utf-8", errors="replace") if main.exists() else ""
    return bool(re.search(r"\\documentclass(\[[^\]]*\])?\{texnew\}", text)) or (root / DECO_NAME).exists()


def run(cmd: list, cwd: Path, verbose: bool) -> subprocess.CompletedProcess:
    if verbose:
        return subprocess.run(cmd, cwd=cwd)
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")


def open_path(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)])
    else:
        subprocess.run(["xdg-open", str(path)])


def to_clipboard(text: str) -> bool:
    try:
        if sys.platform.startswith("win") and which("clip"):
            subprocess.run([which("clip")], input=text.encode("utf-16"), check=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode(), check=True)
        elif which("wl-copy"):
            subprocess.run(["wl-copy"], input=text.encode(), check=True)
        elif which("xclip"):
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), check=True)
        else:
            return False
        return True
    except Exception:
        return False


def ago(ts: float) -> str:
    s = time.time() - ts
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if s >= size:
            n = int(s // size)
            return f"{n} {unit}{'s' if n > 1 else ''} ago"
    return "just now"


def content_files(root: Path, exts: set[str] | None = None):
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if rel.parts[0] in NOT_CONTENT or (rel.parts[0].startswith(".") and len(rel.parts) > 1):
            continue
        if p.is_file() and (exts is None or p.suffix.lower() in exts):
            yield p


# =========================================================================== config & templates

def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            die(f"could not read {CONFIG_PATH}: {e}")
    return cfg


def save_config(cfg: dict) -> None:
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def template_dirs() -> dict[str, Path]:
    """name -> folder. Your own templates (~/.texnew/templates) override built-in ones."""
    found: dict[str, Path] = {}
    for base in (BUILTIN_TEMPLATES, USER_TEMPLATES):
        if base.is_dir():
            for d in sorted(base.iterdir()):
                if d.is_dir() and not d.name.startswith((".", "_")):
                    found[d.name] = d
    return found


def template_aliases() -> dict[str, str]:
    """Other names a template answers to (thesis -> project, note -> notes, ...)."""
    out: dict[str, str] = {}
    for name, folder in template_dirs().items():
        for alias in template_meta(folder).get("aliases", []):
            out.setdefault(alias, name)
    return out


def template_meta(folder: Path) -> dict:
    f = folder / TEMPLATE_META
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def common_dir_for(folder: Path) -> Path | None:
    for base in (folder.parent, BUILTIN_TEMPLATES):
        if (base / COMMON).is_dir():
            return base / COMMON
    return None


def copy_tree(src: Path, dest: Path, values: dict, skip: tuple = ()) -> None:
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if rel.as_posix() == TEMPLATE_META or (rel.parts and rel.parts[0] in skip):
            continue
        # "dot-xxx" in a template becomes ".xxx" in the project (e.g. dot-vscode -> .vscode)
        parts = ["." + p[4:] if p.startswith("dot-") else p for p in rel.parts]
        target = dest / Path(*[render(part, values) for part in parts])
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            shutil.copy2(path, target)
            continue
        write(target, render(text, values, tex=path.suffix in TEX_LIKE))


# Shipped defaults of mymacros.sty from earlier texnew versions: a master copy still identical to
# one of these was never edited, so it is safe to upgrade it to the current default.
OLD_DEFAULT_MACROS = {"493c16f6919e9335f0ca31dfabb3358651e803deab6ab446962f9416e485a852"}


def ensure_shared_macros() -> Path:
    if SHARED_MACROS.exists() and DEFAULT_MACROS.exists():
        import hashlib
        if hashlib.sha256(SHARED_MACROS.read_bytes()).hexdigest() in OLD_DEFAULT_MACROS:
            shutil.copyfile(DEFAULT_MACROS, SHARED_MACROS)
            print("(Upgraded your shared macros to the new default - you hadn't changed them.)")
    if not SHARED_MACROS.exists():
        SHARED_MACROS.parent.mkdir(parents=True, exist_ok=True)
        if DEFAULT_MACROS.exists():
            shutil.copyfile(DEFAULT_MACROS, SHARED_MACROS)
        else:
            write(SHARED_MACROS, "\\ProvidesPackage{mymacros}\n")
    return SHARED_MACROS


def sync_macros(root: Path, force: bool = False, quiet: bool = False) -> str:
    local = root / MACROS_NAME
    if not local.exists():
        return "absent"                      # this project doesn't use the shared macros
    master = ensure_shared_macros()
    new, old = master.read_bytes(), local.read_bytes()
    if new == old:
        return "same"
    if not force and local.stat().st_mtime > master.stat().st_mtime:
        if not quiet:
            print(f"note: {root.name}/{MACROS_NAME} was edited after your shared macros, so it was "
                  f"left alone.\n      Put those edits in `texnew macros`, or run `texnew sync --force`.")
        return "kept"
    local.write_bytes(new)
    if not quiet:
        print(f"Updated {MACROS_NAME} from your shared macros.")
    return "updated"


# =========================================================================== projects & parts

def find_project(start: str | None) -> tuple[Path, dict]:
    here = Path(start).expanduser().resolve() if start else Path.cwd()
    for d in (here, *here.parents):
        f = d / PROJECT_FILE
        if f.exists():
            return d, json.loads(f.read_text(encoding="utf-8"))
    die("not inside a texnew project (no .texnew.json here or in any parent folder).\n"
        "       cd into the project folder, or pass --project <folder>.")


def main_file(root: Path, proj: dict) -> Path:
    return root / proj.get("main", "main.tex")


def get_rule(proj: dict, kind: str) -> dict:
    rules = proj.get("add", {})
    if kind not in rules:
        die(f"this {proj.get('template', '')} project has no '{kind}'. "
            f"Options: {', '.join(rules) or 'none'} (add also takes figure, table)")
    return rules[kind]


def list_parts(root: Path, proj: dict, kind: str) -> tuple[Path, list[str], list[dict]]:
    """Parts of one kind (e.g. chapters) in the order main.tex includes them."""
    rule = get_rule(proj, kind)
    main = root / rule.get("file", proj.get("main", "main.tex"))
    lines = main.read_text(encoding="utf-8").splitlines(keepends=True)
    pat = re.compile(r"\\(input|include)\{(" + re.escape(rule["dir"].strip("/")) + r"/[^}]+)\}")
    parts = []
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("%"):
            continue
        m = pat.search(ln)
        if m:
            parts.append({"line": i, "path": m.group(2), "file": root / (m.group(2) + ".tex")})
    return main, lines, parts


# Commands whose argument is the displayed title of a part. The match ends just after the bracket
# that opens the title: \section{, \otlecture{, \otentry[tags]{date}{, \begin{otcard}{ or
# \begin{examquestion}[Question 2:
_HEADING = re.compile(
    r"\\(?:part|chapter|section|subsection|question|titledquestion|(?:ot)?lecture)\*?\s*(?:\[[^\]]*\])?\s*\{"
    r"|\\(?:ot)?entry\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}\s*\{"
    r"|\\begin\{(?:ot)?card\}\s*(?:\[[^\]]*\])?\s*\{"
    r"|\\begin\{examquestion\}\s*\[(?:Question \d+:\s*)?")


def _heading_span(text: str) -> tuple[int, int] | None:
    for m in _HEADING.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if re.search(r"(?<!\\)%", text[line_start:m.start()]):     # commented out
            continue
        close = "}" if m.group(0).endswith("{") else "]"
        depth, i = 0, m.end()
        while i < len(text):
            c = text[i]
            if c == "\\":             # skip an escaped character such as \{
                i += 2
                continue
            if depth == 0 and c == close:
                return m.end(), i
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            i += 1
    return None


def part_title(file: Path) -> str:
    if not file.exists():
        return "(file missing)"
    text = read(file)
    span = _heading_span(text)
    return tex_unescape(text[span[0]:span[1]]) if span else humanize(re.sub(r"^\d+-", "", file.stem))


def pick_part(parts: list[dict], sel: str, kind: str) -> int:
    if sel.isdigit():
        n = int(sel)
        if not 1 <= n <= len(parts):
            die(f"there is no {kind} {n} (there are {len(parts)}).")
        return n - 1
    hits = [i for i, p in enumerate(parts)
            if sel.lower() in Path(p["path"]).name.lower() or sel.lower() in part_title(p["file"]).lower()]
    if len(hits) != 1:
        die(f"'{sel}' matches {len(hits)} {kind}s. Use the number from `texnew parts {kind}`.")
    return hits[0]


def rewrite_parts(root: Path, proj: dict, kind: str, order: list[dict]) -> list[tuple[str, str]]:
    """Renumber files 01.. in the given order and rewrite their lines in main.tex."""
    rule = get_rule(proj, kind)
    d = rule["dir"].strip("/")
    main, lines, parts = list_parts(root, proj, kind)
    plan = []
    for n, part in enumerate(order, 1):
        if rule.get("naming") == "date":    # dated files keep their date; only main.tex order changes
            name = Path(part["path"]).name
            new_rel = f"{d}/{name[:11]}{part['new_stem']}" if part.get("new_stem") else part["path"]
            plan.append((part["file"], root / (new_rel + ".tex"), part["path"], new_rel))
            continue
        stem = part.get("new_stem") or re.sub(r"^\d+-", "", Path(part["path"]).name)
        new_rel = f"{d}/{n:02d}-{stem}"
        plan.append((part["file"], root / (new_rel + ".tex"), part["path"], new_rel))
    moving = {old.resolve() for old, new, *_ in plan if old != new}
    for old, new, *_ in plan:
        if old != new and new.exists() and new.resolve() not in moving:
            die(f"can't rename {old.name} to {new.name}: that file already exists.")
    temps = []
    for old, new, *_ in plan:
        if old != new and old.exists():
            tmp = old.with_name(old.name + ".texnew-tmp")
            old.rename(tmp)
            temps.append((tmp, new))
    for tmp, new in temps:
        tmp.rename(new)

    drop = {p["line"] for p in parts}
    if parts:
        at = parts[0]["line"]
        indent = re.match(r"\s*", lines[at]).group(0)
    else:
        at = next(i for i, ln in enumerate(lines) if rule["marker"] in ln)
        indent = ""
    new_lines = [ln for i, ln in enumerate(lines) if i not in drop]
    at -= sum(1 for i in drop if i < at)
    block = [indent + render(rule["line"], {"path": new_rel}) + "\n" for *_, new_rel in plan]
    new_lines[at:at] = block
    mapping = {old_rel: new_rel for _, _, old_rel, new_rel in plan}
    if mapping:   # keep \includeonly{...} pointing at the right files
        pat = re.compile("|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)))
        new_lines = [pat.sub(lambda m: mapping[m.group(0)], ln) if "includeonly" in ln else ln
                     for ln in new_lines]
    write(main, "".join(new_lines))
    return [(o, n) for _, _, o, n in plan if o != n]


def add_part(root: Path, proj: dict, kind: str, title: str) -> tuple[Path, str]:
    rule = get_rule(proj, kind)
    d = rule["dir"].strip("/")
    folder = root / d
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for f in folder.glob("*.tex") if (m := re.match(r"(\d+)-", f.name))]
    num = max(nums, default=0) + 1
    slug = slugify(title)
    if rule.get("naming") == "date":        # journal entries: 2026-12-18-calibration.tex
        target = folder / f"{_dt.date.today().isoformat()}-{slug}.tex"
    else:
        target = folder / f"{num:02d}-{slug}.tex"
    if target.exists():
        die(f"{target} already exists.")
    values = {"title": title, "slug": slug, "path": f"{d}/{target.stem}", "number": num,
              "date": today_string(), "isodate": _dt.date.today().isoformat()}
    main = root / rule.get("file", proj.get("main", "main.tex"))
    lines = main.read_text(encoding="utf-8").splitlines(keepends=True)
    idx = next((i for i, ln in enumerate(lines) if rule["marker"] in ln), None)
    if idx is None:
        die(f"couldn't find the line '{rule['marker']}' in {main.name}.\n"
            f"       Put that line back where new {plural(kind)} should go, then try again.")
    write(target, render(rule["body"], values, tex=True))
    line = render(rule["line"], values)
    lines.insert(idx, re.match(r"\s*", lines[idx]).group(0) + line + "\n")
    write(main, "".join(lines))
    return target, line


def find_all_projects(base: Path, depth: int = 4) -> list[Path]:
    found: list[Path] = []

    def walk(d: Path, level: int) -> None:
        if (d / PROJECT_FILE).exists():
            found.append(d)
            return
        if level >= depth:
            return
        try:
            kids = [c for c in d.iterdir() if c.is_dir() and not c.name.startswith((".", "_"))
                    and c.name not in ("node_modules", "build", "AppData")]
        except (PermissionError, OSError):
            return
        for c in kids:
            walk(c, level + 1)
    walk(base, 0)
    return found


def projects_base(cfg: dict, override: str | None) -> Path:
    if override:
        return Path(override).expanduser().resolve()
    if cfg.get("projects_root"):
        return Path(cfg["projects_root"]).expanduser()
    return Path.cwd()


# =========================================================================== compiling

def mirror_dirs_into_build(root: Path) -> None:
    """\\include{chapters/x} writes build/chapters/x.aux, so those folders must exist."""
    (root / "build").mkdir(exist_ok=True)
    for d in root.rglob("*"):
        if d.is_dir():
            rel = d.relative_to(root)
            if rel.parts[0] in NOT_CONTENT or rel.parts[0].startswith("."):
                continue
            (root / "build" / rel).mkdir(parents=True, exist_ok=True)


ENGINE_FLAGS = {"pdflatex": "-pdf", "lualatex": "-pdflua", "xelatex": "-pdfxe"}


def project_engine(proj: dict) -> str:
    engine = proj.get("engine") or load_config().get("engine") or "pdflatex"
    return engine if engine in ENGINE_FLAGS else "pdflatex"


def read_log(root: Path, stem: str, outdir: str = "build") -> str:
    log = root / outdir / f"{stem}.log"
    return log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""


def latex_passes(root: Path, tex: str, verbose: bool, engine: str = "pdflatex", outdir: str = "build",
                 jobname: str | None = None, pretex: str = "") -> bool:
    """Run LaTeX (+ biber or bibtex) as many times as needed, without latexmk."""
    exe = which(engine)
    if not exe:
        die(f"{engine} not found. Install MiKTeX or TeX Live, then open a new terminal"
            + ("" if engine == "pdflatex" else " (or switch back: texnew engine pdflatex)") + ".")
    job = jobname or Path(tex).stem
    out = root / outdir
    out.mkdir(parents=True, exist_ok=True)
    source = f"{pretex}\\input{{{tex}}}" if pretex else tex

    def latex() -> bool:
        cmd = [exe, *LATEX_FLAGS, f"-output-directory={outdir}", f"-jobname={job}", source]
        return run(cmd, root, verbose).returncode == 0

    first_build = not (out / f"{job}.aux").exists()
    ok = latex()
    passes = 1
    log = read_log(root, job, outdir)
    bcf, bbl, aux = out / f"{job}.bcf", out / f"{job}.bbl", out / f"{job}.aux"
    bibs = list(content_files(root, {".bib"}))
    bib_newer = bbl.exists() and any(b.stat().st_mtime > bbl.stat().st_mtime for b in bibs)
    if bcf.exists():                                   # biblatex
        if not bbl.exists() or bib_newer or "rerun Biber" in log or "(re)run Biber" in log:
            biber = which("biber")
            if biber:
                run([biber, "--input-directory", outdir, "--output-directory", outdir, job], root, verbose)
                ok, passes = latex(), passes + 1
                log = read_log(root, job, outdir)
            else:
                print("(biber not found - bibliography skipped)")
    elif aux.exists() and "\\bibdata" in read(aux):    # classic BibTeX (journal classes)
        if not bbl.exists() or bib_newer or re.search(r"Citation .*undefined", log):
            bibtex = which("bibtex")
            if bibtex:
                run([bibtex, f"{outdir}/{job}"], root, verbose)
                ok, passes = latex(), passes + 1
                log = read_log(root, job, outdir)
            else:
                print("(bibtex not found - bibliography skipped)")
    if first_build and passes == 1:      # page positions (covers) and references need a 2nd pass
        ok = latex()
        log = read_log(root, job, outdir)
    for _ in range(2):
        if re.search(r"Rerun to get|Label\(s\) may have changed|Please rerun LaTeX", log):
            ok = latex()
            log = read_log(root, job, outdir)
    return ok


def manual_build(root: Path, main: str, verbose: bool) -> bool:
    return latex_passes(root, main, verbose, "pdflatex")


def do_build(root: Path, proj: dict, verbose: bool = False, manual: bool = False,
             quiet_macros: bool = False, jobname: str | None = None, pretex: str = "") -> bool:
    sync_macros(root, quiet=quiet_macros)
    mirror_dirs_into_build(root)
    main = proj.get("main", "main.tex")
    engine = project_engine(proj)
    cfg = load_config()
    lmk = which("latexmk")
    if lmk and cfg.get("latexmk", True) and not manual:
        cmd = [lmk, ENGINE_FLAGS[engine], *LATEX_FLAGS, "-outdir=build"]
        if jobname:
            cmd.append(f"-jobname={jobname}")
        if pretex:
            cmd.append(f"-usepretex={pretex}")
        r = run(cmd + [main], root, verbose)
        out = r.stdout or ""
        if r.returncode != 0 and re.search(r"perl", out, re.I) and \
                re.search(r"not found|could not|cannot find|script engine", out, re.I):
            print("latexmk needs Perl, which isn't installed. Compiling directly instead "
                  "(and remembering that for next time).")
            cfg["latexmk"] = False
            save_config(cfg)
            return latex_passes(root, main, verbose, engine, "build", jobname, pretex)
        return r.returncode == 0
    return latex_passes(root, main, verbose, engine, "build", jobname, pretex)


def report(root: Path, proj: dict, ok: bool, quiet_success: bool = False,
           jobname: str | None = None, outdir: str = "build") -> None:
    stem = jobname or Path(proj.get("main", "main.tex")).stem
    log = read_log(root, stem, outdir)
    pdf = root / outdir / f"{stem}.pdf"
    pages = re.search(r"Output written on .*?\((\d+)\s+pages?", log, re.S)
    errors: list[str] = []
    for ln in log.splitlines():
        if re.match(r"^(\./)?[^\s:]+\.(tex|sty|cls):\d+: ", ln) or ln.startswith("! "):
            if ln not in errors:
                errors.append(ln)
    cites = sorted(set(re.findall(r"Citation [`']([^']+)'", log)))
    refs = sorted(set(re.findall(r"Reference [`']([^']+)'", log)))
    if ok and pdf.exists():
        if not quiet_success:
            print(f"Built {pdf.relative_to(root).as_posix()}" + (f" ({pages.group(1)} pages)" if pages else ""))
    else:
        print("Build failed." + (f" Last good PDF: {pdf.relative_to(root).as_posix()}" if pdf.exists() else ""))
    for e in errors[:8]:
        print(f"  error: {e}")
    if cites:
        print(f"  citations not found: {', '.join(cites[:10])}  (check the keys / `texnew cite`)")
    if refs:
        print(f"  labels not found: {', '.join(refs[:10])}")
    if errors or not ok:
        print(f"  full log: {outdir}/{stem}.log")


def snapshot(root: Path) -> dict:
    snap = {}
    for p in content_files(root, WATCH_EXT):
        try:
            snap[str(p)] = p.stat().st_mtime
        except OSError:
            pass
    return snap


# =========================================================================== bibliography

def parse_bibtex(text: str) -> list[tuple[str, str, dict]]:
    entries = []
    head = re.compile(r"@(\w+)\s*\{")
    field = re.compile(r"([A-Za-z][\w\-:]*)\s*=\s*")
    i, n = 0, len(text)
    while True:
        m = head.search(text, i)
        if not m:
            break
        etype = m.group(1).lower()
        if etype in ("comment", "preamble", "string"):
            i = m.end()
            continue
        k = text.find(",", m.end())
        if k == -1:
            break
        key, fields, p = text[m.end():k].strip(), {}, k + 1
        while p < n:
            while p < n and text[p] in " \t\r\n,":
                p += 1
            if p >= n or text[p] == "}":
                p += 1
                break
            fm = field.match(text, p)
            if not fm:
                break
            name, p = fm.group(1).lower(), fm.end()
            if p < n and text[p] == "{":
                depth, start = 0, p
                while p < n:
                    if text[p] == "{":
                        depth += 1
                    elif text[p] == "}":
                        depth -= 1
                        if depth == 0:
                            p += 1
                            break
                    p += 1
                value = text[start + 1:p - 1]
            elif p < n and text[p] == '"':
                end = text.find('"', p + 1)
                value, p = text[p + 1:end], end + 1
            else:
                vm = re.compile(r"[^,}\s]+").match(text, p)
                value, p = (vm.group(0), vm.end()) if vm else ("", p)
            fields[name] = " ".join(value.split())
        entries.append((etype, key, fields))
        i = p
    return entries


def fetch_bibtex(ident: str) -> tuple[str, dict]:
    ident = ident.strip()
    doi = re.search(r"10\.\d{4,9}/[^\s\"<>]+", ident)
    arxiv = re.search(r"(?i)(?:arxiv[:/]|abs/|pdf/|^)(\d{4}\.\d{4,5})(v\d+)?", ident)
    if doi:
        url = "https://doi.org/" + doi.group(0).rstrip(".,;)")
        accept = "application/x-bibtex; charset=utf-8"
    elif arxiv:
        url, accept = f"https://arxiv.org/bibtex/{arxiv.group(1)}", "text/plain"
    else:
        raise ValueError("doesn't look like a DOI (10.xxxx/...) or an arXiv id (2101.01234)")
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": f"texnew/{VERSION}"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read().decode("utf-8", errors="replace")
    entries = parse_bibtex(data)
    if not entries:
        raise ValueError("the server didn't return a BibTeX entry")
    etype, _, fields = entries[0]
    if doi and "doi" not in fields:
        fields["doi"] = doi.group(0)
    return etype, fields


_STOP = {"a", "an", "the", "on", "of", "in", "for", "and", "to", "with", "from", "can", "is", "are", "by", "at"}


def make_key(fields: dict, taken: set[str]) -> str:
    authors = fields.get("author", "") or fields.get("editor", "")
    first = re.split(r"\s+and\s+", authors)[0] if authors else "anon"
    surname = first.split(",")[0] if "," in first else (first.split() or ["anon"])[-1]
    surname = re.sub(r"[^a-z]", "", slugify(re.sub(r"\\.|[{}]", "", surname))) or "anon"
    year = (fields.get("year") or fields.get("date", "")[:4] or "nd").strip("{}")
    words = [w for w in re.findall(r"[A-Za-z]+", tex_unescape(fields.get("title", ""))) if w.lower() not in _STOP]
    base = f"{surname}{year}{words[0].lower() if words else ''}"
    key, n = base, 0
    while key in taken:
        key = base + "abcdefghijklmnopqrstuvwxyz"[n % 26] * (n // 26 + 1)
        n += 1
    return key


_MONTHS = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"}
_FIELD_ORDER = ["author", "editor", "title", "journal", "journaltitle", "booktitle", "year", "date",
                "volume", "number", "pages", "publisher", "address", "edition", "isbn", "doi",
                "eprint", "archiveprefix", "eprinttype", "primaryclass", "url"]


def format_entry(etype: str, key: str, fields: dict) -> str:
    f = dict(fields)
    if "doi" in f and "url" in f and "doi.org" in f["url"]:
        del f["url"]
    if "pages" in f:
        f["pages"] = re.sub(r"\s*[\u2013\u2014-]+\s*", "--", f["pages"])
    names = [k for k in _FIELD_ORDER if k in f] + sorted(k for k in f if k not in _FIELD_ORDER)
    width = max((len(k) for k in names), default=0)
    def value(k: str) -> str:
        v = f[k]
        if k == "month" and v.lower()[:3] in _MONTHS:
            return v.lower()[:3]                 # biblatex wants the bare macro: month = may
        return "{" + v + "}"
    body = ",\n".join(f"  {k.ljust(width)} = {value(k)}" for k in names)
    return f"@{etype}{{{key},\n{body}\n}}\n"


def project_bib(root: Path, proj: dict) -> Path:
    if proj.get("bib"):
        return root / proj["bib"]
    for f in content_files(root, {".tex"}):
        m = re.search(r"\\addbibresource\{([^}]+)\}", read(f))
        if m:
            return root / m.group(1)
    die("couldn't find the bibliography file (no \\addbibresource in the project).")


# =========================================================================== word counting

def count_words(text: str) -> int:
    text = "\n".join(strip_comment(ln) for ln in text.splitlines())
    text = re.sub(r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath|tikzpicture|"
                  r"axis|tabular|verbatim|lstlisting|minted)(\*?)\}.*?\\end\{\1\2\}", " ", text, flags=re.S)
    text = re.sub(r"\$\$.*?\$\$|\$[^$]*\$|\\\[.*?\\\]|\\\(.*?\\\)", " ", text, flags=re.S)
    text = re.sub(r"\\(label|ref|cref|Cref|eqref|autoref|cite\w*|textcite|parencite|autocite|"
                  r"includegraphics|input|include|addbibresource|usepackage|documentclass|"
                  r"graphicspath|url|href|hypersetup|newcommand|renewcommand|providecommand|begin|end|"
                  r"vspace|hspace|setlength|qty|SI|num|unit)\*?(\[[^\]]*\])*(\{[^{}]*\})?", " ", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?(\[[^\]]*\])?", " ", text)
    text = re.sub(r"[{}\\&~]", " ", text)
    return sum(1 for w in text.split() if re.search(r"[A-Za-z0-9]", w))


def walk_inputs(root: Path, file: Path | None, seen: set | None = None, text: str | None = None) -> list[Path]:
    """Files pulled in by \\input/\\include, recursively, in order (from a file or a piece of text)."""
    seen = seen if seen is not None else set()
    out: list[Path] = []
    if text is None:
        if file is None or not file.exists() or file in seen:
            return out
        seen.add(file)
        text = read(file)
    for ln in text.splitlines():
        for m in re.finditer(r"\\(?:input|include|subfile)\{([^}]+)\}", strip_comment(ln)):
            name = m.group(1).strip()
            target = root / (name if name.endswith(".tex") else name + ".tex")
            if target.exists():
                out.append(target)
                out.extend(walk_inputs(root, target, seen))
    return out


def flatten(root: Path, file: Path, used: set[Path]) -> str:
    used.add(file.resolve())
    out = []
    for ln in read(file).splitlines(keepends=True):
        code = strip_comment(ln)
        if "\\includeonly" in code:
            out.append("% " + ln)
            continue
        m = re.search(r"\\(input|include)\{([^}]+)\}", code)
        if m:
            name = m.group(2).strip()
            target = root / (name if name.endswith(".tex") else name + ".tex")
            if target.exists() and target.resolve() not in used:
                inner = flatten(root, target, used)
                if m.group(1) == "include":
                    inner = "\\clearpage\n" + inner + "\\clearpage\n"
                out.append(ln[:m.start()] + f"% --- {name} ---\n" + inner + ln[m.end():])
                continue
        out.append(ln)
    return "".join(out)


# =========================================================================== commands: create

def pick_template(templates: dict[str, Path]) -> str:
    names = list(templates)
    print("What do you want to make?\n")
    for i, name in enumerate(names, 1):
        print(f"  {i}. {name:<11} {template_meta(templates[name]).get('description', '')}")
    print()
    while True:
        ans = ask("Number or name")
        if ans.isdigit() and 1 <= int(ans) <= len(names):
            return names[int(ans) - 1]
        if ans in templates:
            return ans


def parse_sets(items: list[str] | None) -> dict:
    out = {}
    for item in items or []:
        if "=" not in item:
            die(f"--set needs KEY=VALUE, got '{item}'")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def print_tree(root: Path, max_depth: int = 2) -> None:
    def walk(d: Path, prefix: str, depth: int) -> None:
        entries = [e for e in sorted(d.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
                   if e.name not in (".git", ".gitkeep")]
        for i, e in enumerate(entries):
            last = i == len(entries) - 1
            print(f"{prefix}{'`-- ' if last else '|-- '}{e.name}{'/' if e.is_dir() else ''}")
            if e.is_dir() and depth < max_depth and not e.name.startswith("."):
                walk(e, prefix + ("    " if last else "|   "), depth + 1)
    print(f"{root.name}/")
    walk(root, "", 1)


def git_init(dest: Path, message: str) -> None:
    git = which("git")
    if not git:
        print("(git not found - skipped)")
        return
    run([git, "init", "-q"], dest, False)
    run([git, "add", "-A"], dest, False)
    r = run([git, "commit", "-q", "-m", message], dest, False)
    if r.returncode != 0:
        print("git: repository created, but the first commit failed. Set your name once with\n"
              '     git config --global user.name "Your Name"  and  git config --global user.email you@example.com')


def cmd_new(args: argparse.Namespace) -> None:
    cfg = load_config()
    templates = template_dirs()
    if not templates:
        die(f"no templates found in {BUILTIN_TEMPLATES}")
    interactive = args.interactive or args.type is None or args.title is None
    if interactive and not is_terminal():
        die('give a template and a title, e.g.  texnew book "My Book"')
    if args.type is None:
        args.type = pick_template(templates)
    args.type = template_aliases().get(args.type, args.type) if args.type not in templates else args.type
    if args.type not in templates:
        die(f"no template called '{args.type}'. Available: {', '.join(templates)}")
    tfolder = templates[args.type]
    meta = template_meta(tfolder)
    while not args.title:
        args.title = ask("Title")

    author = args.author or cfg.get("author") or ""
    if interactive:
        author = ask("Author", author or getpass.getuser())
    author = author or getpass.getuser()

    values = {k: v for k, v in cfg.items() if isinstance(v, str) and k not in NOT_PLACEHOLDERS}
    values.update(title=args.title, author=author, date=today_string(), isodate=_dt.date.today().isoformat(), isomonth=_dt.date.today().strftime("%Y-%m"),
                  year=str(_dt.date.today().year), type=args.type)
    given = parse_sets(args.set)
    asked_config = []
    RAW_KEYS.update(f["key"] for f in meta.get("fields", []) if f.get("raw"))
    for fld in meta.get("fields", []):
        key = fld["key"]
        if key in given:
            continue
        default = str(cfg.get(key) or render(fld.get("default", ""), values))
        if interactive or (not default and is_terminal() and not args.yes):
            given[key] = ask(fld.get("prompt", key), default)
            if key in DEFAULT_CONFIG and given[key] and not cfg.get(key):
                asked_config.append(key)
        else:
            given[key] = default
    values.update(given)
    for fld in meta.get("fields", []):      # multi-line fields: "line one; line two" -> line one\\ line two
        if fld.get("lines") and values.get(fld["key"]):
            values[fld["key"]] = "\\\\".join(tex_escape(x.strip()) for x in values[fld["key"]].split(";"))
            RAW_KEYS.add(fld["key"])
    lab = need_lab()
    values["lab_root"] = lab.as_posix()
    RAW_KEYS.add("lab_root")
    values["palette"] = args.palette or given.get("palette") or cfg.get("palette") or "ot"
    values["paper"] = args.paper or "none"
    engine = args.engine or cfg.get("engine") or "pdflatex"
    if args.font:
        print("note: --font no longer applies; LaTeX-lab's classes set the typeface.")
    for key, allowed in (("palette", PALETTES + ["print"]), ("paper", PAPERS)):
        if values[key] not in allowed:
            die(f"'{values[key]}' isn't a {key}. Choose from: {', '.join(allowed)}")
    if engine not in LATEXMK_MODE:
        die(f"'{engine}' isn't an engine. Choose from: {', '.join(LATEXMK_MODE)}")
    if "palette" in given:
        given["palette"] = values["palette"]

    parts = split_list(args.parts) if args.parts else None
    kind = meta.get("parts_kind") or next(iter(meta.get("add", {})), "")
    if interactive and parts is None and kind:
        ans = ask(f"{plural(kind).capitalize()} to start with, comma-separated (Enter = template's own)")
        parts = split_list(ans) if ans else None
    use_git = (args.git or bool(cfg.get("git"))) and not args.no_git
    if interactive and not args.git and not args.no_git:
        use_git = confirm("Set up git?", use_git)

    slug = slugify(args.name or args.title)
    values["slug"] = slug
    if args.dir:
        base = Path(args.dir).expanduser()
    elif cfg.get("projects_root") and not args.here:
        base = Path(cfg["projects_root"]).expanduser() / meta.get("folder", args.type + "s")
    else:
        base = Path.cwd()
    dest = (base / slug).resolve()
    inside = next((d for d in dest.parents if (d / PROJECT_FILE).exists()), None)
    if inside:
        die(f"that would put a new project inside the project '{inside.name}'.\n"
            f"       cd out of it first, or pass --dir <another folder>.")
    if dest.exists() and any(dest.iterdir()):
        die(f"'{dest}' already exists and is not empty. Pick another title or use --name.")

    dest.mkdir(parents=True, exist_ok=True)
    common = common_dir_for(tfolder)
    if common:
        copy_tree(common, dest, values)
    copy_tree(tfolder, dest, values, skip=("variants",))
    if meta.get("variant_field"):          # e.g. the journal for a paper: variants/<journal>/main.tex
        choice = values.get(meta["variant_field"]) or meta.get("variant_default", "")
        vdir = tfolder / "variants" / choice
        if not vdir.is_dir():
            options = sorted(d.name for d in (tfolder / "variants").iterdir() if d.is_dir())
            shutil.rmtree(dest)
            die(f"'{choice}' isn't one of: {', '.join(options)}")
        copy_tree(vdir, dest, values)
    if meta.get("macros", True):
        (dest / MACROS_NAME).write_bytes(ensure_shared_macros().read_bytes())
    for name in meta.get("shared", []):       # e.g. texnew-deco.sty, cover.tex
        src = SHARED_DIR / name
        if src.exists():
            write(dest / name, render(src.read_text(encoding="utf-8"), values, tex=src.suffix in TEX_LIKE))

    project = {
        "texnew": VERSION, "template": args.type, "title": args.title, "author": author,
        "latex_lab": lab_info(lab),
        "created": _dt.date.today().isoformat(), "main": meta.get("main", "main.tex"),
        "bib": meta.get("bib", ""), "parts_kind": kind, "fields": given, "add": meta.get("add", {}),
    }
    for extra in ("abbreviations", "variants", "deadlines", "naming"):
        if meta.get(extra):
            project[extra] = meta[extra]
    project["engine"] = meta.get("engine") or engine
    write(dest / PROJECT_FILE, json.dumps(project, indent=2) + "\n")
    set_latexmk_engine(dest, project["engine"])

    if parts and kind:
        main = main_file(dest, project)
        text = main.read_text(encoding="utf-8")
        starters = meta.get("starter", [])
        for rel in starters:
            (dest / (rel + ".tex")).unlink(missing_ok=True)
            text = "".join(ln for ln in text.splitlines(keepends=True)
                           if "{" + rel + "}" not in ln or ln.lstrip().startswith("%"))
        write(main, text)
        first = None
        for t in parts:
            target, _ = add_part(dest, project, kind, t)
            first = first or target
        if first and starters:   # point commented hints (e.g. % \includeonly{...}) at the new first part
            new_rel = first.relative_to(dest).with_suffix("").as_posix()
            text = main.read_text(encoding="utf-8")
            for rel in starters:
                text = text.replace("{" + rel + "}", "{" + new_rel + "}")
            write(main, text)

    if args.palette or args.paper:            # decorations asked for at creation
        set_otdeco(dest, project, {"palette": values["palette"], "paper": values["paper"]}, quiet=True)
    if args.cover:
        add_cover(dest, project, argparse.Namespace(palette=args.palette, course=None, formula=None,
                                                    semester=None), quiet=True)

    if use_git:
        git_init(dest, f"Start {args.type}: {args.title}")

    li = project["latex_lab"]
    print(f"\nCreated {args.type} '{args.title}' in {dest}")
    print(f"Classes from LaTeX-lab {li.get('commit', '')[:7] or ''} ({li['root']})\n")
    print_tree(dest)
    print(f"\nNext:  cd \"{dest}\"")
    adds = list(project["add"]) + ["figure", "table"]
    if kind:
        print(f"       texnew add {kind} \"Title\"     (can add: {', '.join(adds)})")
    print("       texnew build --open")
    for key in asked_config:
        print(f"Tip: save it so you're not asked again:  texnew config {key} \"{given[key]}\"")


def cmd_add(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    if args.kind == "cover":
        return add_cover(root, proj, args)
    if args.kind == "kit":
        return add_kit(root, proj, args.title)
    if args.kind in ("abbr", "abbreviation", "symbol"):
        return add_list_entry(root, proj, args, symbol=args.kind == "symbol")
    if args.kind == "deadline":
        return add_deadline(root, proj, args)
    if not args.title:
        die(f'give a title, e.g.  texnew add {args.kind} "Title"'
            + ("  (for a figure: the image file)" if args.kind == "figure" else ""))
    if args.kind == "figure":
        return add_figure(root, proj, args)
    if args.kind == "table":
        return add_table(root, proj, args)
    target, line = add_part(root, proj, args.kind, args.title)
    print(f"Added {args.kind}: {target.relative_to(root).as_posix()}")
    print(f"Linked in {main_file(root, proj).name}: {line}")


def insert_after_line(path: Path, pattern: str, new_line: str) -> bool:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for i, ln in enumerate(lines):
        if re.search(pattern, strip_comment(ln)):
            lines.insert(i + 1, new_line + "\n")
            write(path, "".join(lines))
            return True
    return False


OT_COVER = r"""% Cover page (LaTeX-lab otdeco) - change anything here, then rebuild.
% Palettes: ot, mint, peach, lavender, sky, rose, lemon, sage, coral, print  (see them: texnew palettes --preview)
% \otkeyformula is LaTeX maths without the $...$. Leave a line's braces empty to leave that item off.
\otpalette{{{palette}}}
\otcourse{{{course}}}
\ottopic{{{topic}}}
\otkeyformula{{{keyformula}}}
\otsemester{{{semester}}}
\otstudent{{{author}}}
\otmakecover
"""


def _preamble_files(root: Path, proj: dict) -> list[Path]:
    main = main_file(root, proj)
    return [main] + walk_inputs(root, main)


def _otdeco_line(root: Path, proj: dict):
    """(file, match) for the \\usepackage[...]{otdeco} line, or (None, None)."""
    for f in _preamble_files(root, proj):
        if not f.exists():
            continue
        m = re.search(r"(?m)^[ \t]*\\usepackage(\[([^\]]*)\])?\{otdeco\}", read(f))
        if m:
            return f, m
    return None, None


def set_otdeco(root: Path, proj: dict, settings: dict, quiet: bool = False) -> None:
    """Load otdeco (if needed) and set its options, e.g. {"palette": "sky", "paper": "dots"}."""
    f, m = _otdeco_line(root, proj)
    if f is None:
        opts = ", ".join(f"{k}={v}" for k, v in settings.items() if v and not (k == "paper" and v == "none"))
        line = f"\\usepackage[{opts}]{{otdeco}}" if opts else "\\usepackage{otdeco}"
        _add_usepackage(root, proj, "otdeco", line=line)
        return
    pairs = [o.strip() for o in (m.group(2) or "").split(",") if o.strip()]
    kv = {o.split("=", 1)[0].strip(): (o.split("=", 1)[1].strip() if "=" in o else None) for o in pairs}
    kv.update({k: v for k, v in settings.items() if v})
    opts = ", ".join(k if v is None else f"{k}={v}" for k, v in kv.items())
    text = read(f)
    text = text[:m.start()] + re.match(r"[ \t]*", m.group(0)).group(0) + \
        (f"\\usepackage[{opts}]{{otdeco}}" if opts else "\\usepackage{otdeco}") + text[m.end():]
    write(f, text)
    if not quiet:
        print(f"Updated {f.relative_to(root).as_posix()}: \\usepackage[{opts}]{{otdeco}}")


def add_cover(root: Path, proj: dict, args: argparse.Namespace, quiet: bool = False) -> None:
    if uses_legacy_class(root, proj):
        return add_cover_legacy(root, proj, args)
    if proj.get("template") in ("slides", "poster", "letter", "cv", "quiz"):
        die(f"a {proj.get('template')} has its own first page; the cover is for notes, reports and books.")
    cover = root / "cover.tex"
    if cover.exists():
        die("this project already has cover.tex - edit it (or delete it to start again).")
    cfg = load_config()
    fields = proj.get("fields", {})
    palette = args.palette or cfg.get("palette") or "ot"
    if palette not in PALETTES + ["print"]:
        die(f"'{palette}' isn't a palette. Choose from: {', '.join(PALETTES)}, print")
    title = proj.get("title", root.name)
    course = args.course or fields.get("course") or title
    values = {"course": course, "topic": title if course != title else "", "palette": palette,
              "keyformula": args.formula or fields.get("keyformula", ""),
              "semester": args.semester or fields.get("semester") or cfg.get("semester", ""),
              "author": proj.get("author", "")}
    RAW_KEYS.add("keyformula")
    write(cover, render(OT_COVER, values, tex=True))
    if _otdeco_line(root, proj)[0] is None:
        _add_usepackage(root, proj, "otdeco")
    main = main_file(root, proj)
    insert_after_line(main, r"\\begin\{document\}", "\\input{cover}")
    if not quiet:
        print(f"Added cover.tex ({palette}); main.tex now starts with \\input{{cover}} (otdeco is loaded).")
        print("Change the course, palette, formula etc. in cover.tex, then: texnew build --open")


def add_cover_legacy(root: Path, proj: dict, args: argparse.Namespace) -> None:
    SHARED_DIR = LEGACY_DIR           # texnew 3.0 cover for projects on the texnew class
    if proj.get("template") == "slides":
        die("slides already open with a title slide; the cover is for page documents.")
    cover = root / "cover.tex"
    if cover.exists():
        die("this project already has cover.tex - edit it (or delete it to start again).")
    cfg = load_config()
    fields = proj.get("fields", {})
    palette = args.palette or fields.get("palette") or cfg.get("palette") or "mint"
    palette = "mint" if palette == "ot" else palette
    if palette not in LEGACY_PALETTES:
        die(f"'{palette}' isn't a palette. Choose from: {', '.join(LEGACY_PALETTES)}")
    title = proj.get("title", root.name)
    course = args.course or fields.get("course") or title
    values = {"course": course, "topic": title if course != title else "", "palette": palette,
              "keyformula": args.formula or fields.get("keyformula", ""),
              "semester": args.semester or fields.get("semester") or cfg.get("semester", ""),
              "author": proj.get("author", "")}
    RAW_KEYS.add("keyformula")
    write(cover, render((SHARED_DIR / "cover.tex").read_text(encoding="utf-8"), values, tex=True))
    if not (root / DECO_NAME).exists():
        shutil.copyfile(SHARED_DIR / DECO_NAME, root / DECO_NAME)

    main = main_file(root, proj)
    files = [main] + walk_inputs(root, main)
    if not any(re.search(r"\\usepackage(\[[^]]*\])?\{texnew-deco\}", strip_comment(read(f)))
               for f in files):
        if not any(insert_after_line(f, r"\\usepackage\{mymacros\}", "\\usepackage{texnew-deco}")
                   for f in files):
            lines = main.read_text(encoding="utf-8").splitlines(keepends=True)
            i = next(i for i, ln in enumerate(lines) if "\\begin{document}" in strip_comment(ln))
            lines.insert(i, "\\usepackage{texnew-deco}\n")
            write(main, "".join(lines))
    insert_after_line(main, r"\\begin\{document\}", "\\input{cover}")
    text = main.read_text(encoding="utf-8")
    text, n = re.subn(r"(?m)^(\s*)\\maketitle\b", r"\1% \\maketitle   (the cover replaces this)", text, count=1)
    write(main, text)
    print(f"Added cover.tex ({palette}) and {DECO_NAME}; main.tex now starts with \\input{{cover}}.")
    if n:
        print("Commented out \\maketitle, since the cover replaces it.")
    elif proj.get("template") in ("labreport", "thesis", "book", "assignment"):
        print("Your existing title page is still there too - delete its line in main.tex if the cover replaces it.")
    print("Change the course, palette, formula etc. in cover.tex, then: texnew build --open")


def resolve_into(root: Path, proj: dict, into: str) -> Path:
    if into.isdigit() and proj.get("parts_kind"):
        _, _, parts = list_parts(root, proj, proj["parts_kind"])
        return parts[pick_part(parts, into, proj["parts_kind"])]["file"]
    for cand in (Path(into), root / into, Path(into + ".tex"), root / (into + ".tex")):
        if cand.is_file():
            return cand.resolve()
    die(f"can't find '{into}' (give a .tex file, or a {proj.get('parts_kind') or 'part'} number).")


def deliver(root: Path, proj: dict, snippet: str, into: str | None, what: str) -> None:
    if into:
        target = resolve_into(root, proj, into)
        text = target.read_text(encoding="utf-8")
        last_frame = text.rfind("\\end{frame}")
        if last_frame != -1:      # beamer: content outside a frame isn't shown, so go inside the last one
            indented = "\n".join("  " + ln for ln in snippet.splitlines())
            write(target, text[:last_frame].rstrip("\n") + "\n" + indented + "\n" + text[last_frame:])
        else:
            write(target, text.rstrip("\n") + "\n\n" + snippet + "\n")
        print(f"Added the {what} to the end of {target.relative_to(root).as_posix()}")
    else:
        print("\n" + snippet + "\n")
        if to_clipboard(snippet):
            print("(copied - paste it where you want it)")


def main_class(root: Path, proj: dict) -> str:
    """The document class of the main file, e.g. 'scrlttr2'."""
    m = re.search(r"\\documentclass\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}", read(main_file(root, proj)))
    return m.group(1).strip() if m else ""


def _finds_figures(root: Path, proj: dict) -> bool:
    """Whether the project's \\graphicspath covers figures/."""
    main = main_file(root, proj)
    return any(re.search(r"\\graphicspath\{.*\{(?:\./)?figures/\}", strip_comment(ln))
               for f in [main] + walk_inputs(root, main) if f.exists() for ln in read(f).splitlines())


def add_figure(root: Path, proj: dict, args: argparse.Namespace) -> None:
    figs = (root / "figures")
    figs.mkdir(exist_ok=True)
    src = Path(args.title).expanduser()
    if not src.is_file():
        hits = [p for p in figs.rglob("*") if p.is_file() and (p.name == args.title or p.stem == args.title)]
        if not hits:
            die(f"image not found: {args.title}\n       Give the path to a .png/.jpg/.pdf file.")
        src = hits[0]
    src = src.resolve()
    if figs.resolve() in src.parents:
        img = src
    else:
        img = figs / (slugify(src.stem) + src.suffix.lower())
        if img.exists():
            die(f"figures/{img.name} already exists. Rename the image or use that one.")
        shutil.copy2(src, img)
        print(f"Copied the image to figures/{img.name}")
    name = img.relative_to(figs.resolve()).as_posix()
    if not _finds_figures(root, proj):
        name = f"figures/{name}"
    caption = tex_escape(args.caption) if args.caption else humanize(img.stem)
    image = f"  \\includegraphics[width={args.width}\\linewidth]{{{name}}}"
    label = f"fig:{slugify(img.stem)}"
    cls = main_class(root, proj)
    if cls in ("scrlttr2", "letter"):      # no figure environment: a centred picture, unnumbered
        where = _add_usepackage(root, proj, "graphicx")
        if where:
            print(f"Added \\usepackage{{graphicx}} to {where}")
        snippet = f"\\begin{{center}}\n{image}\\\\[4pt]\n  {{\\small {caption}}}\n\\end{{center}}"
        refer = ""
    elif cls == "tikzposter":              # no floats: the class has its own numbered figure
        snippet = f"\\begin{{tikzfigure}}[{{{caption}}}]\n  \\label{{{label}}}\n{image}\n\\end{{tikzfigure}}"
        refer = f"Fig.~\\ref{{{label}}}"
    else:
        snippet = (f"\\begin{{figure}}[htbp]\n  \\centering\n{image}\n"
                   f"  \\caption{{{caption}}}\n  \\label{{{label}}}\n\\end{{figure}}")
        refer = f"\\cref{{{label}}}"
    deliver(root, proj, snippet, args.into, "figure")
    if refer:
        print(f"Refer to it with {refer}")


def add_table(root: Path, proj: dict, args: argparse.Namespace) -> None:
    tables = root / "tables"
    tables.mkdir(exist_ok=True)
    slug = slugify(args.title)
    target = tables / f"{slug}.tex"
    if target.exists():
        die(f"tables/{target.name} already exists.")
    if args.from_csv:
        path = Path(args.from_csv).expanduser()
        if not path.is_file() and (root / args.from_csv).is_file():
            path = root / args.from_csv
        if not path.is_file():
            die(f"CSV file not found: {args.from_csv}")
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = [r for r in csv.reader(raw.splitlines(), dialect) if any(c.strip() for c in r)]
        if not rows:
            die(f"{path.name} is empty.")
        header, body = rows[0], rows[1:]
    else:
        header, body = ["Quantity", "Value", "Unit"], [["", "", ""], ["", "", ""]]
    ncol = max(len(r) for r in [header] + body)
    header = header + [""] * (ncol - len(header))
    body = [r + [""] * (ncol - len(r)) for r in body]

    def numeric(col: int) -> bool:
        vals = [r[col].strip() for r in body if r[col].strip()]
        return bool(vals) and all(re.fullmatch(r"[-+]?\d*\.?\d+([eE][-+]?\d+)?", v) for v in vals)
    spec = "".join("c" if numeric(i) else "l" for i in range(ncol))
    row = lambda cells: "    " + " & ".join(tex_escape(c.strip()) for c in cells) + " \\\\"
    # Letters have no table environment and posters allow no floats: both get a centred table, unnumbered.
    plain = main_class(root, proj) in ("scrlttr2", "letter", "tikzposter")
    if plain:
        top = ["\\begin{center}", f"  \\textbf{{{tex_escape(args.title)}}}\\\\[4pt]"]
    else:
        top = ["\\begin{table}[htbp]", "  \\centering", f"  \\caption{{{tex_escape(args.title)}}}",
               f"  \\label{{tab:{slug}}}"]
    lines = [*top, f"  \\begin{{tabular}}{{{spec}}}", "    \\toprule",
             row(header), "    \\midrule", *[row(r) for r in body], "    \\bottomrule",
             "  \\end{tabular}", "\\end{center}" if plain else "\\end{table}"]
    where = _add_usepackage(root, proj, "booktabs")      # \toprule, \midrule and \bottomrule
    if where:
        print(f"Added \\usepackage{{booktabs}} to {where}")
    write(target, "\n".join(lines) + "\n")
    print(f"Created tables/{target.name}" + (f" from {Path(args.from_csv).name} ({len(body)} rows)"
                                              if args.from_csv else " (fill in the cells)"))
    deliver(root, proj, f"\\input{{tables/{slug}}}", args.into, "table")
    if not plain:
        print(f"Refer to it with \\cref{{tab:{slug}}}")


def cmd_cite(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    bib = project_bib(root, proj)
    text = bib.read_text(encoding="utf-8") if bib.exists() else ""
    existing = parse_bibtex(text)
    taken = {k for _, k, _ in existing}
    by_doi = {f.get("doi", "").lower(): k for _, k, f in existing if f.get("doi")}
    keys = []
    for ident in args.ids:
        try:
            etype, fields = fetch_bibtex(ident)
        except urllib.error.HTTPError as e:
            print(f"  {ident}: not found ({e.code})")
            continue
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"  {ident}: couldn't reach the server ({getattr(e, 'reason', e)}). Are you online?")
            continue
        except ValueError as e:
            print(f"  {ident}: {e}")
            continue
        doi = fields.get("doi", "").lower()
        if doi and doi in by_doi:
            print(f"  already in {bib.name} as {by_doi[doi]}")
            keys.append(by_doi[doi])
            continue
        key = make_key(fields, taken)
        taken.add(key)
        if doi:
            by_doi[doi] = key
        text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + format_entry(etype, key, fields)
        keys.append(key)
        title = tex_unescape(re.sub(r"[{}]", "", fields.get("title", "")))
        print(f"  added {key}: {title[:70]}{'...' if len(title) > 70 else ''}")
    if not keys:
        sys.exit(1)
    bib.parent.mkdir(parents=True, exist_ok=True)
    write(bib, text)
    keys = list(dict.fromkeys(keys))
    snippet = f"\\cite{{{','.join(keys)}}}"
    print(f"\nCite with: {snippet}" + ("   (copied)" if to_clipboard(snippet) else ""))


# =========================================================================== commands: compile & check

def cmd_build(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    variant = args.variant or ("answers" if args.answers else "handout" if args.handout else None)
    jobname, pretex = None, ""
    if variant:
        variants = proj.get("variants", {})
        if variant not in variants:
            die(f"this {proj.get('template', '')} project has no '{variant}' version."
                + (f" It has: {', '.join(variants)}" if variants else ""))
        jobname, pretex = variants[variant]["jobname"], variants[variant]["pretex"]
    print(f"Building {proj.get('main', 'main.tex')}" + (f" ({variant})" if variant else "") + " ...")
    ok = do_build(root, proj, args.verbose, args.manual, jobname=jobname, pretex=pretex)
    report(root, proj, ok, jobname=jobname)
    pdf = root / "build" / f"{jobname or Path(proj.get('main', 'main.tex')).stem}.pdf"
    if args.open and pdf.exists():
        open_path(pdf)
    if not ok:
        sys.exit(1)


def cmd_watch(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    pdf = root / "build" / f"{Path(proj.get('main', 'main.tex')).stem}.pdf"
    print(f"Watching {root.name} - saves trigger a rebuild. Press Ctrl+C to stop.")
    print("Tip: view the PDF in VS Code or SumatraPDF; Adobe Reader locks the file and blocks rebuilds.\n")
    ok = do_build(root, proj, args.verbose, args.manual)
    report(root, proj, ok)
    if ok and pdf.exists() and not args.no_open:
        open_path(pdf)
    last = snapshot(root)
    try:
        while True:
            time.sleep(1)
            now = snapshot(root)
            if now != last:
                time.sleep(0.4)          # let the editor finish saving
                last = snapshot(root)
                print(f"[{time.strftime('%H:%M:%S')}] change detected, rebuilding ...")
                ok = do_build(root, proj, args.verbose, args.manual, quiet_macros=True)
                report(root, proj, ok)
                last = snapshot(root)
    except KeyboardInterrupt:
        print("\nStopped watching.")


def cmd_clean(args: argparse.Namespace) -> None:
    root, _ = find_project(args.project)
    build = root / "build"
    if build.exists():
        shutil.rmtree(build)
        print(f"Removed {build}")
    else:
        print("Nothing to clean.")


def cmd_status(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    main = main_file(root, proj)
    stem = main.stem
    print(f"{proj.get('title', root.name)}  [{proj.get('template', '?')}]  {root}")
    rec = proj.get("latex_lab") or {}
    if rec.get("commit"):
        print(f"LaTeX-lab {rec['commit'][:7]} ({rec.get('branch', '')})")
        drift = lab_drift(proj)
        if drift:
            print(drift)
    print()

    main_text = read(main)
    body_start = main_text.find("\\begin{document}")
    preamble_files = set(walk_inputs(root, None, text=main_text[:body_start])) if body_start > 0 else set()
    rows = [("main.tex (body)", count_words(main_text[max(body_start, 0):]))]
    for f in walk_inputs(root, main):
        if f in preamble_files:
            continue
        rows.append((f.relative_to(root).as_posix(), count_words(read(f))))
    width = max(len(r[0]) for r in rows)
    print("Words (approximate, text only):")
    for name, n in rows:
        if n or name != "main.tex (body)":
            print(f"  {name.ljust(width)}  {n:>6}")
    print(f"  {'total'.ljust(width)}  {sum(n for _, n in rows):>6}\n")

    todos = []
    for f in sorted(content_files(root, {".tex"})):
        for i, ln in enumerate(read(f).splitlines(), 1):
            m = re.search(r"\\TODO\{([^}]*)\}", strip_comment(ln)) or \
                re.search(r"(?<!\\)%\s*TODO:?\s*(.*)", ln)
            if m:
                todos.append(f"  {f.relative_to(root).as_posix()}:{i}  {m.group(1).strip()}")
    print(f"TODOs: {len(todos)}")
    print("\n".join(todos[:25]) + ("\n  ..." if len(todos) > 25 else ""))

    pdf = root / "build" / f"{stem}.pdf"
    print()
    if pdf.exists():
        log = read_log(root, stem)
        pages = re.search(r"Output written on .*?\((\d+)\s+pages?", log, re.S)
        newest = max((p.stat().st_mtime for p in content_files(root, WATCH_EXT)), default=0)
        stale = newest > pdf.stat().st_mtime
        print(f"PDF: build/{pdf.name}" + (f", {pages.group(1)} pages" if pages else "") +
              f", built {ago(pdf.stat().st_mtime)}" + ("  (out of date: run texnew build)" if stale else ""))
        cites = sorted(set(re.findall(r"Citation [`']([^']+)'", log)))
        refs = sorted(set(re.findall(r"Reference [`']([^']+)'", log)))
        if cites:
            print(f"  citations not found: {', '.join(cites)}")
        if refs:
            print(f"  labels not found: {', '.join(refs)}")
    else:
        print("PDF: not built yet (texnew build)")


# =========================================================================== commands: revise & check

def _extract_zip(zpath: Path, dest: Path) -> None:
    with zipfile.ZipFile(zpath) as z:
        z.extractall(dest)


def _old_version(root: Path, against: str | None, work: Path) -> tuple[Path, str]:
    """Get the earlier version to compare with: a git revision, a zip/folder, or the newest export."""
    old = work / "old"
    if against and Path(against).expanduser().exists():
        src = Path(against).expanduser().resolve()
        if src.suffix.lower() == ".zip":
            _extract_zip(src, old)
        else:
            shutil.copytree(src, old, ignore=shutil.ignore_patterns("build", ".git", "exports", "_removed"))
        return old, src.name
    git = which("git")
    in_git = bool(git) and run([git, "rev-parse", "--is-inside-work-tree"], root, False).returncode == 0
    if in_git:
        rev = against or "HEAD"
        if run([git, "rev-parse", "--verify", "--quiet", rev + "^{commit}"], root, False).returncode != 0:
            die(f"git doesn't know '{rev}'. Use a tag (see: git tag), a commit id, or HEAD~1.")
        zpath = work / "old.zip"
        r = run([git, "archive", "--format=zip", "-o", str(zpath), f"{rev}:./"], root, False)
        if r.returncode != 0:
            die(f"git couldn't export '{rev}': {(r.stdout or '').strip()[:200]}")
        _extract_zip(zpath, old)
        return old, rev if against else "the last commit (HEAD)"
    if against:
        die(f"'{against}' isn't a file or folder, and this project isn't in git.")
    zips = sorted((p for p in (root / "exports").glob("*.zip") if "-flat" not in p.name),
                  key=lambda p: p.stat().st_mtime) if (root / "exports").exists() else []
    if not zips:
        die("nothing to compare with yet. Either use git (texnew config git true, then commit),\n"
            "       or run `texnew export` now and `texnew diff` after your edits.")
    _extract_zip(zips[-1], old)
    return old, zips[-1].name


def cmd_diff(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    latexdiff = which("latexdiff")
    if not latexdiff:
        die("latexdiff not found. It comes with TeX Live; on MiKTeX install the 'latexdiff' package\n"
            "       and Strawberry Perl (https://strawberryperl.com), then open a new terminal.")
    main = main_file(root, proj)
    work = root / "build" / "diff"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    old_root, label = _old_version(root, args.against, work)
    old_main = old_root / main.name
    if not old_main.exists():
        die(f"the earlier version has no {main.name} to compare with.")
    write(work / "old.tex", flatten(old_root, old_main, set()))
    write(work / "new.tex", flatten(root, main, set()))
    print(f"Comparing with {label} ...")
    pictures = r"PICTUREENV=(?:picture|tikzpicture|axis|circuitikz|DIFnomarkup)[\w\d*@]*"
    r = subprocess.run([latexdiff, "--encoding=utf8", f"--config={pictures}",
                        "--append-safecmd=ac,acs,acl,acp,Ac,Acl,qty,num,unit,ce",
                        str(work / "old.tex"), str(work / "new.tex")],
                       cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not r.stdout.strip():
        die("latexdiff failed: " + (r.stderr or "").strip()[:400])
    write(work / "diff.tex", r.stdout)
    ok = latex_passes(root, "build/diff/diff.tex", args.verbose, project_engine(proj), "build/diff", "diff")
    report(root, proj, ok, jobname="diff", outdir="build/diff")
    pdf = work / "diff.pdf"
    if pdf.exists():
        print("Deleted text is struck through in red, new text underlined in blue.")
        if args.open:
            open_path(pdf)
    if not ok:
        sys.exit(1)


CHKTEX_SILENCED = ["-n1", "-n3", "-n24", "-n36", "-n44", "-n46"]


def cmd_lint(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    chktex = which("chktex")
    if not chktex:
        die("chktex not found. It comes with TeX Live and MiKTeX (package 'chktex').")
    main = main_file(root, proj)
    files = [main] + [f for f in walk_inputs(root, main) if f.suffix == ".tex"]
    total = 0
    for f in files:
        r = run([chktex, "-q", "-I0", *CHKTEX_SILENCED, "-f%f:%l:%c: [%n] %m\n", str(f.relative_to(root))],
                root, False)
        lines = [ln for ln in (r.stdout or "").splitlines() if re.match(r".+:\d+:\d+: \[\d+\]", ln)]
        for ln in lines:
            path, rest = ln.split(":", 1)
            print("  " + path.replace("\\", "/") + ":" + rest)
        total += len(lines)
    print(f"\n{total} suggestion{'s' if total != 1 else ''} in {len(files)} files."
          + ("" if total else " Clean!"))
    if total:
        print("Each line is file:line:column [chktex code] message. Most common fixes: '~' before \\cite\n"
              "and \\ref, '--' for number ranges, '\\ ' after an abbreviation like 'e.g.'.")


def cmd_fmt(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    tool = which("latexindent")
    if not tool:
        die("latexindent not found. It comes with TeX Live; on MiKTeX it also needs Strawberry Perl.")
    main = main_file(root, proj)
    files = [main] + [f for f in walk_inputs(root, main) if f.suffix == ".tex"]
    cruft = root / "build" / "latexindent"
    cruft.mkdir(parents=True, exist_ok=True)
    changed = 0
    for f in files:
        before = f.read_bytes()
        r = run([tool, "-s", "-w", f"-c={cruft.relative_to(root).as_posix()}/", str(f.relative_to(root))],
                root, False)
        if r.returncode != 0:
            print(f"  {f.relative_to(root).as_posix()}: latexindent failed - {(r.stdout or '').strip()[:160]}")
            continue
        if f.read_bytes() != before:
            changed += 1
            print(f"  tidied {f.relative_to(root).as_posix()}")
    print(f"{changed} of {len(files)} files tidied (backups in build/latexindent/).")


def cmd_check(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    stem = Path(proj.get("main", "main.tex")).stem
    tex_files = sorted(content_files(root, {".tex"}))
    texts = {f: "\n".join(strip_comment(ln) for ln in read(f).splitlines()) for f in tex_files}
    issues = 0

    def heading(title: str, items: list[str]) -> None:
        nonlocal issues
        if items:
            issues += len(items)
            print(f"{title} ({len(items)}):")
            for it in items[:15]:
                print(f"  {it}")
            if len(items) > 15:
                print(f"  ... and {len(items) - 15} more")
            print()

    labels: dict[str, list[str]] = {}
    for f, t in texts.items():
        for m in re.finditer(r"\\label\{([^}]+)\}", t):
            labels.setdefault(m.group(1), []).append(f.relative_to(root).as_posix())
    used = set()
    for t in texts.values():
        for m in re.finditer(r"\\(?:[cC]ref|ref|eqref|autoref|pageref|vref|cpageref)\*?\{([^}]+)\}", t):
            used.update(k.strip() for k in m.group(1).split(","))
    heading("Labels used twice", [f"{k}  in {', '.join(v)}" for k, v in labels.items() if len(v) > 1])
    heading("Figures, tables and equations never referred to in the text",
            [f"{k}  ({v[0]})" for k, v in sorted(labels.items())
             if k not in used and k.split(":")[0] in ("fig", "tab", "eq")])

    figs = root / "figures"
    missing = []
    for f, t in texts.items():
        for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", t):
            name = m.group(1).strip()
            cands = [root / name, figs / name] + [figs / (name + e) for e in (".png", ".jpg", ".jpeg", ".pdf", ".eps")] \
                + [root / (name + e) for e in (".png", ".jpg", ".jpeg", ".pdf")]
            if "#" not in name and not any(c.exists() for c in cands):
                missing.append(f"{name}  ({f.relative_to(root).as_posix()})")
    heading("Images that can't be found", missing)
    big = [f"{p.relative_to(root).as_posix()}  {p.stat().st_size // 1_000_000} MB" for p in content_files(root)
           if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".pdf") and p.stat().st_size > 5_000_000]
    heading("Large images (over 5 MB - they slow builds and bloat the PDF)", big)

    try:
        bib = project_bib(root, proj)
    except SystemExit:
        bib = None
    if bib and bib.exists():
        entries = parse_bibtex(read(bib))
        cited = set()
        nocite_all = False
        for t in texts.values():
            for m in re.finditer(r"\\(?:[a-zA-Z]*cite[a-zA-Z]*|nocite)\*?(?:\[[^\]]*\]){0,2}\{([^}]+)\}", t):
                keys = {k.strip() for k in m.group(1).split(",")}
                nocite_all = nocite_all or "*" in keys
                cited |= keys
        if not nocite_all:
            heading(f"References in {bib.name} never cited", [k for _, k, _ in entries if k not in cited])
        need = {"article": ["author", "title", "journal|journaltitle", "year|date"],
                "book": ["author|editor", "title", "publisher", "year|date"],
                "inproceedings": ["author", "title", "booktitle", "year|date"]}
        incomplete = []
        for etype, key, fields in entries:
            lacking = [n.split("|")[0] for n in need.get(etype, []) if not any(a in fields for a in n.split("|"))]
            if lacking:
                incomplete.append(f"{key}: no {', '.join(lacking)}")
        heading("References missing details", incomplete)

    log = read_log(root, stem)
    if log:
        boxes = []
        for m in re.finditer(r"Overfull \\hbox \(([\d.]+)pt too wide\) (?:in paragraph |detected )?at lines? (\d+)", log):
            if float(m.group(1)) >= 1.0:
                opened = re.findall(r"\(\./([^\s()]+\.tex)", log[:m.start()])
                boxes.append(f"{m.group(1)}pt too wide, line {m.group(2)} of {opened[-1] if opened else 'main.tex'}")
        heading("Lines sticking into the margin (overfull boxes)", boxes)
    else:
        print("(No build log yet: run texnew build to also check for lines sticking into the margin.)\n")
    print("No problems found." if not issues else f"{issues} things to look at.")


KITS = {   # name -> (what it gives, lines added to the preamble)
    "physics": ("Feynman diagrams (tikz-feynman) and \\otpercenterror; units, bra-kets and derivatives\n"
                "              already come from siunitx and physics with the OT classes",
                ["\\usepackage{otphysics}", "\\otphysicssetup{feynman}"]),
    "electronics": ("circuit diagrams (otcircuits: circuitikz in OT colours), timing diagrams, Karnaugh maps",
                    ["\\usepackage{otcircuits}", "\\otcircuitssetup{timing, kmap}"]),
    "chemistry": ("formulae and equations (\\ce), structures (\\chemfig), MO diagrams: otchem",
                  ["\\usepackage[mo]{otchem}"]),
    "maths": ("commutative diagrams (tikz-cd), geometry (tkz-euclide): otmath; annotated matrices\n"
              "              with \\otmathsetup{nicematrix} (needs LaTeX 2026-06 or newer)",
              ["\\usepackage{otmath}", "\\otmathsetup{diagrams, euclide}"]),
    "code": ("code boxes (otcode: otcode, otterminal, otalgorithm) and pseudocode (algpseudocodex)",
             ["\\usepackage{otcode}", "\\otcodesetup{pseudocode}"]),
    "minted": ("highlighted code with minted in OT colours (needs Python; on MiKTeX allow latexminted)",
               ["\\usepackage{otcode}", "\\otcodesetup{minted, pseudocode}"]),
    "data": ("plots in OT colours (otplots), tables read live from CSV (\\otcsvtable), fitted lines",
             ["\\usepackage{otplots}", "\\otplotssetup{tables}"]),
}


def _add_usepackage(root: Path, proj: dict, package: str, line: str | None = None,
                    extra: list[str] | None = None) -> str:
    """Add \\usepackage{package} (and any extra lines) to the preamble; returns where it went."""
    main = main_file(root, proj)
    files = [main] + walk_inputs(root, main)
    line = line or f"\\usepackage{{{package}}}"
    new_lines = [line] + (extra or [])
    have_pkg = any(re.search(r"\\usepackage(\[[^\]]*\])?\{" + re.escape(package) + r"\}", strip_comment(read(f)))
                   for f in files if f.exists())
    todo = [ln for ln in new_lines if not (ln == line and have_pkg)
            and not any(ln in read(f) for f in files if f.exists())]
    if not todo:
        return ""
    for pattern in (r"% texnew:kits", r"\\usepackage\{texnew-kit-[a-z]+\}",
                    r"\\usepackage\{texnew-deco\}", r"\\usepackage\{mymacros\}"):
        for f in files:
            if f.exists() and re.search(pattern, read(f)):
                lines = f.read_text(encoding="utf-8").splitlines(keepends=True)
                i = [i for i, ln in enumerate(lines) if re.search(pattern, ln)][-1]
                at = i if pattern.startswith("%") else i + 1
                lines[at:at] = [ln + "\n" for ln in todo]
                write(f, "".join(lines))
                return f.relative_to(root).as_posix()
    lines = main.read_text(encoding="utf-8").splitlines(keepends=True)
    i = next(i for i, ln in enumerate(lines) if "\\begin{document}" in strip_comment(ln))
    lines[i:i] = [ln + "\n" for ln in todo]
    write(main, "".join(lines))
    return main.name


def add_kit(root: Path, proj: dict, name: str | None) -> None:
    if not name:
        print("Kits (add one with: texnew add kit <name>):\n")
        for k, (d, _) in KITS.items():
            print(f"  {k:<12}{d}")
        return
    if name not in KITS:
        die(f"no kit called '{name}'. Kits: {', '.join(KITS)}")
    if uses_legacy_class(root, proj):
        pkg = f"texnew-kit-{name}"
        shutil.copyfile(LEGACY_DIR / "kits" / f"{pkg}.sty", root / f"{pkg}.sty")
        where = _add_usepackage(root, proj, pkg)
        example = LEGACY_DIR / "kits" / f"example-{name}.tex"
    else:
        lines = KITS[name][1]
        pkg = re.search(r"\{([^}]+)\}", lines[0]).group(1)
        where = _add_usepackage(root, proj, pkg, line=lines[0], extra=lines[1:])
        example = KITS_DIR / f"example-{name}.tex"
    if example.exists():
        (root / "examples").mkdir(exist_ok=True)
        shutil.copyfile(example, root / "examples" / f"kit-{name}.tex")
    print(f"Added the {name} kit" + (f" in {where}." if where else " (already loaded)."))
    if example.exists():
        print(f"Examples to copy from: examples/kit-{name}.tex\n"
              f"  (or see them all at once: put \\input{{examples/kit-{name}}} in a section and build)")


def add_deadline(root: Path, proj: dict, args: argparse.Namespace) -> None:
    f = root / proj.get("deadlines", "deadlines.tex")
    if not proj.get("deadlines") or not f.exists():
        die("deadlines belong to a planner (texnew planner \"Harmattan semester\").")
    if not args.title or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.title) or not args.detail:
        die('use: texnew add deadline 2027-01-15 "PHY 207 lab report"')
    try:
        _dt.date.fromisoformat(args.title)
    except ValueError:
        die(f"{args.title} isn't a real date.")
    cmd = "\\deadline" if uses_legacy_class(root, proj) else "\\otdeadline"
    write(f, read(f).rstrip("\n") + f"\n{cmd}{{{args.title}}}{{{tex_escape(args.detail)}}}\n")
    print(f"Added {args.title}: {args.detail}  (rebuild to see it on the calendar)")


def add_report_abbreviation(root: Path, proj: dict, args: argparse.Namespace, symbol: bool) -> bool:
    """Projects on otengineering[eee-report]: add an item to \\reportabbreviations{...}."""
    main = main_file(root, proj)
    text = read(main)
    m = re.search(r"\\reportabbreviations\{\\begin\{description\}(.*?)\\end\{description\}\}", text, re.S)
    if not m:
        return False
    if not args.title or not args.detail:
        die('give both parts, e.g.  texnew add abbr ADC "Analogue-to-digital converter"')
    short = f"\\ensuremath{{{args.title}}}" if symbol else tex_escape(args.title)
    long = tex_escape(args.detail) + (f" (\\unit{{{args.unit}}})" if symbol and args.unit else "")
    items = re.findall(r"\\item\[(.*?)\]\s*(.*)", m.group(1))
    if any(i[0] == short for i in items):
        die(f"'{args.title}' is already in the list of abbreviations.")
    items.append((short, long))
    items.sort(key=lambda i: re.sub(r"[^a-z]", "", i[0].lower()))
    body = "".join(f"\n  \\item[{a}] {b}" for a, b in items) + "\n"
    write(main, text[:m.start(1)] + body + text[m.end(1):])
    print(f"Added to the list of abbreviations in {main.name}: {args.title}")
    return True


def add_list_entry(root: Path, proj: dict, args: argparse.Namespace, symbol: bool) -> None:
    if add_report_abbreviation(root, proj, args, symbol):
        return
    lst = root / proj.get("abbreviations", "preamble/abbreviations.tex")
    if not lst.exists():
        die("this project has no list of abbreviations (project and itreport do).")
    if not args.title or not args.detail:
        die('give both parts, e.g.  texnew add abbr SIWES "Students Industrial Work Experience Scheme"\n'
            '                  or   texnew add symbol "\\lambda" "wavelength" --unit "\\metre"')
    text = read(lst)
    if symbol:
        key = "sym-" + slugify(args.detail)
        sort = re.sub(r"[^A-Za-z]", "", args.title) or slugify(args.detail)
        long = tex_escape(args.detail) + (f" (\\unit{{{args.unit}}})" if args.unit else "")
        entry = (f"\\DeclareAcronym{{{key}}}{{short = \\ensuremath{{{args.title}}}, long = {long},\n"
                 f"  tag = symbol, sort = {sort}}}\n")
    else:
        key = slugify(args.title)
        entry = f"\\DeclareAcronym{{{key}}}{{short = {tex_escape(args.title)}, long = {tex_escape(args.detail)}}}\n"
    if re.search(r"\\DeclareAcronym\{" + re.escape(key) + r"\}", text):
        die(f"'{key}' is already in {lst.relative_to(root).as_posix()}.")
    write(lst, text.rstrip("\n") + "\n" + entry)
    print(f"Added to {lst.relative_to(root).as_posix()}: {key}")
    if not symbol:
        print(f"In the text: \\ac{{{key}}} (first use spells it out), \\acs{{{key}}} (short), \\acl{{{key}}} (long)")


# =========================================================================== commands: reorganise

def cmd_parts(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    kinds = [args.kind] if args.kind else list(proj.get("add", {}))
    if not kinds:
        die("this project has no numbered parts.")
    for kind in kinds:
        _, _, parts = list_parts(root, proj, kind)
        print(f"{plural(kind).capitalize()}:")
        if not parts:
            print("  (none)")
        for i, p in enumerate(parts, 1):
            print(f"  {i:>2}. {part_title(p['file']):<40} {p['path']}.tex")
        print()


def cmd_move(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    _, _, parts = list_parts(root, proj, args.kind)
    i = pick_part(parts, args.item, args.kind)
    if not args.position.isdigit() or not 1 <= int(args.position) <= len(parts):
        die(f"position must be 1-{len(parts)}")
    p = parts.pop(i)
    title = part_title(p["file"])
    parts.insert(int(args.position) - 1, p)
    rewrite_parts(root, proj, args.kind, parts)
    print(f"Moved '{title}' to position {args.position}.\n")
    cmd_parts(argparse.Namespace(project=args.project, kind=args.kind))


def cmd_rename(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    _, _, parts = list_parts(root, proj, args.kind)
    i = pick_part(parts, args.item, args.kind)
    f = parts[i]["file"]
    old = part_title(f)
    if f.exists():
        text = f.read_text(encoding="utf-8")
        span = _heading_span(text)
        if span:
            write(f, text[:span[0]] + tex_escape(args.title) + text[span[1]:])
        else:
            print(f"Note: no heading was found inside {f.name}, so only the file name changes.")
    parts[i]["new_stem"] = slugify(args.title)
    rewrite_parts(root, proj, args.kind, parts)
    print(f"Renamed '{old}' to '{args.title}' (labels inside the file are unchanged, so \\cref still works).")
    cmd_parts(argparse.Namespace(project=args.project, kind=args.kind))


def cmd_remove(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    _, _, parts = list_parts(root, proj, args.kind)
    i = pick_part(parts, args.item, args.kind)
    p = parts[i]
    title = part_title(p["file"])
    if not args.yes and is_terminal() and not confirm(f"Remove {args.kind} {i + 1}, '{title}'?"):
        print("Nothing changed.")
        return
    trash = root / "_removed"
    trash.mkdir(exist_ok=True)
    dest = trash / p["file"].name
    if dest.exists():
        dest = trash / f"{p['file'].stem}-{time.strftime('%Y%m%d-%H%M%S')}.tex"
    if p["file"].exists():
        p["file"].rename(dest)
    parts.pop(i)
    rewrite_parts(root, proj, args.kind, parts)
    print(f"Removed '{title}'. The file was moved to _removed/{dest.name} (delete it when you're sure).")
    cmd_parts(argparse.Namespace(project=args.project, kind=args.kind))


# =========================================================================== commands: style & engine

def set_latexmk_engine(root: Path, engine: str) -> None:
    rc = root / ".latexmkrc"
    if rc.exists():
        text = read(rc)
        text = re.sub(r"\$pdf_mode\s*=\s*\d+;", f"$pdf_mode = {LATEXMK_MODE.get(engine, 1)};", text)
        write(rc, text)


def _class_line(text: str):
    return re.search(r"\\documentclass\[([^\]]*)\]\{texnew\}", text)


def cmd_style(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    if not uses_legacy_class(root, proj):
        return cmd_style_ot(root, proj, args)
    main = main_file(root, proj)
    text = main.read_text(encoding="utf-8")
    m = _class_line(text)
    if not m:
        die("this project doesn't use the texnew class, so there is nothing to restyle here.\n"
            "       (Slides, exams, posters, letters and journal papers have their own classes.)")
    opts = [o.strip() for o in m.group(1).split(",") if o.strip()]
    pairs = [(o.split("=", 1)[0].strip(), o.split("=", 1)[1].strip() if "=" in o else None) for o in opts]
    if not args.settings:
        print("Current look (\\documentclass options in main.tex):")
        for k, v in pairs:
            print(f"  {k:<10} {v if v is not None else ''}")
        print("\nChange with e.g.:  texnew style palette=sky font=times paper=dots headings=plain")
        for k, allowed in CLASS_KEYS.items():
            if allowed:
                print(f"  {k:<10} {', '.join(allowed)}")
        return
    changes = []
    for setting in args.settings:
        if "=" not in setting:
            die(f"use key=value, e.g. palette=sky (got '{setting}')")
        k, v = (x.strip() for x in setting.split("=", 1))
        if k not in CLASS_KEYS:
            die(f"'{k}' isn't a style option. Options: {', '.join(CLASS_KEYS)}")
        allowed = CLASS_KEYS[k]
        if allowed and v not in allowed:
            die(f"'{v}' isn't a {k}. Choose from: {', '.join(allowed)}")
        if k == "font" and v in ("charis", "noto") and project_engine(proj) == "pdflatex":
            print(f"note: {v} works best with LuaLaTeX (texnew engine lualatex).")
        for i, (pk, _) in enumerate(pairs):
            if pk == k:
                pairs[i] = (k, v)
                break
        else:
            pairs.append((k, v))
        changes.append(f"{k}={v}")
    new_opts = ", ".join(k if v is None else f"{k}={v}" for k, v in pairs)
    text = text[:m.start(1)] + new_opts + text[m.end(1):]
    write(main, text)
    cover = root / "cover.tex"
    palette = dict(pairs).get("palette")
    if palette and cover.exists() and any(c.startswith("palette=") for c in changes):
        write(cover, re.sub(r"\\pal(?:e|a)tt(?:e)\{[^}]*\}", lambda _m: f"\\palette{{{palette}}}", read(cover)))
    print(f"Updated main.tex: {', '.join(changes)}. Rebuild to see it: texnew build --open")


OT_STYLE_KEYS = {"palette": PALETTES + ["print"], "paper": PAPERS}


def cmd_style_ot(root: Path, proj: dict, args: argparse.Namespace) -> None:
    """LaTeX-lab projects keep their class's look; `style` sets the opt-in otdeco decorations."""
    f, m = _otdeco_line(root, proj)
    if not args.settings:
        if f is None:
            print("This project uses its LaTeX-lab class's look, with no otdeco decorations loaded.")
        else:
            print(f"Decorations (otdeco, in {f.relative_to(root).as_posix()}): {m.group(2) or 'defaults'}")
        print("\nAdd or change them with e.g.:  texnew style palette=sky paper=dots")
        for k, allowed in OT_STYLE_KEYS.items():
            print(f"  {k:<8} {', '.join(allowed)}")
        print("  (fonts, headings and spacing come from the class; see LaTeX-lab's docs/PUBLIC_INTERFACES.md)")
        return
    settings = {}
    for setting in args.settings:
        if "=" not in setting:
            die(f"use key=value, e.g. palette=sky (got '{setting}')")
        k, v = (x.strip() for x in setting.split("=", 1))
        if k not in OT_STYLE_KEYS:
            die(f"'{k}' isn't a decoration option here. Options: {', '.join(OT_STYLE_KEYS)}\n"
                "       (the class sets fonts, headings and spacing)")
        if v not in OT_STYLE_KEYS[k]:
            die(f"'{v}' isn't a {k}. Choose from: {', '.join(OT_STYLE_KEYS[k])}")
        settings[k] = v
    set_otdeco(root, proj, settings)
    cover = root / "cover.tex"
    if "palette" in settings and cover.exists():
        write(cover, re.sub(r"\\(ot)?palette\{[^}]*\}", lambda _m: f"\\otpalette{{{settings['palette']}}}", read(cover)))
    print("Rebuild to see it: texnew build --open")


def cmd_engine(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    current = project_engine(proj)
    if not args.name:
        print(f"This project compiles with {current}.")
        print("Switch: texnew engine lualatex   (Unicode text such as Yoruba tone marks, system fonts, MathML)\n"
              "        texnew engine pdflatex   (fastest; what Overleaf uses by default)")
        return
    if args.name not in LATEXMK_MODE:
        die(f"engines: {', '.join(LATEXMK_MODE)}")
    proj["engine"] = args.name
    write(root / PROJECT_FILE, json.dumps(proj, indent=2) + "\n")
    set_latexmk_engine(root, args.name)
    shutil.rmtree(root / "build", ignore_errors=True)
    print(f"Now compiling with {args.name} (old build files cleared).")
    if args.name == "lualatex":
        print("Type any Unicode directly (Ẹ̀kọ́, Ọ̀ṣun), and fonts can be anything installed: font=charis\n"
              "is a good choice for Yoruba (texnew style font=charis). Builds are slower than pdflatex.")
        if not which("lualatex"):
            print("note: lualatex isn't on this PATH yet - MiKTeX installs it on first use.")


META_START = "% texnew:metadata-start - set with `texnew accessible`; must stay above \\documentclass"
META_END = "% texnew:metadata-end"
NO_TAGGING = {"slides": "Beamer", "poster": "tikzposter"}


def _metadata_mode(text: str) -> str:
    if META_START not in text:
        return "off"
    block = text[text.index(META_START):text.index(META_END)]
    return "archive" if "pdfstandard" in block else "on"


def cmd_accessible(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    main = main_file(root, proj)
    text = main.read_text(encoding="utf-8")
    current = _metadata_mode(text)
    if not args.mode:
        names = {"off": "off (an ordinary PDF)", "on": "on (tagged, accessible PDF)",
                 "archive": "archive (PDF/A-2b for repositories)"}
        print(f"This project: {names[current]}.\n")
        print("texnew accessible on        tagged PDF: screen readers follow headings, lists, maths and links\n"
              "                            (needs LaTeX 2025-06-01 or newer; older installs fall back with a warning)\n"
              "texnew accessible archive   PDF/A-2b, the archival format many thesis repositories ask for\n"
              "texnew accessible off       back to an ordinary PDF")
        return
    if args.mode == "on" and proj.get("template") in NO_TAGGING:
        die(f"{NO_TAGGING[proj['template']]} can't make tagged PDFs yet (the ltx-talk class is being built for that).\n"
            "       For archiving, use:  texnew accessible archive")
    if META_START in text:
        a = text.index(META_START)
        b = text.index(META_END) + len(META_END)
        text = text[:a] + text[b:].lstrip("\n")
    lang = {"british": "en-GB", "american": "en-US", "english": "en", "french": "fr"}.get(
        (re.search(r"lang=(\w+)", text) or [None, "british"])[1], "en")
    if args.mode == "on":
        block = [META_START,
                 r"\IfFormatAtLeastTF{2025-06-01}",
                 rf"  {{\DocumentMetadata{{lang={lang}, pdfversion=2.0, tagging=on}}}}",
                 rf"  {{\DocumentMetadata{{lang={lang}}}\GenericWarning{{}}{{texnew: a tagged PDF needs LaTeX 2025-06-01 "
                 r"or newer - update MiKTeX or TeX Live. This PDF is untagged.}}",
                 META_END]
    elif args.mode == "archive":
        block = [META_START, rf"\DocumentMetadata{{lang={lang}, pdfversion=1.7, pdfstandard=a-2b}}", META_END]
    else:
        block = []
    if block:
        text = "\n".join(block) + "\n" + text
    write(main, text)
    shutil.rmtree(root / "build", ignore_errors=True)
    print({"on": "Tagged (accessible) PDF switched on.", "archive": "PDF/A-2b (archival) output switched on.",
           "off": "Back to an ordinary PDF."}[args.mode] + " Old build files cleared; run texnew build.")
    if args.mode == "on":
        print("Check the result in Adobe Acrobat (Accessibility check) or with a screen reader. If a package\n"
              "refuses to work tagged, `texnew accessible off` undoes this.")
    if args.mode == "archive":
        print("Strict repositories validate with veraPDF (free); every font is embedded automatically.")


def _provides_date(path: Path) -> str:
    m = re.search(r"\\Provides(?:Class|Package)\{[^}]+\}\[(\d{4}/\d\d/\d\d)", read(path)) if path.exists() else None
    return m.group(1) if m else ""


def sync_managed(root: Path, quiet: bool = False) -> list[str]:
    """Upgrade texnew.cls, texnew-deco.sty and kits in a project when this texnew ships newer ones."""
    updated = []
    for local in [root / "texnew.cls", root / DECO_NAME, *root.glob("texnew-kit-*.sty")]:
        if not local.exists():
            continue
        src = LEGACY_DIR / local.name if (LEGACY_DIR / local.name).exists() else LEGACY_DIR / "kits" / local.name
        if src.exists() and _provides_date(src) > _provides_date(local):
            shutil.copyfile(src, local)
            updated.append(f"{local.name} ({_provides_date(local)})")
    if updated and not quiet:
        print("Upgraded: " + ", ".join(updated))
    return updated


# =========================================================================== commands: LaTeX-lab

def _project_here(start: str | None) -> tuple[Path, dict] | None:
    """Like find_project, but quiet when there is no project."""
    here = Path(start).expanduser().resolve() if start else Path.cwd().resolve()
    for d in [here, *here.parents]:
        f = d / PROJECT_FILE
        if f.exists():
            try:
                return d, json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                return None
    return None


def lab_drift(proj: dict) -> str:
    rec, now = proj.get("latex_lab") or {}, lab_info()
    if not rec.get("commit") or not now.get("commit") or rec["commit"] == now["commit"]:
        return ""
    n = _git(Path(now["root"]), "rev-list", "--count", f"{rec['commit']}..HEAD")
    return (f"LaTeX-lab has changed since this project recorded {rec['commit'][:7]} "
            f"(now {now['commit'][:7]}{', ' + n + ' commits later' if n else ''}). "
            "Rebuild, check the PDF, then: texnew lab --record")


def cmd_lab(args: argparse.Namespace) -> None:
    root = need_lab()
    if args.what == "path":
        print(root)
        return
    found = _project_here(args.project)
    if args.record:
        if not found:
            die("run this inside a project (or pass -p <project folder>).")
        proot, proj = found
        proj["latex_lab"] = lab_info(root)
        write(proot / PROJECT_FILE, json.dumps(proj, indent=2) + "\n")
        print(f"Recorded LaTeX-lab {proj['latex_lab'].get('commit', '')[:7]} in {PROJECT_FILE}.")
        return
    info = lab_info(root)
    print(f"LaTeX-lab: {root}")
    if info.get("commit"):
        print(f"  commit {info['commit'][:7]} on {info['branch']}"
              + ("  (uncommitted changes)" if info.get("dirty") else ""))
    classes = sorted(p.stem for p in (root / "src" / "classes").glob("*.cls"))
    packages = sorted(p.stem for p in (root / "src" / "packages").glob("*.sty"))
    print(f"  classes  ({len(classes)}): {', '.join(classes)}")
    line, rows = "", []
    for name in packages:
        if len(line) + len(name) > 64:
            rows.append(line.rstrip(", "))
            line = ""
        line += name + ", "
    rows.append(line.rstrip(", "))
    print(f"  packages ({len(packages)}): " + ("\n" + " " * 16).join(rows))
    print("  reference: docs/PUBLIC_INTERFACES.md   texnew guide: docs/TEXNEW.md")
    if found:
        proot, proj = found
        rec = proj.get("latex_lab") or {}
        if rec.get("commit"):
            print(f"\nThis project ({proot.name}) records LaTeX-lab {rec['commit'][:7]}.")
            drift = lab_drift(proj)
            if drift:
                print(drift)
        elif uses_legacy_class(proot, proj):
            print(f"\nThis project ({proot.name}) was made by texnew {proj.get('texnew', '2/3')} "
                  "and uses its own texnew class, not LaTeX-lab.")


def lab_files_used(root: Path, proj: dict) -> list[Path]:
    """LaTeX-lab classes and packages the last build read (from build/<main>.fls)."""
    lab = lab_root()
    fls = root / "build" / f"{Path(proj.get('main', 'main.tex')).stem}.fls"
    if not lab or not fls.exists():
        return []
    src = (lab / "src").resolve()
    used: list[Path] = []
    for ln in read(fls).splitlines():
        if not ln.startswith("INPUT "):
            continue
        path = Path(ln[6:].strip())
        if not path.is_absolute():
            path = root / path
        try:
            path = path.resolve()
        except OSError:
            continue
        if path.suffix in (".cls", ".sty") and src in path.parents and path not in used:
            used.append(path)
    return used


# =========================================================================== commands: projects & sharing

def cmd_projects(args: argparse.Namespace) -> None:
    cfg = load_config()
    base = projects_base(cfg, args.root)
    found = []
    for d in find_all_projects(base):
        try:
            proj = json.loads((d / PROJECT_FILE).read_text(encoding="utf-8"))
        except Exception:
            continue
        mtimes = [p.stat().st_mtime for p in content_files(d, {".tex", ".bib"})]
        found.append({"path": str(d), "title": proj.get("title", d.name),
                      "template": proj.get("template", "?"), "mtime": max(mtimes, default=0)})
    if args.filter:
        f = args.filter.lower()
        found = [p for p in found if f in p["title"].lower() or f in p["template"].lower()
                 or f in p["path"].lower()]
    found.sort(key=lambda p: p["mtime"], reverse=True)
    if not found:
        print(f"No projects found under {base}."
              + ("" if cfg.get("projects_root") else "\nTip: texnew config projects_root \"<folder>\""))
        return
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    write(LAST_LIST, json.dumps([p["path"] for p in found]))
    tw = min(max(len(p["title"]) for p in found), 40)
    print(f"Projects under {base}:\n")
    for i, p in enumerate(found, 1):
        print(f"  {i:>2}. {p['title'][:40].ljust(tw)}  {p['template']:<10} {ago(p['mtime']):<15} {p['path']}")
    print("\nOpen one with:  texnew open <number>")


def cmd_open(args: argparse.Namespace) -> None:
    cfg = load_config()
    if args.target is None:
        root, _ = find_project(None)
    elif args.target.isdigit() and LAST_LIST.exists():
        paths = json.loads(LAST_LIST.read_text(encoding="utf-8"))
        n = int(args.target)
        if not 1 <= n <= len(paths):
            die("no such number - run `texnew projects` first.")
        root = Path(paths[n - 1])
    else:
        hits = [d for d in find_all_projects(projects_base(cfg, None))
                if args.target.lower() in d.name.lower()]
        if len(hits) != 1:
            die(f"'{args.target}' matches {len(hits)} projects. Use `texnew projects` and a number.")
        root = hits[0]
    if args.pdf:
        _, proj = find_project(str(root))
        pdf = root / "build" / f"{Path(proj.get('main', 'main.tex')).stem}.pdf"
        if not pdf.exists():
            die("no PDF yet - run texnew build there first.")
        open_path(pdf)
        return
    editor = which(cfg.get("editor") or "code")
    if editor and not args.folder:
        subprocess.Popen([editor, str(root)])
        print(f"Opened {root} in {cfg.get('editor') or 'code'}")
    else:
        open_path(root)
        print(f"Opened {root}")


def cmd_export(args: argparse.Namespace) -> None:
    root, proj = find_project(args.project)
    sync_macros(root, quiet=True)
    main = main_file(root, proj)
    stamp = _dt.date.today().isoformat()
    out = Path(args.out).expanduser().resolve() if args.out else \
        root / "exports" / f"{root.name}-{stamp}{'-flat' if args.flat else ''}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    skip_names = {PROJECT_FILE, ".gitkeep"}
    files = [p for p in content_files(root) if p.name not in skip_names
             and not p.relative_to(root).parts[0].startswith(".vscode") and p.resolve() != out]
    count = 0
    bundled: list[Path] = []
    if not uses_legacy_class(root, proj) and lab_root():
        stem = main.stem
        fls, pdf = root / "build" / f"{stem}.fls", root / "build" / f"{stem}.pdf"
        newest = max((p.stat().st_mtime for p in content_files(root, WATCH_EXT)), default=0)
        if not fls.exists() or not pdf.exists() or newest > pdf.stat().st_mtime:
            print("Building first, to find which LaTeX-lab files the document uses ...")
            if not do_build(root, proj, quiet_macros=True):
                die("the build failed, so the export would be incomplete. Fix it (texnew build) and try again.")
        own = {p.name for p in files}
        bundled = [f for f in lab_files_used(root, proj) if f.name not in own]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in bundled:                 # flat, beside main.tex, so Overleaf finds them
            z.write(f, f.name)
            count += 1
        if bundled:
            info = proj.get("latex_lab") or lab_info()
            z.writestr("LATEX-LAB.txt",
                       f"The .cls and .sty files beside main.tex come from LaTeX-lab"
                       f" ({info.get('commit', 'unknown commit')}), bundled by texnew export\n"
                       f"so this project builds on Overleaf or another computer without LaTeX-lab.\n")
        if args.flat:
            used: set[Path] = set()
            z.writestr(main.name, flatten(root, main, used))
            count += 1
            for p in files:
                if p.resolve() in used:          # already pasted into main.tex
                    continue
                z.write(p, p.relative_to(root).as_posix())
                count += 1
            bbl = root / "build" / f"{main.stem}.bbl"
            if bbl.exists():
                z.write(bbl, bbl.name)
                count += 1
        else:
            for p in files:
                z.write(p, p.relative_to(root).as_posix())
                count += 1
    print(f"Exported {count} files to {out} ({out.stat().st_size // 1024 + 1} KB)")
    if bundled:
        print(f"Included {len(bundled)} LaTeX-lab class/package files, so it builds without LaTeX-lab.")
    if args.flat:
        print(f"{main.name} has every \\input/\\include pasted in; {main.stem}.bbl is included for journals/arXiv.")
    else:
        print("Upload the zip to Overleaf (New Project > Upload Project) or send it as it is.")


def cmd_sync(args: argparse.Namespace) -> None:
    if args.all:
        cfg = load_config()
        base = projects_base(cfg, args.root)
        counts: dict[str, int] = {}
        for d in find_all_projects(base):
            for name in sync_managed(d, quiet=True):
                print(f"  upgraded {name}  {d}")
            r = sync_macros(d, force=args.force, quiet=True)
            counts[r] = counts.get(r, 0) + 1
            if r == "updated":
                print(f"  updated  {d}")
            elif r == "kept":
                print(f"  skipped  {d}  (its copy was edited; use --force to replace)")
        print(f"Done: {counts.get('updated', 0)} updated, {counts.get('same', 0)} already current, "
              f"{counts.get('kept', 0)} skipped.")
        return
    root, _ = find_project(args.project)
    sync_managed(root)
    r = sync_macros(root, force=args.force)
    if r == "same":
        print(f"{MACROS_NAME} is already up to date.")
    elif r == "absent":
        print(f"This project has no {MACROS_NAME} (it doesn't use the shared macros).")


def cmd_macros(args: argparse.Namespace) -> None:
    path = ensure_shared_macros()
    if args.path:
        print(path)
        return
    cfg = load_config()
    editor = which(cfg.get("editor") or "code")
    if editor:
        subprocess.Popen([editor, str(path)])
    else:
        open_path(path)
    print(f"Opened {path}\nAfter saving, `texnew build` updates the project you build; "
          f"`texnew sync --all` updates every project.")


# =========================================================================== commands: setup

def cmd_palettes(args: argparse.Namespace) -> None:
    cfg = load_config()
    if not args.preview:
        print("Cover palettes:  " + ", ".join(PALETTES))
        print(f"Your default: {cfg.get('palette') or 'ot'}   (change: texnew config palette peach)")
        print("See them all as covers:  texnew palettes --preview")
        return
    exe = which("pdflatex")
    if not exe:
        die("no LaTeX found (pdflatex). Install MiKTeX or TeX Live, then open a new terminal.")
    need_lab()
    lab_texinputs()
    out = HOME_DIR / "palette-preview"
    out.mkdir(parents=True, exist_ok=True)
    esc = tex_escape
    pages = "".join(
        f"\\otpalette{{{p}}}\\ottopic{{palette: {p}}}\\otmakecover\n" for p in PALETTES + ["print"])
    doc = ("\\documentclass[a4paper]{article}\n\\usepackage[T1]{fontenc}\n\\usepackage{lmodern}\n"
           "\\usepackage{otdeco}\n\\begin{document}\n"
           f"\\otcourse{{{esc(args.course)}}}\\otkeyformula{{{args.formula}}}"
           f"\\otsemester{{{esc(args.semester or cfg.get('semester') or 'Fall 2026')}}}"
           f"\\otstudent{{{esc(cfg.get('author') or 'John Doe')}}}\n{pages}\\end{{document}}\n")
    write(out / "palettes.tex", doc)
    print("Drawing a cover in each palette ...")
    for _ in range(2):
        r = run([exe, "-interaction=nonstopmode", "palettes.tex"], out, False)
    pdf = out / "palettes.pdf"
    if r.returncode != 0 or not pdf.exists():
        die(f"couldn't build the preview - see {out / 'palettes.log'}")
    print(f"Preview: {pdf}  (one page per palette: {', '.join(PALETTES)})")
    if not args.no_open:
        open_path(pdf)


def cmd_list(args: argparse.Namespace) -> None:
    templates = template_dirs()
    if not templates:
        die(f"no templates found in {BUILTIN_TEMPLATES} or {USER_TEMPLATES}")
    print("Templates:\n")
    for name, folder in templates.items():
        meta = template_meta(folder)
        src = "yours" if folder.parent == USER_TEMPLATES else "built-in"
        print(f"  {name:<12} {meta.get('description', '')}")
        adds = ", ".join(list(meta.get("add", {})) + ["figure", "table"]
                         + ([] if name in ("slides", "poster", "letter", "cv", "quiz") else ["cover"]))
        uses = ", ".join(meta.get("uses", []))
        also = ", ".join(meta.get("aliases", []))
        print(f"  {'':<12} uses: {uses}" + (f"   (also: {also})" if also else ""))
        print(f"  {'':<12} add: {adds}   [{src}]\n")
    print('Create one with:  texnew <template> "Title"     or just: texnew')


def cmd_config(args: argparse.Namespace) -> None:
    cfg = load_config()
    if args.key is None:
        print(f"Settings ({CONFIG_PATH}):\n")
        for k, v in cfg.items():
            print(f"  {k:<14} {v!r}")
        print('\nChange one:  texnew config author "Your Name"')
        print('Any other key (e.g. supervisor) becomes a default for template questions.')
        return
    if args.value is None:
        print(cfg.get(args.key, ""))
        return
    value: object = args.value
    if isinstance(DEFAULT_CONFIG.get(args.key), bool):
        value = args.value.lower() in ("1", "true", "yes", "on")
    elif args.key == "projects_root" and args.value:
        value = str(Path(args.value).expanduser().resolve())
    cfg[args.key] = value
    save_config(cfg)
    print(f"{args.key} = {value!r}")


def cmd_copy_template(args: argparse.Namespace) -> None:
    templates = template_dirs()
    if args.source not in templates:
        die(f"no template called '{args.source}'. Available: {', '.join(templates)}")
    dest = USER_TEMPLATES / slugify(args.new_name)
    if dest.exists():
        die(f"{dest} already exists.")
    shutil.copytree(templates[args.source], dest)
    meta = template_meta(dest)
    meta["description"] = f"Your copy of '{args.source}'. Edit this description in template.json."
    meta["folder"] = dest.name + "s"
    write(dest / TEMPLATE_META, json.dumps(meta, indent=2) + "\n")
    print(f"Copied '{args.source}' to {dest}")
    print(f'Edit the files there, then:  texnew {dest.name} "Title"')


# =========================================================================== CLI

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="texnew", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Start and manage LaTeX projects from templates.",
        epilog='Shortcut: `texnew book "Title"` = `texnew new book "Title"`.  '
               "Plain `texnew` asks you step by step.")
    sub = p.add_subparsers(dest="command", metavar="<command>")

    def proj_opt(sp):
        sp.add_argument("-p", "--project", help="project folder (default: the one you're in)")

    n = sub.add_parser("new", help="create a project from a template")
    n.add_argument("type", nargs="?", help="template: book, note, document, labreport, slides, ...")
    n.add_argument("title", nargs="?", help="title (quote it if it has spaces)")
    n.add_argument("-a", "--author")
    n.add_argument("-n", "--name", help="folder name (default: made from the title)")
    n.add_argument("-d", "--dir", help="parent folder to create the project in")
    n.add_argument("--here", action="store_true", help="create in the current folder, ignoring projects_root")
    n.add_argument("--parts", metavar="'A, B, C'", help="chapters/sections to start with, comma-separated")
    n.add_argument("--palette", help=f"otdeco colours: {', '.join(PALETTES)}, print (loads otdeco)")
    n.add_argument("--paper", help=f"otdeco page background: {', '.join(PAPERS)} (loads otdeco)")
    n.add_argument("--cover", action="store_true", help="start with a pastel cover page (otdeco)")
    n.add_argument("--font", help=argparse.SUPPRESS)
    n.add_argument("--engine", help="pdflatex (default) or lualatex")
    n.add_argument("--set", action="append", metavar="KEY=VALUE", help='fill a template field, e.g. --set course="PHY 207"')
    n.add_argument("--git", action="store_true", help="git init + first commit")
    n.add_argument("--no-git", action="store_true")
    n.add_argument("-i", "--interactive", action="store_true", help="ask every question")
    n.add_argument("-y", "--yes", action="store_true", help="never ask; leave unknown fields blank")
    n.set_defaults(func=cmd_new)

    a = sub.add_parser("add", help="add a chapter/section/..., figure or table",
                       description='texnew add chapter "Title" | add figure image.png | add table "Caption" [--from data.csv]')
    a.add_argument("kind", help="chapter, section, appendix, question, figure, table, cover, ...")
    a.add_argument("title", nargs="?", help="title; for a figure, the image file; for a kit, its name")
    a.add_argument("detail", nargs="?", help="abbr/symbol: the long form or meaning")
    a.add_argument("--unit", help='symbol: its unit for siunitx, e.g. "\\metre\\per\\second"')
    a.add_argument("--caption", help="figure caption (default: from the file name)")
    a.add_argument("--width", default="0.8", help="figure width as a fraction of the line (default 0.8)")
    a.add_argument("--from", dest="from_csv", metavar="CSV", help="build the table from a CSV file")
    a.add_argument("--into", metavar="FILE|N", help="append to this .tex file or part number instead of printing")
    a.add_argument("--palette", help=f"cover: {', '.join(PALETTES)}")
    a.add_argument("--course", help="cover: big title (default: the project title)")
    a.add_argument("--semester", help="cover: e.g. 'Fall 2026'")
    a.add_argument("--formula", help="cover: key formula in LaTeX maths, e.g. 'V - E + F = 2'")
    proj_opt(a)
    a.set_defaults(func=cmd_add)

    b = sub.add_parser("build", help="compile to build/main.pdf")
    b.add_argument("-o", "--open", action="store_true", help="open the PDF afterwards")
    b.add_argument("--manual", action="store_true", help="compile directly instead of with latexmk")
    b.add_argument("--answers", action="store_true", help="exams: also print the solutions (build/main-answers.pdf)")
    b.add_argument("--handout", action="store_true", help="slides: 4 slides per page (build/main-handout.pdf)")
    b.add_argument("--variant", help="another version of the document, e.g. a quiz's student, teacher, "
                                     "solutions or answerkey paper (build/main-<variant>.pdf)")
    b.add_argument("-v", "--verbose", action="store_true", help="show the full LaTeX output")
    proj_opt(b)
    b.set_defaults(func=cmd_build)

    w = sub.add_parser("watch", help="rebuild every time you save")
    w.add_argument("--no-open", action="store_true", help="don't open the PDF")
    w.add_argument("--manual", action="store_true")
    w.add_argument("-v", "--verbose", action="store_true")
    proj_opt(w)
    w.set_defaults(func=cmd_watch)

    c = sub.add_parser("clean", help="delete build/")
    proj_opt(c)
    c.set_defaults(func=cmd_clean)

    s = sub.add_parser("status", help="word counts, TODOs, missing citations/labels, PDF state")
    proj_opt(s)
    s.set_defaults(func=cmd_status)

    pa = sub.add_parser("parts", help="list chapters/sections in order")
    pa.add_argument("kind", nargs="?")
    proj_opt(pa)
    pa.set_defaults(func=cmd_parts)

    mv = sub.add_parser("move", help="reorder: texnew move chapter 3 1")
    mv.add_argument("kind")
    mv.add_argument("item", help="number (see `texnew parts`) or part of its name")
    mv.add_argument("position", help="new position")
    proj_opt(mv)
    mv.set_defaults(func=cmd_move)

    rn = sub.add_parser("rename", help='retitle: texnew rename chapter 2 "New title"')
    rn.add_argument("kind")
    rn.add_argument("item")
    rn.add_argument("title")
    proj_opt(rn)
    rn.set_defaults(func=cmd_rename)

    rm = sub.add_parser("remove", help="take out a part (file goes to _removed/)")
    rm.add_argument("kind")
    rm.add_argument("item")
    rm.add_argument("-y", "--yes", action="store_true", help="don't ask to confirm")
    proj_opt(rm)
    rm.set_defaults(func=cmd_remove)

    ci = sub.add_parser("cite", help="add references by DOI or arXiv id")
    ci.add_argument("ids", nargs="+", metavar="DOI|arXiv")
    proj_opt(ci)
    ci.set_defaults(func=cmd_cite)

    st = sub.add_parser("style", help="change the look: texnew style palette=sky font=times paper=dots")
    st.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    proj_opt(st)
    st.set_defaults(func=cmd_style)

    en = sub.add_parser("engine", help="pdflatex or lualatex for this project")
    en.add_argument("name", nargs="?")
    proj_opt(en)
    en.set_defaults(func=cmd_engine)

    ac = sub.add_parser("accessible", help="tagged accessible PDF (on), PDF/A for archiving (archive), or off")
    ac.add_argument("mode", nargs="?", choices=["on", "archive", "off"])
    proj_opt(ac)
    ac.set_defaults(func=cmd_accessible)

    df = sub.add_parser("diff", help="PDF marking what changed since a commit, tag or export (latexdiff)")
    df.add_argument("against", nargs="?", help="git tag/commit, or an export .zip/folder (default: last commit or newest export)")
    df.add_argument("-o", "--open", action="store_true")
    df.add_argument("-v", "--verbose", action="store_true")
    proj_opt(df)
    df.set_defaults(func=cmd_diff)

    li = sub.add_parser("lint", help="style suggestions from chktex")
    proj_opt(li)
    li.set_defaults(func=cmd_lint)

    fm = sub.add_parser("fmt", help="tidy indentation with latexindent")
    proj_opt(fm)
    fm.set_defaults(func=cmd_fmt)

    ck = sub.add_parser("check", help="duplicate/unused labels, missing images, uncited or incomplete references, overfull lines")
    proj_opt(ck)
    ck.set_defaults(func=cmd_check)

    pr = sub.add_parser("projects", help="list your projects, most recent first")
    pr.add_argument("filter", nargs="?")
    pr.add_argument("--root", help="folder to search (default: projects_root)")
    pr.set_defaults(func=cmd_projects)

    op = sub.add_parser("open", help="open a project in your editor")
    op.add_argument("target", nargs="?", help="number from `texnew projects`, or part of a name")
    op.add_argument("--pdf", action="store_true", help="open its PDF instead")
    op.add_argument("--folder", action="store_true", help="open the folder in File Explorer")
    op.set_defaults(func=cmd_open)

    ex = sub.add_parser("export", help="zip the project for Overleaf/submission")
    ex.add_argument("--flat", action="store_true", help="paste every \\input into one main.tex (+ .bbl)")
    ex.add_argument("-o", "--out", help="zip file to write")
    proj_opt(ex)
    ex.set_defaults(func=cmd_export)

    sy = sub.add_parser("sync", help="copy your shared macros into this (or every) project")
    sy.add_argument("--all", action="store_true", help="every project under projects_root")
    sy.add_argument("--force", action="store_true", help="overwrite edited project copies")
    sy.add_argument("--root")
    proj_opt(sy)
    sy.set_defaults(func=cmd_sync)

    ma = sub.add_parser("macros", help="edit your shared macros (mymacros.sty)")
    ma.add_argument("--path", action="store_true", help="just print where the file is")
    ma.set_defaults(func=cmd_macros)

    pl = sub.add_parser("palettes", help="cover colour palettes (--preview draws them all)")
    pl.add_argument("--preview", action="store_true", help="build a PDF with a cover in every palette")
    pl.add_argument("--course", default="Topology")
    pl.add_argument("--formula", default="V - E + F = 2")
    pl.add_argument("--semester")
    pl.add_argument("--no-open", action="store_true")
    pl.set_defaults(func=cmd_palettes)

    sub.add_parser("list", help="show templates").set_defaults(func=cmd_list)

    g = sub.add_parser("config", help="show or change your defaults")
    g.add_argument("key", nargs="?", help=f"e.g. {', '.join(DEFAULT_CONFIG)}")
    g.add_argument("value", nargs="?")
    g.set_defaults(func=cmd_config)

    t = sub.add_parser("copy-template", help="copy a template to ~/.texnew/templates to customise")
    t.add_argument("source")
    t.add_argument("new_name")
    t.set_defaults(func=cmd_copy_template)

    lb = sub.add_parser("lab", help="the LaTeX-lab copy in use: path, commit, classes and packages")
    lb.add_argument("what", nargs="?", choices=["path"], help="path: print only the folder")
    lb.add_argument("--record", action="store_true",
                    help="record LaTeX-lab's current commit in this project (after checking the PDF)")
    proj_opt(lb)
    lb.set_defaults(func=cmd_lab)

    sub.add_parser("version").set_defaults(func=lambda _a: print(f"texnew {VERSION}"))
    return p


def main(argv: list[str] | None = None) -> None:
    try:
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    if not argv:
        if is_terminal():
            argv = ["new"]
        else:
            parser.print_help()
            return
    elif argv[0] not in COMMANDS and not argv[0].startswith("-") and \
            (argv[0] in template_dirs() or argv[0] in template_aliases()):
        argv.insert(0, "new")
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return
    lab_texinputs()
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    except BrokenPipeError:          # output piped into something that stopped reading
        try:
            sys.stdout = open(os.devnull, "w")
        except Exception:
            pass


if __name__ == "__main__":
    main()
