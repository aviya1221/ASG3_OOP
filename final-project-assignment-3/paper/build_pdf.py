"""Creates paper.pdf from paper.md: python paper/build_pdf.py

Markdown becomes HTML here, KaTeX sets the formulas, and Chrome prints the page. Needs Node with npm
and Chrome (another path: environment variable CHROME). The first run downloads KaTeX and the Latin
Modern fonts into build/pdf, which is not in Git. Only the Markdown that the paper uses is understood.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from html import escape
from pathlib import Path

PAPER = Path(__file__).resolve().parent
WORK = PAPER.parent / "build" / "pdf"
SOURCE, PAGE, PDF = PAPER / "paper.md", WORK / "paper.html", PAPER / "paper.pdf"
PRINTED = WORK / "paper.pdf"
CHROME = os.environ.get("CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe")
PACKAGES = {"katex": "0.19.4", "latex.css": "1.14.0"}               # latex.css: only its fonts

FIGURE_WIDTH = {"lobby-waiting.jpg": "76%", "page-lunch.png": "90%", "esp32-live.png": "90%"}   # others: the full text width

RENDER = """
const katex = require("katex"), input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const html = ([tex, display]) => katex.renderToString(tex, {displayMode: display, output: "html", strict: "error"});
process.stdout.write(JSON.stringify(input.map(html)));
"""

STYLE = """
@font-face { font-family: LM; src: url(FONTS/LM-regular.ttf) }
@font-face { font-family: LM; font-weight: bold; src: url(FONTS/LM-bold.ttf) }
@font-face { font-family: LM; font-style: italic; src: url(FONTS/LM-italic.ttf) }
@font-face { font-family: LM; font-weight: bold; font-style: italic; src: url(FONTS/LM-bold-italic.ttf) }
@page { size: A4; margin: 24mm 25mm 25mm;
        @bottom-center { content: counter(page); font: 10pt LM; padding-bottom: 4mm } }
