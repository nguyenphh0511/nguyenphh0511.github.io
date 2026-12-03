# -*- coding: utf-8 -*-
"""Convert a writeup PDF into Markdown for the portfolio's Writeups section.

Two PDF families are handled:
  A  ReportLab-style: Helvetica / Courier fonts (BreachPoint, cruXipher, ...)
  B  Browser-printed: Type3 fonts, so roles are told apart by size (The Catch)

Usage:
  py -3 pdf2md.py <in.pdf> <out.md> <image_dir> <image_url_prefix>
Prints one JSON line of metadata (family, title, subtitle, excerpt, images).
The source PDF is only read, never modified.
"""
import json
import os
import re
import sys

import pymupdf

PDF, OUT_MD, IMG_DIR, IMG_URL = sys.argv[1:5]
doc = pymupdf.open(PDF)
MONO_HINTS = ("Courier", "Mono", "Consol", "Menlo", "Code")


def detect_family():
    for pg in doc:
        for b in pg.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if s["font"].startswith("Type3"):
                        return "B"
    return "A"


FAM = detect_family()


def is_mono(s):
    return any(h in s["font"] for h in MONO_HINTS)


def is_bold(s):
    return "Bold" in s["font"] or bool(s["flags"] & 16)


def is_italic(s):
    return "Oblique" in s["font"] or "Italic" in s["font"]


def visible(spans):
    return [s for s in spans if s["text"].strip()]


# ------------------------------------------------------------- collect ---
class Line:
    def __init__(self, page, l):
        self.page = page
        self.x0, self.y0, self.x1, self.y1 = l["bbox"]
        self.spans = [s for s in l["spans"] if s["text"] != ""]
        self.text = "".join(s["text"] for s in self.spans)
        self.size = max([s["size"] for s in visible(self.spans)] or [0])
        self.role = None

    @property
    def vy(self):
        return self.page * 2000 + self.y0


lines, images = [], []
for pno, pg in enumerate(doc):
    H = pg.rect.height
    for b in pg.get_text("dict")["blocks"]:
        if b["type"] == 1:
            images.append((pno, b["bbox"], b))
            continue
        for l in b["lines"]:
            ln = Line(pno, l)
            if not ln.text.strip():
                continue
            if (ln.y0 < 45 or ln.y0 > H - 40) and ln.size <= 7.8:
                continue                      # running header / footer
            lines.append(ln)

lines.sort(key=lambda z: (z.vy, z.x0))
title_line = max(lines[:12], key=lambda z: z.size)


# ---------------------------------------------------------------- roles ---
def classify(ln):
    t = ln.text.strip()
    vis = visible(ln.spans)
    if ln is title_line:
        return "title"
    if FAM == "A":
        allmono = all(is_mono(s) for s in vis)
        allbold = all(is_bold(s) for s in vis)
        if allmono and allbold and ln.size >= 12:
            return "flag"
        if allbold and not allmono and ln.size >= 12:
            return "h2"
        if allbold and not allmono and 10.4 <= ln.size < 12:
            return "h3"
        if allmono and ln.size <= 9.0:
            return "code"
        if all(is_italic(s) or is_mono(s) for s in vis) and any(is_italic(s) for s in vis) and ln.size <= 9.2:
            return "note"
        if ln.size >= 10.4 and ln.vy < title_line.vy + 60:
            return "meta"
        if ln.size <= 9.2:
            return "small"
        return "body"
    s = round(ln.size, 1)                     # family B: by size
    if t.replace(" ", "") == "FLAG" and s <= 8.5:
        return "skip"
    if s >= 15:
        return "flag"
    if 12 <= s < 15:
        return "h2"
    if 9.0 <= s <= 9.4 and ln.vy < title_line.vy + 80:
        return "meta"
    if s <= 8.3:
        return "code"
    if 9.4 < s < 10:
        return "small"
    return "body"


for ln in lines:
    ln.role = classify(ln)

# A short "Category: … | 100 pts | …" line straight under the title is a subtitle
for ln in lines:
    if (ln.role == "body" and ln.page == title_line.page and 0 < ln.y0 - title_line.y0 < 45
            and re.search(r"\s[|·/]\s", ln.text)):
        ln.role = "meta"

# A monospace line that shares its row with another short line is a table
# cell (e.g. "Target | blacksite.breachpoint.live"), not a code block.
for a in lines:
    if a.role in ("code", "small"):
        for b in lines:
            if (b is not a and b.page == a.page and abs(b.y0 - a.y0) <= 3
                    and abs(b.x0 - a.x0) > 20 and b.role in ("code", "small")):
                a.role = b.role = "small"

