#!/usr/bin/env python3
"""Build index.html (the web CV) from cv.tex.

cv.tex is the single source: this script reads the handful of macros the CV
uses (\\cventry, \\cventryone, \\cvline, \\cvbullets, \\href, \\logo, ...) and
writes one self-contained page with a collapsible block per section.

    python3 build_html.py              # with logos
    python3 build_html.py --no-logos   # page starts in plain (no-logo) mode

It stops with an error on any TeX command it does not know, so the page can
never silently drift from the PDF.
"""
import datetime
import glob
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cv.tex")
OUT = os.path.join(HERE, "index.html")

# Page title and description: the browser tab, search results and link previews (Slack, X, Bluesky, ...).
DESCRIPTION = "CV of Christos Karaneen, Cognitive Science Ph.D. student at NYU."

# Sections that start expanded; the rest start collapsed.
OPEN_SECTIONS = {"Education", "Research", "Publications"}

LOGOS = "--no-logos" not in sys.argv

ICON_COLORS = {
    "black": "#111",
    "YellowOrange": "#FAA21A",
    "Green": "#00A64F",
    "RoyalBlue": "#0071BC",
    "scholarblue": "#4285F4",
}


# ---------------------------------------------------------------- TeX reading

def strip_comments(tex):
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in tex.split("\n"))


def read_group(s, i):
    """s[i] is '{': return (contents, index after the matching '}')."""
    assert s[i] == "{", "expected '{' at: " + s[i:i + 40]
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError("unbalanced braces near: " + s[i:i + 60])


def skip_ws(s, i):
    while i < len(s) and s[i].isspace():
        i += 1
    return i


def read_args(s, i, n):
    """Read an optional [..] then n {..} groups starting at i."""
    i = skip_ws(s, i)
    opt = None
    if i < len(s) and s[i] == "[":
        j = s.index("]", i)
        opt, i = s[i + 1:j], j + 1
    args = []
    for _ in range(n):
        i = skip_ws(s, i)
        g, i = read_group(s, i)
        args.append(g)
    return opt, args, i


def macro(tex, name):
    m = re.search(r"\\newcommand\{\\%s\}\{([^}]*)\}" % name, tex)
    return m.group(1) if m else None


# ------------------------------------------------------------ inline TeX→HTML

def url_of(raw, macros):
    raw = raw.strip()
    if raw.startswith("\\") and raw[1:] in macros:
        raw = macros[raw[1:]]
    return html.escape(raw.replace("\\&", "&").replace("\\%", "%").replace("\\#", "#"), quote=True)


def logo_html(name):
    hits = [p for p in glob.glob(os.path.join(HERE, "icons", name + ".*"))]
    if not hits:
        raise FileNotFoundError("no icon file for \\logo{%s}" % name)
    return '<img class="logo" src="icons/%s" alt="">' % os.path.basename(hits[0])


def icon_html(name, color):
    svg = open(os.path.join(HERE, "icons", "fa", name + ".svg"), encoding="utf-8").read()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
    svg = svg.replace("<svg ", '<svg class="icon" aria-hidden="true" fill="%s" ' % ICON_COLORS[color or "black"], 1)
    return svg


DROP = {"small", "Large", "large", "nocorr", "noindent", "ignorespaces"}
WRAP = {"textbf": "strong", "textit": "em"}
SYMBOL = {"texteuro": "€", "textperiodcentered": "·"}