html { font: 11pt/1.37 LM, KaTeX_Main; color: #000 }    /* 1.37: the figures then leave no large gaps */
body { margin: 0; text-align: justify; hyphens: auto; font-variant-ligatures: common-ligatures;
       orphans: 2; widows: 2 }
p, ul, ol { margin: 0 0 .62em }
a { color: #1f3f77; text-decoration: none }
.lead { break-after: avoid }
.whole { break-inside: avoid }
.together { white-space: nowrap }
.dot { margin: 0 -.2em }                            /* the dot of this font is as wide as a plus sign */

header { text-align: center; hyphens: none; margin-bottom: 1.9em }
header p { margin: 0 }
header .title { font-size: 18.5pt; font-weight: bold; line-height: 1.25; margin: 4mm 0 5mm }
header .author { font-size: 12.5pt; margin-bottom: .15em }
.abstract { margin: 0 11mm 2.2em; font-size: 10pt; line-height: 1.34 }
.abstract h2 { font-size: 10.5pt; text-align: center; margin: 0 0 .4em }
h2, h3 { line-height: 1.2; break-after: avoid; break-inside: avoid; text-align: left; hyphens: none }
h2 { font-size: 15pt; margin: 1.35em 0 .55em }
h3 { font-size: 12pt; margin: 1.25em 0 .45em }

ul, ol { padding-left: 1.55em }
li { margin-bottom: .28em }
pre, code { font-family: KaTeX_Typewriter; hyphens: none }
pre { margin: .2em 0 .8em 1.55em }

.katex { font-size: 1em }
.katex-display { margin: .75em 0 .95em; break-inside: avoid }

figure { margin: 1.15em 0 1.35em; break-inside: avoid }
figcaption { font-size: 9.6pt; line-height: 1.32 }
figure img { display: block; margin: 0 auto .7em }
figure img[src*="dcs-"]:not([src*="example"]) { margin-bottom: -.2em }        /* these end with an empty strip */
figure.table figcaption { margin: 0 auto .55em; break-after: avoid }
figure.table figcaption.short { text-align: center }
table { border-collapse: collapse; margin: 0 auto; font-size: 10pt; line-height: 1.28; text-align: left;
        hyphens: none; border-top: 1.1pt solid; border-bottom: 1.1pt solid }
th { border-bottom: .6pt solid; vertical-align: bottom }
th, td { padding: .24em .75em }
td { vertical-align: top }
.number { text-align: center }

.algorithm { border-top: 1.1pt solid; border-bottom: 1.1pt solid; margin: 1.1em 0 1.3em; break-inside: avoid }
.algorithm p { border-bottom: .6pt solid; margin: 0 0 .4em; padding: .28em 0 }
.algorithm ol { margin-bottom: .35em }
.algorithm ol ol { list-style: lower-alpha; margin: .2em 0 0 }
.algorithm li { margin-bottom: .15em }

.reference { font-size: 10pt; line-height: 1.3; padding-left: 2.3em; margin-bottom: .45em; position: relative;
             text-align: left; hyphens: none; overflow-wrap: anywhere; break-inside: avoid }
.reference .label { position: absolute; left: 0 }
"""

TOGETHER = r'<span class="together">\g<0></span>'

formulas = []                                                        # (tex, on its own line)


def formula(tex, display=False):
    """A placeholder; the formulas are set together at the end."""
    formulas.append((tex, display))
    return f"\x02{len(formulas) - 1}\x03"


def symbol(match):
    """*x_ic* or *J*(*c*) as a formula; other text in asterisks stays italic."""
    text, argument = match["text"].replace(r"\*", "*"), match["argument"]
    parts = re.fullmatch(r"([A-Za-zμτ])('?)(\*?)(?:_([a-z]+))?", text)
    if not parts:
        return f"<em>{text}</em>" + (match[0][match.end("text") - match.start() + 1:])
    letter, prime, star, index = parts.groups()
    tex = {"μ": r"\mu", "τ": r"\tau"}.get(letter, letter) + prime
    tex += f"_{{{index}}}" if index else ""
    tex += "^{*}" if star else ""
    return formula(tex + (f"({argument})" if argument else ""))


def link(match):
    text = match[0].rstrip(".,")
    address = re.sub(r"^doi:", "https://doi.org/", re.sub(r"^arXiv:", "https://arxiv.org/abs/", text))
    if not address.startswith("https://"):
        address = "https://" + address
    return f'<a href="{address}">{text}</a>{match[0][len(text):]}'


def inline(text, links=False):
    code = []
    text = escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", lambda m: code.append(m[1]) or f"\x04{len(code) - 1}\x05", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\\)\*(?P<text>(?:\\\*|[^*])+?)(?<!\\)\*(?:\(\*(?P<argument>[a-z])\*\))?", symbol, text)
    text = re.sub(r'"([^"]+)"', "“\\1”", text) if links else text
    text = text.replace("'", "’")
    if links:
        text = re.sub(r"(doi:|arXiv:|github\.com/|peters-research\.com)[^\s)]*", link, text)
    else:
        text = re.sub(r"\[(\d+)\]", r'<a href="#ref-\1">[\1]</a>', text)
    # a formula keeps its punctuation, a number its unit and a name its number, on one line
    text = re.sub(r"[(|]*\x02\d+\x03(?:[/|,.;:)]|\x02\d+\x03)*", TOGETHER, text)
    text = re.sub(r"[−+]?[\d.,]*\d(?: / \d[\d.,]*)* (?:%|s|ms|m|KB)(?![\w/])[,.;:)]*", TOGETHER, text)
    text = re.sub(r"\d+(?: / \d+)+", TOGETHER, text)
    text = re.sub(r"\(?\b(?:Figure|Table|Section|Chapter|Equation|Algorithm|[Pp]assenger|[Cc]ar) "
                  r"(?:\(?\d+(?:\.\d)?\)?|[A-C]\b)[,.;:)]*", TOGETHER, text)
    text = text.replace("·", '<span class="dot">·</span>')
    return re.sub(r"\x04(\d+)\x05", lambda m: f"<code>{code[int(m[1])]}</code>", text)


def classes(text, lead=False):
    """Up to three lines stay on one page: Chrome would leave a single line at the top of the next."""
    names = ["lead"] * lead + ["whole"] * (len(text) < 300)
    return f' class="{" ".join(names)}"' if names else ""


def table(lines):
    rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip()[1:-1])] for line in lines]
    head, body = rows[0], rows[2:]
    numeric = [all(re.match(r"[*−+]*\d|$", row[i]) for row in body) for i in range(len(head))]

    def row_html(tag, cells):
        return "<tr>" + "".join(f'<{tag}{" class=number" if numeric[i] else ""}>{inline(cell)}</{tag}>'
                                for i, cell in enumerate(cells)) + "</tr>"
    return (f"<table><thead>{row_html('th', head)}</thead>"
            f"<tbody>{''.join(row_html('td', row) for row in body)}</tbody></table>")


def algorithm(lines):
    lines = [re.sub(r"^> ?", "", line) for line in lines]
    html, depth = f"<p>{inline(lines[0])}</p>", 0
    for line in lines[1:]:
        indent, text = re.fullmatch(r"( *)\d+\. (.+)", line).groups()
        level = 2 if indent else 1
        html += "<ol>" * (level - depth) if level > depth else "</li>" + "</ol></li>" * (depth - level)
        html += f"<li>{inline(text)}"
        depth = level
    return f'<div class="algorithm">{html}{"</li></ol>" * depth}</div>'


def block(text, following, in_references):
    lines = text.split("\n")
    if text.startswith("```"):
        return f"<pre>{escape(chr(10).join(lines[1:-1]))}</pre>"
    if text.startswith("$$"):
        return formula(re.sub(r"\s*\\qquad \((\d+)\)$", r"\\tag{\1}", text.strip("$").strip()), display=True)
    if match := re.match(r"(#{2,3}) (.+)$", text):
        level = len(match[1])
        return f"<h{level}>{inline(match[2])}</h{level}>"
    if text.startswith("> "):
        return algorithm(lines)
    if match := re.match(r"(- |\d+\. )", text):
        tag = "ul" if match[1] == "- " else "ol"
        items = [re.fullmatch(r"(?:- |\d+\. )(.+)", line)[1] for line in lines]
        return f"<{tag}>{''.join(f'<li{classes(item)}>{inline(item)}</li>' for item in items)}</{tag}>"
    if in_references:
        number, rest = re.fullmatch(r"\[(\d+)\] (.+)", text).groups()
        return f'<p class="reference" id="ref-{number}"><span class="label">[{number}]</span> {inline(rest, links=True)}</p>'
    if len(lines) > 1:
        raise ValueError(f"not understood: {text[:80]}")
    leads = re.match(r"\$\$|- |\d+\. ", following) and not text.endswith(".")
    return f"<p{classes(text, bool(leads or text.endswith(':')))}>{inline(text)}</p>"


def body(blocks):
    """Puts each caption together with its table or figure, and the abstract into its own box."""
    html, i, in_references = [], 0, False
    while i < len(blocks):
        text = blocks[i]
        if text == "## Abstract":
            html.append(f'<section class="abstract"><h2>Abstract</h2><p>{inline(blocks[i + 1])}</p></section>')
            i += 2
        elif text.startswith("**Table "):
            short = " short" if len(text) < 100 else ""
            html.append(f'<figure class="table"><figcaption class="{short}">{inline(text)}</figcaption>'
                        f'{table(blocks[i + 1].split(chr(10)))}</figure>')
            i += 2
        elif match := re.fullmatch(r"!\[(.+)\]\((.+)\)", text):
            image = (PAPER / match[2]).resolve(strict=True)
            html.append(f'<figure><img src="{image.as_uri()}" alt="{match[1]}" '
                        f'style="width:{FIGURE_WIDTH.get(image.name, "100%")}">'
                        f'<figcaption>{inline(blocks[i + 1])}</figcaption></figure>')
            i += 2
        else:
            html.append(block(text, blocks[i + 1] if i + 1 < len(blocks) else "", in_references))
            in_references = in_references or text == "## References"
            i += 1
    return "\n".join(html)


def run(command, **options):
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8", **options).stdout


def install():
    folder = WORK / "node_modules"
    wanted = [f"{name}@{version}" for name, version in PACKAGES.items()]
    installed = [f"{name}@{json.loads(file.read_text(encoding='utf-8'))['version']}"
                 for name in PACKAGES if (file := folder / name / "package.json").exists()]
    if installed != wanted:
        run([shutil.which("npm"), "install", "--prefix", str(WORK), "--ignore-scripts", "--no-audit", "--no-fund",
             *wanted])
    return folder


def page(title, author, course, content, packages):
    rendered = json.loads(run(["node", "-e", RENDER], input=json.dumps(formulas), cwd=WORK))
    content = re.sub(r"\x02(\d+)\x03", lambda m: rendered[int(m[1])], content)
    style = STYLE.replace("FONTS", (packages / "latex.css" / "fonts").as_uri())
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title><meta name="author" content="{escape(author)}">
<link rel="stylesheet" href="{(packages / 'katex' / 'dist' / 'katex.min.css').as_uri()}"><style>{style}</style></head>
<body><header><p class="title">{escape(title).replace(": ", ":<br>")}</p><p class="author">{escape(author)}</p><p>{escape(course)}</p></header>
{content}
</body></html>"""


def with_author(author):
    """The printed PDF with the author in its properties, where Chrome writes only the title. A PDF may be
    changed by adding a new version of an object at its end, with a table that points to it."""
    data = PRINTED.read_bytes()
    number = re.search(rb"/Info (\d+) 0 R", data[data.rindex(b"trailer"):])[1]
    start = re.search(rb"(?:^|\n)" + number + rb" 0 obj\n<<", data).end()
    fields = data[start:data.index(b"endobj", start)].rstrip().removesuffix(b">>")
    fields = re.sub(rb"/Creator \((?:\\.|[^\\)])*\)", b"/Creator (paper/build_pdf.py)", fields)
    trailer = data[data.rindex(b"trailer"):data.rindex(b"startxref")]
    previous = data[data.rindex(b"startxref"):].split()[1]
    at = len(data)
    data += number + b" 0 obj\n<<" + fields + b"\n/Author (" + author.encode("ascii") + b")>>\nendobj\n"
    table_at = len(data)
    data += b"xref\n0 1\n0000000000 65535 f \n" + number + b" 1\n%010d 00000 n \n" % at
    data += trailer.replace(b"<<", b"<</Prev " + previous + b"\n", 1) + b"startxref\n%d\n%%%%EOF\n" % table_at
    return data


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    PRINTED.unlink(missing_ok=True)
    packages = install()
    blocks = [b.strip("\n") for b in re.split(r"\n{2,}", SOURCE.read_text(encoding="utf-8").strip())]
    title = blocks[0].removeprefix("# ")
    author, course = blocks[1].split(", ", 1)
    PAGE.write_text(page(title, author, course, body(blocks[2:]), packages), encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--no-first-run",
             "--no-pdf-header-footer", "--generate-pdf-document-outline", f"--print-to-pdf={PRINTED}", PAGE.as_uri()],
            timeout=120)
    data = with_author(author)
    try:
        PDF.write_bytes(data)
    except PermissionError:
        raise SystemExit(f"{PDF} is open in another program. Close it there and run this again.")
    print(f"{PDF} ({PDF.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