# -------------------------------------------------------------- inline ---
MD_ESC = re.compile(r"([\\`*_<\[\]])")


def esc(s):
    return MD_ESC.sub(r"\\\1", s)


def code_inline(s):
    if not s.strip():
        return s
    lead = " " if s[:1] == " " else ""
    trail = " " if s[-1:] == " " else ""
    core = s.strip()
    fence = "``" if "`" in core else "`"
    pad = " " if core.startswith("`") or core.endswith("`") else ""
    return lead + fence + pad + core + pad + fence + trail


def kind_of(sp):
    if FAM == "A":
        if is_mono(sp):
            return "code"
        if is_bold(sp):
            return "bold"
        if is_italic(sp):
            return "ital"
        return "text"
    return "code" if sp["size"] <= 8.8 else "text"


def wrap(buf, mark):
    core = esc(buf.strip())
    return (" " if buf[:1] == " " else "") + mark + core + mark + (" " if buf[-1:] == " " else "")


def render_inline(spans, emphasis=True):
    out, buf, kind = [], "", None

    def flush():
        nonlocal buf
        if not buf:
            return
        if kind == "code":
            out.append(code_inline(buf))
        elif kind == "bold" and emphasis and buf.strip():
            out.append(wrap(buf, "**"))
        elif kind == "ital" and emphasis and buf.strip():
            out.append(wrap(buf, "*"))
        else:
            out.append(esc(buf))
        buf = ""

    for sp in spans:
        k = kind_of(sp)
        if k != kind:
            flush()
            kind = k
        buf += sp["text"]
    flush()
    s = "".join(out)
    s = re.sub(r"` ([.,;:)])", r"`\1", s)    # family B: stray space before punctuation
    s = re.sub(r"\( `", "(`", s)
    return re.sub(r"[ \t]+", " ", s).strip()


# --------------------------------------------------------------- blocks ---
def same_row(a, b):
    return a.page == b.page and abs(a.y0 - b.y0) <= 3


blocks = []                                   # (vy, kind, payload)
meta_lines = []
title = title_line.text.strip()
i, n = 0, len(lines)

while i < n:
    ln = lines[i]
    r = ln.role
    vy = ln.vy

    if r in ("skip", "title"):
        i += 1
        continue
    if r == "meta":
        meta_lines.append(re.sub(r"\s+", " ", ln.text.strip()))
        i += 1
        continue
    if r == "flag":
        flag = re.sub(r"^(F\s*L\s*A\s*G)\s+(?=\S)", "", ln.text.strip())
        blocks.append((vy, "flag", flag))
        i += 1
        continue
    if r in ("h2", "h3"):
        blocks.append((vy, r, render_inline(ln.spans, emphasis=False)))
        i += 1
        continue
    if r == "code":
        group = []
        while i < n and lines[i].role == "code":
            group.append(lines[i])
            i += 1
        base = min(c.x0 for c in group)
        cw = (group[0].size or 8) * 0.6
        out = [" " * int(round((c.x0 - base) / cw)) + c.text.rstrip() for c in group]
        blocks.append((vy, "code", "\n".join(out)))
        continue
    if r == "small":
        rows = []
        while i < n and lines[i].role == "small":
            row = [lines[i]]
            i += 1
            while i < n and lines[i].role == "small" and same_row(lines[i], row[0]):
                row.append(lines[i])
                i += 1
            row.sort(key=lambda z: z.x0)
            if rows and len(row) == 1 and row[0].x0 > rows[-1][0].x0 + 20:
                prev = rows[-1]                # wrapped cell: fold into the row above
                k = min(range(len(prev)), key=lambda j: abs(prev[j].x0 - row[0].x0))
                prev[k].spans = prev[k].spans + [dict(row[0].spans[0], text=" ")] + row[0].spans
                continue
            rows.append(row)
        ncol = max(len(x) for x in rows)
        if ncol <= 1:
            # one column of small text: a boxed aside (family B) or small print
            spans = []
            for x in rows:
                if spans:
                    spans.append(dict(spans[-1], text=" "))
                spans += x[0].spans
            blocks.append((vy, "note" if FAM == "B" else "para", render_inline(spans)))
        elif ncol == 2:
            items = []
            for x in rows:
                if len(x) == 2:
                    key = render_inline(x[0].spans, emphasis=False)
                    items.append("- **" + key + ":** " + render_inline(x[1].spans))
                else:
                    items.append("- " + render_inline(x[0].spans))
            blocks.append((vy, "list", "\n".join(items)))
        else:
            hx = [c.x0 for c in rows[0]]

            def to_cells(x, emph=True):
                cells = [""] * len(hx)
                for c in x:
                    k = min(range(len(hx)), key=lambda j: abs(hx[j] - c.x0))
                    cells[k] = (cells[k] + " " + render_inline(c.spans, emph).replace("|", "\\|")).strip()
                return cells

            md = ["| " + " | ".join(to_cells(rows[0], False)) + " |", "|" + "---|" * len(hx)]
            for x in rows[1:]:
                md.append("| " + " | ".join(to_cells(x)) + " |")
            blocks.append((vy, "table", "\n".join(md)))
        continue
    if r == "note":
        spans = []
        while i < n and lines[i].role == "note":
            if spans:
                spans.append(dict(spans[-1], text=" "))
            spans += lines[i].spans
            i += 1
        blocks.append((vy, "note", render_inline(spans, emphasis=False)))
        continue

    # body paragraph; a bullet line starts its own item
    # spans of all lines are joined first, so emphasis and inline code that
    # wrap onto the next line stay one run
    spans, prev = [], None
    while i < n and lines[i].role == "body":
        c = lines[i]
        bullet = bool(re.match(r"^[•▪‣◦]\s", c.text.strip()))
        if prev is not None:
            gap = c.vy - prev.vy
            if gap > prev.size * 1.75 or bullet:
                break
            spans.append(dict(spans[-1], text=" "))
        spans += c.spans
        prev = c
        i += 1
    if not spans:
        i += 1
        continue
    joined = render_inline(spans)
    m = re.match(r"^[•▪‣◦]\s+(.*)$", joined)
    blocks.append((vy, "bullet", m.group(1)) if m else (vy, "para", joined))