def conv(s, macros):
    """Convert a run of inline TeX to HTML."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if not m:  # escaped symbol: \& \$ \% \# "\ "
                out.append(html.escape(s[i + 1]))
                i += 2
                continue
            cmd, i = m.group(1), i + len(m.group(0))
            if cmd in ("href", "blacklink"):
                _, (url, text), i = read_args(s, i, 2)
                # \blacklink, or a link whose text is forced black, keeps the text colour
                plain = cmd == "blacklink" or text.lstrip().startswith("\\color{black}")
                cls = ' class="plain"' if plain else ""
                out.append('<a%s href="%s">%s</a>' % (cls, url_of(url, macros), conv(text, macros)))
            elif cmd in WRAP:
                _, (text,), i = read_args(s, i, 1)
                out.append("<%s>%s</%s>" % (WRAP[cmd], conv(text, macros), WRAP[cmd]))
            elif cmd == "textnormal":
                _, (text,), i = read_args(s, i, 1)
                out.append('<span class="n">%s</span>' % conv(text, macros))
            elif cmd == "logo":
                _, (name,), i = read_args(s, i, 1)
                out.append(logo_html(name))
            elif cmd == "icon":
                color, (name,), i = read_args(s, i, 1)
                out.append(icon_html(name, color))
            elif cmd == "phonelink":  # phone icon; hover or tap shows the text (not a link)
                text = html.escape(macros["phonetext"], quote=True)
                out.append('<span class="tip" tabindex="0" role="note" data-tip="%s" aria-label="%s">%s<span class="alt">%s</span></span>'
                           % (text, text, icon_html("phone", "Green"), text))
            elif cmd == "color":
                _, _, i = read_args(s, i, 1)
            elif cmd == "normalfont":  # rest of this group is not bold
                out.append('<span class="n">%s</span>' % conv(s[i:], macros))
                i = len(s)
            elif cmd in SYMBOL:
                out.append(SYMBOL[cmd])
                if i < len(s) and s[i] == " ":
                    i += 1
            elif cmd in DROP:
                if i < len(s) and s[i] == " ":
                    i += 1
            else:
                raise ValueError("build_html.py does not know \\%s (near: %s)" % (cmd, s[max(0, i - 40):i + 40]))
        elif c == "{":
            g, i = read_group(s, i)
            out.append(conv(g, macros))
        elif s.startswith("``", i):
            out.append("“"); i += 2
        elif s.startswith("''", i):
            out.append("”"); i += 2
        elif s.startswith("--", i):
            out.append("–"); i += 2
        elif c == "'":
            out.append("’"); i += 1
        elif c == "~":
            out.append("&nbsp;"); i += 1
        else:
            out.append(html.escape(c)); i += 1
    return re.sub(r"\s+", " ", "".join(out)).strip()


# ------------------------------------------------------------------- sections

def bullets(body, macros):
    items = [x for x in re.split(r"\\item\b", body) if x.strip()]
    return "<ul>%s</ul>" % "".join("<li>%s</li>" % conv(x, macros) for x in items)


def row(left, date):
    return '<div class="row"><div class="what">%s</div><div class="date">%s</div></div>' % (left, date)


def section_html(body, macros):
    out, i = [], 0
    pat = re.compile(r"\\(cventryone|cventry|cvline|cvbullets|cvdesc|item)\b")
    open_entry = False

    def close():
        nonlocal open_entry
        if open_entry:
            out.append("</div>")
            open_entry = False

    while True:
        m = pat.search(body, i)
        if not m:
            break
        cmd, i = m.group(1), m.end()
        if cmd == "cventry":
            close()
            _, (place, date, role), i = read_args(body, i, 3)
            out.append('<div class="entry">' + row("<strong>%s</strong>" % conv(place, macros), conv(date, macros)))
            out.append('<div class="role">%s</div>' % conv(role, macros))
            open_entry = True
        elif cmd == "cventryone":
            close()
            _, (place, role, date), i = read_args(body, i, 3)
            left = '<strong>%s</strong>, <span class="role">%s</span>' % (conv(place, macros), conv(role, macros))
            out.append('<div class="entry">%s</div>' % row(left, conv(date, macros)))
        elif cmd == "cvline":
            close()
            _, (text, date), i = read_args(body, i, 2)
            out.append('<div class="line">%s</div>' % row(conv(text, macros), conv(date, macros)))
        elif cmd == "cvdesc":
            _, (text,), i = read_args(body, i, 1)
            out.append('<p class="desc">%s</p>' % conv(text, macros))
        elif cmd == "cvbullets":
            _, (items,), i = read_args(body, i, 1)
            out.append(bullets(items, macros))
        else:  # a bare \item: one publication
            close()
            end = pat.search(body, i)
            stop = min(end.start() if end else len(body), body.find("\\end{", i) if "\\end{" in body[i:] else len(body))
            out.append('<p class="pub">%s</p>' % conv(body[i:stop], macros))
            i = stop
    close()
    return "\n".join(out)


def build():
    tex = strip_comments(open(SRC, encoding="utf-8").read())
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{((?:https?://|mailto:)[^}]*)\}", tex))
    macros["phonetext"] = macro(tex, "phonetext")
    doc = tex[tex.index("\\begin{document}") + len("\\begin{document}"):tex.index("\\end{document}")]

    first = doc.index("\\section{")
    head, rest = doc[:first], doc[first:]

    # Header: first group is the name line, the {\small ...} group holds the links.
    i = skip_ws(head, 0)
    name_tex, i = read_group(head, i)
    name_html = conv(name_tex, macros)
    # In the PDF the name links to this site; on the site itself that link is dropped.
    name_html = re.sub(r'<a class="plain" href="%s">(.*?)</a>' % re.escape(html.escape(macros["siteurl"], quote=True)), r"\1", name_html)
    j = head.index("{\\small", i)
    links_tex, _ = read_group(head, j)
    # Skipped on the page: the PDF-only version link, and the Website link (it would point at this page).
    links = [conv(x, macros) for x in links_tex.replace("\\small", "", 1).split("\\sep")
             if x.strip() and x.strip() != "\\versionlink" and "\\siteurl" not in x]

    foot = rest.find("\\blfootnote")
    if foot != -1:
        rest = rest[:foot]

    sections = []
    parts = re.split(r"\\section\{", rest)[1:]
    for part in parts:
        title_tex, k = read_group("{" + part, 0)
        title = conv(title_tex, macros)
        body = ("{" + part)[k:]
        is_open = " open" if html.unescape(title) in OPEN_SECTIONS else ""
        sections.append(
            '<details%s>\n<summary><h2>%s</h2></summary>\n<div class="body">\n%s\n</div>\n</details>'
            % (is_open, title, section_html(body, macros))
        )

    plain_name = re.sub(r"<[^>]+>", "", name_html)
    title_name = plain_name.split("(")[0].strip()
    updated = datetime.date.today().strftime("%B %Y")
    cvurl = html.escape(macros["cvurl"], quote=True)
    page = TEMPLATE.format(
        title=html.escape(DESCRIPTION, quote=True),
        name=name_html,
        links="\n".join("      <li>%s</li>" % x for x in links),
        sections="\n\n".join(sections),
        updated=updated,
        cvurl=cvurl,
        plainname=html.escape(title_name, quote=True),
        description=html.escape(DESCRIPTION, quote=True),
        siteurl=html.escape(macros["siteurl"], quote=True),
        initials="".join(w[0] for w in title_name.split()[:2]).upper(),
        dlicon=icon_html("download", "black").replace('class="icon"', 'class="ui-icon"').replace('fill="#111"', 'fill="currentColor"'),
        plainurl=html.escape(macros["plainurl"], quote=True),
        bodyclass="" if LOGOS else "plain",
    )
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote %s (%d sections, logos %s)" % (os.path.basename(OUT), len(sections), "on" if LOGOS else "off"))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{siteurl}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{siteurl}">
<meta property="og:image" content="{siteurl}cv/me.jpeg">
<meta name="twitter:card" content="summary">
<meta name="twitter:image" content="{siteurl}cv/me.jpeg">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='10' fill='%23000'/%3E%3Ctext x='32' y='43' font-family='Georgia,serif' font-size='30' font-weight='700' text-anchor='middle' fill='%23fff'%3E{initials}%3C/text%3E%3C/svg%3E">
<!-- Generated from cv.tex by build_html.py. Edit cv.tex, not this file. -->
<!-- Header icons: Font Awesome Free 6 (https://fontawesome.com), CC BY 4.0. -->
<style>
  /* Latin Modern, the typeface of the PDF (GUST Font License). */
  @font-face {{ font-family: "LM Roman"; src: url("fonts/lmroman10-regular.otf") format("opentype"); font-display: swap; }}
  @font-face {{ font-family: "LM Roman"; font-weight: 700; src: url("fonts/lmroman10-bold.otf") format("opentype"); font-display: swap; }}
  @font-face {{ font-family: "LM Roman"; font-style: italic; src: url("fonts/lmroman10-italic.otf") format("opentype"); font-display: swap; }}
  @font-face {{ font-family: "LM Roman"; font-weight: 700; font-style: italic; src: url("fonts/lmroman10-bolditalic.otf") format("opentype"); font-display: swap; }}
  @font-face {{ font-family: "LM Roman Caps"; src: url("fonts/lmromancaps10-regular.otf") format("opentype"); font-display: swap; }}
  :root {{ --ink: #000; --muted: #333; --link: #00aeef; --rule: #000; }}
  * {{ box-sizing: border-box; }}
  html {{ -webkit-text-size-adjust: 100%; }}
  body {{
    margin: 0; color: var(--ink); background: #fff;
    font: 18px/1.4 "LM Roman", "Latin Modern Roman", "CMU Serif", Georgia, "Times New Roman", serif;
  }}
  main {{ max-width: 52rem; margin: 0 auto; padding: 2.5rem 1.25rem 3rem; }}
  a {{ color: var(--link); text-decoration: none; }}
  a:hover, a:focus-visible {{ text-decoration: underline; }}
  a.plain, .what > strong a {{ color: inherit; }}

  header {{ display: flex; align-items: center; gap: 1.2rem; }}
  .id {{ flex: 1; min-width: 0; }}
  .photo {{ flex: none; width: 5.5rem; height: 5.5rem; border-radius: 50%; object-fit: cover; }}
  header h1 {{ margin: 0; font-size: 1.05rem; line-height: 1.2; font-weight: 400; }}
  header h1 strong {{ font-size: 1.9rem; font-weight: 700; }}
  header ul {{
    list-style: none; margin: .6rem 0 0; padding: 0;
    display: flex; flex-wrap: wrap; gap: .3rem 1.1rem; font-size: .95rem;
  }}
  header li {{ display: inline-flex; align-items: center; white-space: nowrap; }}

  .icon {{ width: 1em; height: 1em; margin-right: .35em; flex: none; vertical-align: -0.125em; }}
  body.plain .icon, body.plain .logo, body.plain .photo {{ display: none; }}
  .top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }}
  .top h1 {{ min-width: 0; }}
  .tools {{ padding-top: .55rem; }}
  .tools {{ display: flex; flex: none; align-items: center; gap: .9rem; font-size: .9rem; }}
  .dl {{ white-space: nowrap; display: inline-flex; align-items: center; }}
  .ui-icon {{ width: .95em; height: .95em; margin-right: .35em; flex: none; }}
  #logos {{
    flex: none; display: inline-flex; align-items: center; gap: .45rem;
    font: inherit; font-size: .9rem; color: var(--ink); background: none; border: 0; padding: 0; cursor: pointer;
  }}
  #logos .track {{
    position: relative; width: 2.1em; height: 1.15em; border-radius: 999px;
    background: #bbb; transition: background .15s ease;
  }}
  #logos .track::after {{
    content: ""; position: absolute; top: .13em; left: .13em; width: .89em; height: .89em;
    border-radius: 50%; background: #fff; transition: transform .15s ease;
  }}
  #logos[aria-checked="true"] .track {{ background: var(--ink); }}
  #logos[aria-checked="true"] .track::after {{ transform: translateX(.95em); }}
  #logos:focus-visible {{ outline: 2px solid var(--link); outline-offset: 3px; border-radius: 999px; }}
  .alt {{ display: none; }}
  body.plain .alt {{ display: inline; }}
  .tip {{ position: relative; cursor: help; }}
  body.plain .tip {{ cursor: auto; }}
  body.plain .tip::after {{ display: none; }}
  .tip .icon {{ margin-right: 0; }}
  .tip:hover::after, .tip:focus::after {{
    content: attr(data-tip); position: absolute; left: 50%; top: 130%; transform: translateX(-50%);
    white-space: nowrap; background: var(--ink); color: #fff; font-size: .8rem; padding: .1rem .5rem; border-radius: 3px; z-index: 1;
  }}
  .desc {{ margin: .15rem 0 0; }}
  .logo {{ height: 1.15em; width: auto; max-width: 4.5em; object-fit: contain; margin-right: .35em; vertical-align: -0.22em; }}

  details {{ margin-top: 1.4rem; }}
  summary {{
    list-style: none; cursor: pointer; display: flex; align-items: baseline; gap: .5rem;
    border-bottom: 1px solid var(--rule); padding-bottom: .15rem;
  }}
  summary::-webkit-details-marker {{ display: none; }}
  summary::before {{
    content: ""; flex: none; width: 0; height: 0; align-self: center;
    border-left: .5em solid var(--ink); border-top: .32em solid transparent; border-bottom: .32em solid transparent;
    transition: transform .15s ease;
  }}
  details[open] > summary::before {{ transform: rotate(90deg); }}
  summary:focus-visible {{ outline: 2px solid var(--link); outline-offset: 3px; }}
  h2 {{ margin: 0; font-size: 1.2rem; font-weight: 400; font-family: "LM Roman Caps", "LM Roman", Georgia, serif; }}
  .body {{ padding: .6rem 0 0 .4rem; }}

  .entry {{ margin-bottom: .8rem; }}
  .line {{ margin-bottom: .2rem; }}
  .row {{ display: flex; justify-content: space-between; align-items: baseline; gap: .2rem 1.25rem; }}
  .what {{ min-width: 0; }}
  .date {{ flex: none; font-style: italic; font-size: .9rem; color: var(--muted); white-space: nowrap; }}
  .role {{ font-style: italic; font-size: .92rem; }}
  .n {{ font-weight: 400; }}
  ul {{ margin: .15rem 0 0; padding-left: 1.2rem; }}
  li {{ margin: 0; }}
  .pub {{ margin: 0 0 .45rem; padding-left: 1.2rem; text-indent: -1.2rem; }}

  footer {{ margin-top: 2.2rem; padding-top: .6rem; border-top: 1px solid #ccc; font-size: .9rem; color: var(--muted); }}

  @media (max-width: 34rem) {{
    body {{ font-size: 16px; }}
    main {{ padding: 1.5rem 1rem 2.5rem; }}
    header h1 strong {{ font-size: 1.6rem; }}
    header {{ align-items: flex-start; gap: .8rem; }}
    .photo {{ width: 3.6rem; height: 3.6rem; }}
    .row {{ flex-direction: column; }}
    .date {{ white-space: normal; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ summary::before, #logos .track, #logos .track::after {{ transition: none; }} }}
  @media print {{
    main {{ max-width: none; padding: 0; }}
    summary::before, .tools {{ display: none; }}
    a {{ color: inherit; }}
  }}
</style>
</head>
<body class="{bodyclass}">
<main>
  <header>
    <img class="photo" src="me.jpeg" alt="Photo of {plainname}" width="460" height="460">
    <div class="id">
    <div class="top">
      <h1>{name}</h1>
      <div class="tools">
        <a id="dl" class="dl" href="{cvurl}" data-logos="{cvurl}" data-plain="{plainurl}" download title="Download the CV as a PDF" aria-label="Download PDF">{dlicon}CV</a>
        <button id="logos" type="button" role="switch" aria-checked="true" title="Show or hide logos and icons" aria-label="Logos"><span class="track"></span></button>
      </div>
    </div>
    <ul>
{links}
    </ul>
    </div>
  </header>

{sections}

  <footer>Updated {updated}. Latest CV as a PDF: <a href="{cvurl}"><strong>standard</strong></a> or <a href="{plainurl}"><strong>plain</strong></a> (no logos).</footer>
</main>
<script>
  // Logos / plain switch. Every visit starts with the page's default (logos on).
  (function () {{
    var btn = document.getElementById("logos"), dl = document.getElementById("dl");
    function set(plain) {{
      document.body.classList.toggle("plain", plain);
      btn.setAttribute("aria-checked", plain ? "false" : "true");
      dl.href = plain ? dl.dataset.plain : dl.dataset.logos;  // download matches the switch
    }}
    try {{ localStorage.removeItem("cv-plain"); }} catch (e) {{}}  // forget choices saved by earlier versions
    set(document.body.classList.contains("plain"));
    btn.addEventListener("click", function () {{
      set(!document.body.classList.contains("plain"));
    }});
  }})();
  // Expand every section for printing, then restore what was collapsed.
  (function () {{
    var closed = [];
    window.addEventListener("beforeprint", function () {{
      closed = Array.prototype.filter.call(document.querySelectorAll("details"), function (d) {{ return !d.open; }});
      closed.forEach(function (d) {{ d.open = true; }});
    }});
    window.addEventListener("afterprint", function () {{
      closed.forEach(function (d) {{ d.open = false; }});
    }});
  }})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
