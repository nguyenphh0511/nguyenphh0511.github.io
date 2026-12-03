# -*- coding: utf-8 -*-
"""Build the Writeups section from the local CTF writeup folder.

Reads PDFs / Markdown from SRC (never modifies or deletes them) and writes:
  src/content/writeups/<event>/<slug>.md     post bodies
  src/content/writeups/index.json           events + post metadata
  public/blog/img/<event>/...               images pulled from PDFs

The PDFs themselves are never published.

Run from the repo root:  py -3 scripts/build_writeups.py
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

SRC = r"E:\CTF_Time_777"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_MD = os.path.join(ROOT, "src", "content", "writeups")
OUT_PUB = os.path.join(ROOT, "public", "blog")
CONVERTER = os.path.join(ROOT, "scripts", "pdf2md.py")

EVENTS = [
    {"id": "breachpoint-ctf-ii", "name": "Breach Point CTF Season II", "date": "3–4 Oct 2026",
     "note": "36-hour national CTF · Malla Reddy University, Hyderabad",
     "result": "1st place · team FPT DarkHotel",
     "pdfs": [r"BreachPoint CTF 2\*.pdf"]},
    {"id": "the-catch-2026", "name": "The Catch 2026", "date": "2026",
     "note": "CESNET · individual", "result": "Full score · 17th of 208",
     "pdfs": [r"THE CATCH 2026\*.pdf"]},
    {"id": "redreaper-2026", "name": "RedReaper Qualification 2026", "date": "27 Nov 2026",
     "note": "Global qualification", "result": "42nd of 369 · team FPT DarkHotel",
     "pdfs": [r"ONLY_HUMAN_writeup.pdf"]},
    {"id": "cruxipher-2026", "name": "cruXipher 2026", "date": "2026",
     "note": "", "result": "",
     "pdfs": [r"cruXipher 2026\*.pdf"]},
]

# Redaction rules (regex, replacement) live in scripts/private_rules.py,
# which is git-ignored: the rules necessarily contain the values they hide.
try:
    from private_rules import REDACT, PRIVATE_FIXES, PRIVATE_META
except ImportError:
    raise SystemExit("scripts/private_rules.py is missing: it holds the REDACT list")


# Left out on purpose (source files stay where they are):
HOLD = {
    # POCTF challenge filed in the BreachPoint folder; POCTF forbids writeups
    # before it ends on 6 Dec 2026, 14:00 UTC
    "Broken-Gallery-writeup.pdf",
    # the author's own; held because the challenge has banking-themed pages
    # (bank.html, "three banking" shards) and the user asked for no
    # bank-related posts. Publish only once the user confirms.
    "BreachPoint-CTF-II-Admins-Secrets-Writeup.pdf",
}


# Screenshots that show more than the challenge: crop box (left, top, right,
# bottom); None keeps that edge. A post with a cropped image is published
# without its original PDF, which still holds the full screenshot.
IMAGE_CROPS = {
    # browser tab strip, address bar and bookmarks bar
    "the-45th-parallel-1.png": (0, 152, None, None),
    # strangers' replies in the left column
    "the-45th-parallel-2.png": (232, 0, None, None),
    # keep the script and its summary; drop the dump of strangers' replies
    "the-45th-parallel-3.png": (0, 0, None, 263),
}
MAX_IMG_W = 1600


def fix_image(path):
    """Crop per IMAGE_CROPS and shrink very wide images. Returns True if cropped."""
    from PIL import Image
    name = os.path.basename(path)
    im = Image.open(path)
    cropped = False
    if name in IMAGE_CROPS:
        l, t, r, b = IMAGE_CROPS[name]
        im = im.crop((l or 0, t or 0, r or im.width, b or im.height))
        cropped = True
    if im.width > MAX_IMG_W:
        im = im.resize((MAX_IMG_W, round(im.height * MAX_IMG_W / im.width)), Image.LANCZOS)
    im.save(path, optimize=True)
    return cropped


def redact(text):
    """Apply every rule; report whether anything changed."""
    out = text
    for pat, rep in REDACT:
        out = re.sub(pat, rep, out)
    return out, out != text


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "post"


def points_of(s):
    m = re.search(r"(\d+)\s*(points?|pts)\b", s, re.I)
    return int(m.group(1)) if m else None


def category_of(event, subtitle):
    s = subtitle
    if event == "breachpoint-ctf-ii":
        parts = [p.strip() for p in s.split(" / ")]
        return parts[1] if len(parts) > 1 else ""
    if event == "cruxipher-2026":
        parts = [p.strip() for p in s.split("·")]
        return re.sub(r"^category\s+", "", parts[1], flags=re.I) if len(parts) > 1 else ""
    if event == "the-catch-2026":
        parts = [p.strip() for p in s.split("·")]
        return parts[2] if len(parts) > 2 else ""
    m = re.search(r"Category:\s*([^|·]+)", s)
    return m.group(1).strip() if m else ""


def clean_title(t):
    return re.sub(r"\s*[—–-]{1,2}\s*(CTF\s+|DFIR\s+)?Write-?up\s*$", "", t, flags=re.I).strip()


def convert_pdf(ev, path):
    tmp = os.path.join(OUT_MD, ev["id"], "_tmp.md")
    img_dir = os.path.join(OUT_PUB, "img", ev["id"])
    res = subprocess.run([sys.executable, CONVERTER, path, tmp, img_dir, "/blog/img/" + ev["id"]],
                         capture_output=True, text=True, encoding="utf-8")
    if res.returncode:
        raise SystemExit("convert failed: %s\n%s" % (path, res.stderr))
    meta = json.loads(res.stdout.strip().splitlines()[-1])
    title = clean_title(meta["title"])
    slug = slugify(title)
    # images were written under the temp stem: rename to the slug
    body = open(tmp, encoding="utf-8").read()
    img_cropped = False
    for name in meta["images"]:
        new = name.replace("_tmp-", slug + "-", 1)
        os.replace(os.path.join(img_dir, name), os.path.join(img_dir, new))
        body = body.replace("/" + name, "/" + new)
        img_cropped = fix_image(os.path.join(img_dir, new)) or img_cropped
    os.remove(tmp)
    body, hit_b = redact(body)
    subtitle, hit_s = redact(" · ".join(meta["subtitle"]))
    excerpt, hit_e = redact(meta["excerpt"])
    return {"title": title, "slug": slug, "subtitle": subtitle, "body": body,
            "category": category_of(ev["id"], subtitle), "points": points_of(subtitle),
            "excerpt": excerpt}


def convert_md(ev, path):
    text, _ = redact(open(path, encoding="utf-8").read())
    lines = text.splitlines()
    title = clean_title(lines[0].lstrip("# ").strip())
    body = "\n".join(lines[1:]).strip() + "\n"
    cat = (re.search(r"\*\*Category:?\*\*:?\s*\|?\s*([^|\n]+)", text) or
           re.search(r"\|\s*\*\*Category\*\*\s*\|\s*([^|\n]+)", text))
    category = cat.group(1).strip(" |*") if cat else ""
    head = text[:800]
    pts = re.search(r"\*\*Points:?\*\*:?\s*\|?\s*(\d+)", text) or re.search(r"·\s*(\d+)\s*pts", head)
    # excerpt: first quoted challenge text, else first plain paragraph
    q = re.search(r"^>\s*\*?\"?(.+)$", body, re.M)
    para = next((p for p in re.split(r"\n\s*\n", body)
                 if p.strip() and not p.lstrip().startswith(("**", "|", "#", "-", "`", ">", "---"))), "")
    excerpt = re.sub(r"[`*>\"]", "", (q.group(1) if q else para)).strip()
    if len(excerpt) > 220:
        excerpt = excerpt[:217].rsplit(" ", 1)[0] + "…"
    return {"title": title, "slug": slugify(title), "subtitle": "", "body": body,
            "category": category, "points": int(pts.group(1)) if pts else None,
            "excerpt": excerpt}


# Converter fix-ups. Applied to every post: the source PDFs print a "FLAG"
# label right above the flag, which the flag box already says.
GLOBAL_FIXES = [
    (r"\*\*FLAG\*\*\n\n(<p class=\"flag\">)", r"\1"),
]

RULE_OF_THUMB_TLDR = """## TL;DR