# -------------------------------------------------------------- images ---
os.makedirs(IMG_DIR, exist_ok=True)
stem = os.path.splitext(os.path.basename(OUT_MD))[0]
saved, img_blocks, k = [], [], 0
for pno, (x0, y0, x1, y1), b in images:
    if pno == 0 and y1 <= title_line.y0 + 2:
        continue                              # logo / banner above the title
    if (x1 - x0) < 60 or (y1 - y0) < 12:      # wide thin strips (bit rows) are content
        continue
    k += 1
    name = "%s-%d.%s" % (stem, k, b.get("ext", "png"))
    with open(os.path.join(IMG_DIR, name), "wb") as fh:
        fh.write(b["image"])
    saved.append(name)
    img_blocks.append((pno * 2000 + y0, "image", IMG_URL + "/" + name))


# ------------------------------------------------------------- emit md ---
def post_merge(bl):
    """Join a paragraph that a page break split (no end punctuation, next starts lowercase)."""
    out = []
    for vy, kind, text in bl:
        if (out and kind == "para" and out[-1][1] == "para"
                and not re.search(r"[.:!?)\]`]$", out[-1][2])
                and re.match(r"^[a-z(`]", text)):
            out[-1] = (out[-1][0], "para", out[-1][2] + " " + text)
        else:
            out.append((vy, kind, text))
    return out


blocks = post_merge(blocks)
stream = sorted(blocks + img_blocks, key=lambda z: z[0])

chunks = []
for _, kind, text in stream:
    if kind == "h2":
        chunks.append("## " + text)
    elif kind == "h3":
        chunks.append("### " + text)
    elif kind == "code":
        chunks.append("```\n" + text + "\n```")
    elif kind == "flag":
        chunks.append('<p class="flag"><span>Flag</span><code>' + text.replace("<", "&lt;") + "</code></p>")
    elif kind == "note":
        chunks.append("> " + text)
    elif kind == "bullet":
        chunks.append("- " + text)
    elif kind == "image":
        chunks.append("![](" + text + ")")
    else:
        chunks.append(text)

parts = []
for idx, c in enumerate(chunks):
    if idx and c.startswith("- ") and chunks[idx - 1].startswith("- "):
        parts.append(c)                       # keep consecutive list items together
    else:
        parts.append(("\n" if idx else "") + c)
with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write("\n".join(parts).strip() + "\n")

# excerpt: the paragraph after a TL;DR heading, else the first paragraph
excerpt = ""
for idx, (_, kind, t) in enumerate(blocks):
    if kind in ("h2", "h3") and t.upper().replace(" ", "").startswith("TL;DR"):
        excerpt = next((t2 for _, k2, t2 in blocks[idx + 1:] if k2 == "para"), "")
        break
if not excerpt:
    excerpt = next((t for _, k2, t in blocks if k2 == "para"), "")
excerpt = re.sub(r"[`*\\]", "", excerpt)
if len(excerpt) > 220:
    excerpt = excerpt[:217].rsplit(" ", 1)[0] + "…"

print(json.dumps({"family": FAM, "title": title, "subtitle": meta_lines,
                  "excerpt": excerpt, "images": saved}, ensure_ascii=False))
