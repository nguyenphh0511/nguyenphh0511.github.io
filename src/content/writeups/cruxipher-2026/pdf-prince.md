## 1. The challenge

A single 9 240-byte file, `chall.pdf`, described only as *“an internal memo from a sanitisation review”*. Opening it shows a short, entirely unremarkable memo:

```
INTERNAL MEMO 0x2F // REV 3 // SANITISED // DO NOT FORWARD
The flag was supposed to be here .
I wonder where it went.
------------------------------------------------------------
```

No flag on screen. The document metadata is the first hint at what kind of challenge this is:

```
/Title (Internal Memo)  /Producer (SanitizerPro 2.1 - history purged)
```

The whole challenge is built around that claim being false.

## 2. Structural recon

Before decoding anything, dump the object graph. A plain scan for object types and stream filters already reveals three anomalies:

- **Observation:** **Why it matters**
- **Two /Type /Catalog objects:** The file has been incrementally updated. An earlier generation of the document is still physic
- **One /Type /OCG:** An optional content group - a layer that can be switched off and therefore never drawn.
- **Type0 / Identity-H font with a custom /ToUnicode:** Text is stored as raw 2-byte glyph IDs. What you copy out is whatever the /ToUnicode CMap

Decompressing every `FlateDecode` stream and walking the trailer chain gives the full picture:

```
trailer << /Size 11 /Root 1 0 R >>                        startxref 7548
trailer << /Size 13 /Root 1 0 R /Prev 7548 >>             startxref 8805
trailer << /Size 14 /Root 1 0 R /Info 13 0 R /Prev 8805 >> startxref 9081
```

Three generations. Objects `1`, `3`, `4`, `11`, `12` and `13` were rewritten by the updates. Critically, **object 4 — the page content stream — exists twice in the file**.

## 3. The three decoys

The challenge spends most of its bytes on traps, each aimed at a different lazy technique. All three are worth identifying explicitly, because recognising them as decoys is what points at the real path.

## 3.1 Decoy 1 — the grep bait

Object 10 is orphaned: nothing references it, and the second update marks it free in the xref. It is an uncompressed stream, so it falls out of `strings` immediately:

```
% draft note
flag = flag{nice_grep_but_not_the_flag}
```

## 3.2 Decoy 2 — the copy-paste bait

The page text is drawn as Identity-H glyph IDs, so selecting and copying it returns whatever `/ToUnicode` (object 9) says. For the first three lines that CMap returns ROT13 of what is on screen:

- PDF Prince - cruXipher 2026 - page 1
- **Copied out:** **Rendered**
- **`VAGREANY ZRZB 0k2S // ERI 3 // ...`:** `INTERNAL MEMO 0x2F // REV 3 // ...`
- **`Gur synt jnf fhccbfrq gb or urer .`:** `The flag was supposed to be here .`
- **`V jbaqre jurer vg jrag.`:** `I wonder where it went.`
- **`ctf{copy_paste_is_a_trap} + 35x U+200B`:** `------------------------------------`

The fourth line is the trap proper: it **renders as a separator rule** but **copies as a flag**, padded with zero-width spaces so the pasted string looks clean. Note it is not ROT13-consistent with the other three lines — it was left plainly readable on purpose.

## 3.3 Decoy 3 — the hidden layer (which is actually load-bearing)

The catalog declares an optional content group and switches it off:

```
1 0 obj << /Type /Catalog /Pages 2 0 R /OCProperties <<
     /OCGs [12 0 R]
     /D << /Order [12 0 R] /OFF [12 0 R] /BaseState /ON >> >> >>
12 0 obj << /Type /OCG /Name (keyring) >>
```

Inside the `/OC /MC0 BDC … EMC` block of the content stream, never drawn by any viewer:

```
KEYRING / layer 7
key = L7-b5acb9c6
```

This looks like a fourth red herring — a flag-shaped string that is not a flag. It is not: it is the key for step 5.

## 4. The history was not purged

An incremental update **appends** a new version of an object; it never erases the old bytes. So the pre-sanitisation page content is still in the file. Recovering both generations of object 4 is a few lines:

```
import re, zlib
data = open('chall.pdf','rb').read()
gens = []
for m in re.finditer(rb'4\s+0\s+obj\b', data):
    body = data[m.end():data.find(b'endobj', m.end())]
    s = body.find(b'stream') + 6
    while body[s:s+1] in (b'\r', b'\n'): s += 1
    gens.append(zlib.decompress(body[s:body.rfind(b'endstream')]))
# len(gens) == 2
```

The **original** generation draws one short string that the sanitised version dropped:

```
BT
/F1 14 Tf
1 0 0 1 40 700 Tm
<4C322D1C351663D939A7361B3753623E61D462A463484C3C2DE0356A63E039FB
 36473753624861FE6268637D4C352D4335FC636A39C8363B37B0627761686293
 633D4C162D69352363E2> Tj
ET
```

Read as 2-byte glyph IDs these are nonsense — values like `0x63D9` in a font that has only 197 glyphs. The string is encrypted.

## 5. Spotting the XOR key without guessing

Write out only the **high** byte of each 2-byte code:

```
4C 2D 35 63 39 36 37 62 61 62 63 | 4C 2D 35 63 39 36 37 62 61 62 63 | 4C 2D 35 63 ...
 L  -  5  c  9  6  7  b  a  b  c  |  L  -  5  c  9  6  7  b  a  b  c  |  L  -  5  c  ...
```

PDF Prince - cruXipher 2026 - page 2

A repeating period-11 pattern of printable ASCII. That is the signature of a **repeating-key XOR against plaintext whose high bytes are all** `0x00` — exactly what Identity-H glyph IDs below 256 look like. The visible cycle is the key sampled at even byte positions, and because the key length 11 is odd, those positions walk the whole key:

```
high byte of code i  =  key[(2*i) mod 11]
i : 0  1  2  3  4  5  6  7  8  9 10
k : 0  2  4  6  8 10  1  3  5  7  9     <- key index
c : L  -  5  c  9  6  7  b  a  b  c     <- observed
=> key[0..10] = L 7 - b 5 a c b 9 c 6   =  "L7-b5acb9c6"
```

That is the string from the hidden `keyring` layer, recovered independently from the ciphertext alone. XOR-decrypting confirms it: **every high byte lands on** `0x00`, which is the proof the key is correct.

```
KEY = b'L7-b5acb9c6'
pt  = bytes(c ^ KEY[i % len(KEY)] for i, c in enumerate(ct))
# 0005 007e 0077 00bb 00c4 0057 007e 000b 00b7 009d 007e 000b 0082 ...
gids = [5,126,119,187,196,87,126,11,183,157,126,11,130,11,130,152,11,
        126,125,157,81,75,2,33,157,8,171,119,157,66,11,170,11,33,11,66,128]
```

## 6. Both character maps are lying

37 valid glyph IDs — but turning them into text is the last trap. There are two obvious lookup tables in the file and **neither is honest**:

- **Mapping used:** **Result**
- **/ToUnicode CMap (object 9):** `4lVcTWlUQplUnUnlUlbpE87OpQoVpGUXUOUGY`
- **/ToUnicode then ROT13:** `4yIpGJyHDcyHaHayHyocR87BcDbIcTHKHBHTL`
- **the font's own cmap table:** `bmt4ywm0dXm0l0l_0mrXuf3sXx}tXc0h0s0c{`

The third is the interesting one. Every single glyph ID resolves — no misses — so the *alphabet* is right even though the *assignment* is scrambled. The font's cmap holds exactly 21 entries:

```
0  3  4  X  _  b  c  d  f  h  l  m  r  s  t  u  w  x  y  {  }
```

That is a flag alphabet and nothing else — but it contains no `i`, `p` or `e`, so it cannot even spell the competition's own prefix. Proof that the cmap is a decoy permutation.

In a subsetted font the only ground truth left is the **glyph outlines**. So rather than trusting any table, rebuild a minimal PDF that embeds the challenge's own `FontFile2` and draws the recovered glyph IDs directly — no `/ToUnicode` at all — then rasterise it:

```
font = open('obj8.bin','rb').read()          # the extracted FontFile2
hexs = ''.join('%04X' % g for g in gids)
# minimal page: /Type0 + Identity-H + CIDFontType2 + FontFile2, one Tj
content = b'BT /F1 20 Tf 1 0 0 1 20 120 Tm <' + hexs.encode() + b'> Tj ET'
...
import pypdfium2 as p
p.PdfDocument('probe.pdf')[0].render(scale=2).to_pil().save('probe.png')
```

![](/blog/img/cruxipher-2026/pdf-prince-1.png)

The recovered glyph IDs rendered with the challenge's own embedded font. PDF Prince - cruXipher 2026 - page 3

## 7. Result

The glyphs spell a sentence, which is the sanity check that the decode is right — and the message is a direct description of the challenge itself: *xref remembers what you deleted*.

<p class="flag"><span>Flag</span><code>cruX{xr3f_r3m3mb3rs_wh4t_y0u_d3l3t3d}</code></p>

A useful cross-check: the flag uses exactly 21 distinct characters, and they are exactly the 21 characters in the font's cmap. The cmap was permuted, not pruned — the author subsetted the font to the flag's alphabet and then shuffled the assignments.

Note the prefix is `cruX{` rather than the usual `cruXipher{`: the subsetted font simply has no `i`, `p` or `e` glyph, so the author shortened it.

## 8. Takeaways

- **“History purged” in a PDF usually means the opposite.** Incremental updates append; they never delete. Always walk the `/Prev` chain and diff every generation of every object.
- **Extracted text from a PDF is a claim, not evidence.** With Identity-H the `/ToUnicode` CMap is author-controlled, so copy-paste and rendering can disagree completely — here one line renders as a rule and copies as a flag.
- **Repeating printable bytes at a fixed stride are a free key.** The period-11 ASCII cycle in the high bytes gave up the XOR key without ever reading the hidden layer, because the plaintext high bytes were structurally zero.
- **Hidden does not mean irrelevant.** The switched-off OCG looked like a fourth decoy and was in fact the key. Turn off nothing; read everything.
- **In a subsetted font, the outlines are the only ground truth.** When both cmap and ToUnicode are suspect, re-embed the font and render the glyph IDs rather than looking them up.
- **Count your alphabet.** 21 cmap entries matching 21 distinct flag characters turned a rendered screenshot into a verified result.

PDF Prince - cruXipher 2026 - page 4