1. **ticket.png** (997 × 64, 1-bit) holds the **last 64 generations** of an Elementary Cellular Automaton (ECA): one column per cell, one row per generation.
2. Brute-forcing all 256 Wolfram rules gives a single match: **Rule 150** (`new = left XOR center XOR right`) with **periodic boundaries**.
3. Rule 150 is **linear over GF(2)**: one step is a polynomial multiplication in `GF(2)[x]/(x^997+1)`. Because `gcd(1+x+x^2, x^997+1) = 1` the map is **invertible**, so the history is unique and can be run backwards.
4. The “enormous number of steps” is **not a guess**: it is stored in a **non-standard PNG chunk named** `stEP`: `0x000000E8D4A51000` = **10^12**.
5. Walking back `10^12 − 63` steps by **fast exponentiation** (~40 multiplications instead of a trillion steps, 0.2 s total) recovers generation 0, whose last 208 bits are the flag.
"""

LOCKED_ARCHIVE_HEAD = """| Challenge file | Primitives | Difficulty | Status |
|---|---|---|---|
| locked\\_archive\\_player.zip (9 evidence artifacts) | RSA-4096-OAEP + AES-256-GCM, PBKDF2-HMAC-SHA256 | Medium | Solved, flag verified by GCM tag and SHA-256 digest |

<p class="flag"><span>Flag</span><code>\\1</code></p>
"""

# Per-post fixes, keyed "event/slug" (slug as the converter made it).
POST_FIXES = {
    "breachpoint-ctf-ii/the-seven-fragments-one-wish": [(r"through a\n\nG different","through a different")],
    "breachpoint-ctf-ii/locked-archive-breach-recovery": [
        (r"\A\| Challenge file \|.*?\n\n`(BREACH\{[^`]+\})`\n",
         lambda m: LOCKED_ARCHIVE_HEAD.replace("\\1", m.group(1))),
    ],
    "breachpoint-ctf-ii/invoice-overdue": [
        (r"\A\*\*WRITEUP · DIGITAL FORENSICS · EASY\*\*\n+", ""),
        (r"- \*\*Field:\*\* \*\*Value\*\*\n", ""),
    ],
    "breachpoint-ctf-ii/rule-of-thumb": [(r"## TL;DR\n.*?recovers generation 0, whose last 208 bits are the flag\.\n",
                                          lambda m: RULE_OF_THUMB_TLDR)],
}

# Hand-written list-page metadata where the converter's guess is poor
# (a URL or a flag as the excerpt, a missing or garbled category).
META = {
    "breachpoint-ctf-ii/the-seven-fragments-one-wish": {
        "category": "Web",
        "excerpt": "A stateful REST API split into seven realms, each sealed behind a different web bug: information disclosure, IDOR, enumeration, broken access control. Fragments must be collected in order and assembled at the last realm."},
    "breachpoint-ctf-ii/locked-archive-breach-recovery": {
        "category": "Cryptography", "points": 250,
        "excerpt": "A hybrid-encrypted container, RSA-4096-OAEP wrapping an AES-256-GCM key. The hard part is triage: four of the nine evidence files are decoys, and the real chain runs from logs to passkey to keystore to flag."},
    "breachpoint-ctf-ii/false-colour": {
        "category": "Steganography",
        "excerpt": "A 46 MB PNG hides a second PNG in its pixel LSBs along a prime-stride walk. The obvious payload is a decoy; the real flag sits in another container at a different stride."},
    "breachpoint-ctf-ii/the-45th-parallel": {"category": "OSINT"},
    "breachpoint-ctf-ii/breach-crypto": {"category": "Cryptography"},
    "breachpoint-ctf-ii/dead-register": {"category": "OT/ICS forensics"},
    "breachpoint-ctf-ii/invoice-overdue": {
        "category": "Digital forensics", "points": 100,
        "excerpt": "Five artifacts from a maldoc phishing case, each hiding one stage flag behind a different encoding: email headers, OLE/VBA internals, an encoded PowerShell command and more."},
    "breachpoint-ctf-ii/rabbit-hole-ii-singularity": {
        "category": "Steganography", "points": 900,
        "excerpt": "A four-stage steganography chain: one DCT coefficient per block hides an encrypted payload, the image's own histogram supplies the key, and a 3D reconstruction of a video supplies the byte order."},
    "breachpoint-ctf-ii/rule-of-thumb": {
        "category": "Miscellaneous",
        "excerpt": "A 1-bit PNG holds the last 64 generations of a cellular automaton. Rule 150 is linear over GF(2), so a trillion steps can be reversed with about 40 polynomial multiplications."},
    "the-catch-2026/quantum-keys-repository": {
        "excerpt": "A PHP “decryptor” extension does no cryptography: it posts the ciphertext to a hard-coded host and evals the reply. Reaching it takes a password attack, cookie tampering and a file inclusion."},
    "the-catch-2026/secure-terminal-server": {
        "excerpt": "Apache UserDir published whole home directories, dotfiles included, and a TOTP seed had survived in .bash_history."},
    "the-catch-2026/ticket-system": {
        "excerpt": "Tickets were gated only by an employee e-mail and a number from 1 to 10, and the public knowledgebase leaked both. One ticket held live database credentials."},
    "the-catch-2026/chapter-1-exploration": {
        "excerpt": "No exploit needed: a flag left in a Javadoc comment was rendered by springdoc into the public OpenAPI document."},
    "the-catch-2026/science-hot-news": {
        "excerpt": "The administrator hand-edited wp-config.php in vim and left the swap file in the web root, full configuration inside."},
    "the-catch-2026/crms": {
        "excerpt": "The “Cat Reverse Mail Service” sends the flag by SMTP to the player's VPN address, so the solve is a minimal SMTP listener."},
    "the-catch-2026/it-s-a-trap": {"title": "It's a Trap"},
    "cruxipher-2026/rice-writing": {"title": "Rice Writing", "category": "OSINT"},
    "cruxipher-2026/cruxipher-2026-t2f-program": {"title": "t2f-program", "slug": "t2f-program",
                                                  "category": "Reverse engineering"},
    "cruxipher-2026/wait-for-it": {"category": "Forensics / packet analysis"},
    "cruxipher-2026/paper-cpu": {"category": "Reverse engineering / VM"},
    "cruxipher-2026/pdf-prince": {"category": "Forensics / PDF"},
}


def curate(event, p):
    key = event + "/" + p["slug"]
    body = p["body"]
    for pat, rep in GLOBAL_FIXES:
        body = re.sub(pat, rep, body)
    for pat, rep in POST_FIXES.get(key, []) + PRIVATE_FIXES.get(key, []):
        new = re.sub(pat, rep, body, flags=re.S)
        if new == body:
            print("   fix did not apply:", key, pat[:40])
        body = new
    p = dict(p, body=body)
    p.update(META.get(key, {}))
    p.update(PRIVATE_META.get(key, {}))
    return p


def main():
    # Both folders hold only this script's output; clear their contents so a
    # post that was dropped or renamed does not linger.
    for d in (OUT_MD, OUT_PUB):
        os.makedirs(d, exist_ok=True)
        for root, dirs, files in os.walk(d, topdown=False):
            for f in files:
                os.remove(os.path.join(root, f))
            for sub in dirs:
                try:
                    os.rmdir(os.path.join(root, sub))
                except OSError:
                    pass                      # folder in use (e.g. a shell's cwd): leave it empty
    index = {"events": [], "posts": []}
    for ev in EVENTS:
        os.makedirs(os.path.join(OUT_MD, ev["id"]), exist_ok=True)
        posts = []
        for pat in ev.get("pdfs", []):
            for p in sorted(glob.glob(os.path.join(SRC, pat))):
                if os.path.basename(p) in HOLD:
                    print("   held back:", os.path.basename(p))
                    continue
                posts.append(convert_pdf(ev, p))
        for pat in ev.get("mds", []):
            for p in sorted(glob.glob(os.path.join(SRC, pat))):
                posts.append(convert_md(ev, p))
        posts = [curate(ev["id"], p) for p in posts]
        posts.sort(key=lambda x: (-(x["points"] or 0), x["title"].lower()))
        for p in posts:
            with open(os.path.join(OUT_MD, ev["id"], p["slug"] + ".md"), "w", encoding="utf-8") as fh:
                fh.write(p.pop("body"))
            index["posts"].append(dict(p, event=ev["id"]))
        index["events"].append({k: ev[k] for k in ("id", "name", "date", "note", "result")})
        print("%-24s %2d posts" % (ev["id"], len(posts)))
    with open(os.path.join(OUT_MD, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    print("total", len(index["posts"]))


if __name__ == "__main__":
    main()
