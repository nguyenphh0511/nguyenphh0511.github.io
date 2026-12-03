<p class="flag"><span>Flag</span><code>cruXipher{sighunzips}</code></p>

## 1. Challenge Summary

The challenge ships a single archive, **t2f-masterclass.zip**, wrapped in a satirical "Toddler-to-Founder Accelerator" story. The flavour text is pure misdirection: there is no binary to reverse and no steganography. The archive itself *is* the challenge. Its DEFLATE stream has been hand-crafted so that every standard unzip tool rejects it, and — more importantly — so that even a naively permissive decoder produces plausible-looking but subtly **wrong** output that does not contain the flag.

- **Property:** **Value**
- **Archive:** t2f-masterclass.zip (121,646 bytes)
- **Entry:** flag.txt
- **Declared size:** 131,072 bytes (0x20000)
- **Declared CRC-32:** 0xcce1c38d
- **Compression:** method 8 (DEFLATE), one dynamic-Huffman block
- **Core trick:** Over-subscribed literal/length Huffman code
- **Flag:** cruXipher&#123;sighunzips}

## 2. Initial Recon

Extraction fails, but in an informative way — the tool reports a corrupt stream *and* a zero CRC, then leaves behind an empty file:

```
$ unzip -o t2f-masterclass.zip
Archive:  t2f-masterclass.zip
  inflating: flag.txt
  error:  invalid compressed data to inflate
  bad CRC 00000000  (should be cce1c38d)
$ ls -l flag.txt
-rw-r--r--  1 user  user  0  flag.txt
```

Python agrees, and names the fault precisely:

```
>>> zlib.decompressobj(-15).decompress(payload)
zlib.error: Error -3 while decompressing data: invalid literal/lengths set
```

**"invalid literal/lengths set"** is the key message. zlib emits it when a Huffman code table is not a valid prefix code — *not* when the compressed payload itself is damaged. That redirects the investigation from the data to the block header.

## 3. Inside the Archive

Before trusting any error message it is worth confirming the container is structurally sane. Parsing the local file header shows everything is consistent: the declared compressed size lands exactly on the

- **cruXipher 2026 — t2f-program:** Page 1

central directory, so there is no appended data, no overlay and no second hidden entry.

```
00000000: 504b 0304 1400 0000 0800 0060 565d 8dc3  PK.........`V]..
00000010: e1cc bcda 0100 0000 0200 0800 0000 666c  ..............fl
00000020: 6167 2e74 7874 05e1 016c db30 0c00 3000  ag.txt...l.0..0.
  signature ..... PK 03 04        method ........ 8 (deflate)
  crc-32 ........ 0xcce1c38d      compressed .... 0x0001dabc = 121,532
  uncompressed .. 0x00020000 = 131,072
  name .......... flag.txt
  payload    38 .. 121,570     (121,532 bytes, exact)
  central    121,570 .. 121,624
  EOCD       121,624 .. 121,646
```

> The container is byte-for-byte consistent. Only the DEFLATE stream is hostile.

## 4. The Real Bug: an Over-Subscribed Huffman Tree

Decoding the dynamic block header by hand reveals a tidy structure. Crucially **HLIT = 257**, meaning no length symbols are declared at all — the block is *literals only*, with no back-references to resolve. The code-length alphabet also omits symbols 16-18, so all 259 lengths are stored literally at 3 bits each.

```
BFINAL = 1      BTYPE = 2 (dynamic Huffman)
HLIT   = 257    HDIST = 2      HCLEN = 19
code-length alphabet lengths:
  [3,3,0,0,3,3,3,3,3,3,0,0,0,0,0,0,0,0,0]
                       ^^^^^^^  symbols 16,17,18 unused -> no repeat codes
-> 259 code lengths stored literally, 3 bits each
-> 96 literal symbols carry a non-zero length
```

Now the decisive measurement. A Huffman code is decodable only if it satisfies the **Kraft–McMillan equality**: the sum of 2-L over all symbols must equal exactly 1. Tallying the literal/length code lengths:

| Code length L | Symbols | Weight 2^-L | Contribution (/512) |
|---|---|---|---|
| 4 | 5 | 1/16 | 160 |
| 5 | 8 | 1/32 | 128 |
| 6 | 13 | 1/64 | 104 |
| 7 | 14 | 1/128 | 56 |
| 8 | 10 | 1/256 | 20 |
| 9 | 46 | 1/512 | 46 |
| Total | 96 |  | 514 / 512 = 1.00390625 |

The sum is **1.00390625**, i.e. **514/512**. The tree is over-subscribed by exactly **2/512**: there are **46** symbols wanting a 9-bit code but only **44** free 9-bit slots. zlib detects this and refuses immediately, which is why the archive will not open in any conventional tool.

## 5. Why a Permissive Decoder Is Not Enough

The obvious next move is a tolerant inflater that assigns canonical codes anyway and lets the two overflowing symbols fall off the end. This is the trap. Canonical Huffman assigns codes in ascending *symbol order*, so the symbols that overflow are the two **highest-numbered** ones:

```
code 510 -> symbol 114  'r'
code 511 -> symbol 117  'u'
code 512 -> symbol 123  '{'    <-- overflow, unreachable
code 513 -> symbol 256  EOB    <-- overflow, unreachable
```

- **cruXipher 2026 — t2f-program:** Page 2

The two casualties are the opening brace and the **end-of-block marker**. The consequences are exactly as designed:

- The literal brace can never be emitted, so the flag is unprintable and grepping for `cruXipher` finds nothing.
- With no reachable EOB the decode never terminates cleanly — it runs until the bits are exhausted, yielding **131,074** bytes instead of 131,072.
- Every 9-bit symbol above `d` shifts by one or two positions, so each one decodes to the *wrong character*.

The result is 128 KB of convincing printable noise with a wrong CRC — output that looks like a successful decode but is not:

```
decoded 131074 bytes   crc32 = b17220c0   expected cce1c38d   MISMATCH
>!B%Q.tk+$<A:#;'_JMU0L%.ylP<3Z@FVf.I^s=#I]R0IL]K<WRIo'B]lvbsxW'z;3Dyly<;0v6 ...
```

## 6. Frequency Analysis Locates the Payload

Rather than guess at the repair, tokenise the stream and count how often each 9-bit code actually occurs. The distribution splits the alphabet cleanly in two:

```
code 468..501  ->  ~1,500-1,600 occurrences each   (34 codes, the filler)
code 502 ..  1     code 505 ..  2     code 508 ..  2     code 510 ..  1
code 503 ..  1     code 506 ..  3     code 509 ..  2     code 511 ..  1
code 504 ..  1     code 507 ..  2
```

Thirty-four codes appear roughly 1,500 times each across the 128 KB of random filler, while ten codes appear only **1–3 times each — 16 occurrences in total**. Under the naive mapping those ten rare symbols are:

```
X   c   d   e   h   i   p   q   r   u
```

That is almost exactly the letter set of the word **cruXipher**. All sixteen occurrences cluster at offsets 65,525–65,543 — the flag, hiding in a single run near the midpoint of the file. The filler exists precisely to make these characters statistically rare, which is what hands us the crib.

## 7. Recovering the True Symbol Mapping

The first ten rare characters sit consecutively at offsets 65,525–65,534. A flag must begin with `cruXipher{` — also exactly ten characters. Aligning the naive output against that known prefix yields the true mapping directly:

| 9-bit code | Naive symbol | True symbol |
|---|---|---|
| `502` | `X` | `X` |
| `503` | `c` | `c` |
| `504` | `d` | `e` |
| `505` | `e` | `h` |
| `506` | `h` | `i` |
| `507` | `i` | `p` |
| `508` | `p` | `r` |
| `509` | `q` | `u` |
| `510` | `r` | `{` |
| cruXipher 2026 — t2f-program |  | Page 3 |
| `511` | `u` | `EOB (256)` |

The pattern is unmistakable. The true 9-bit alphabet is the naive one with `d` (0x64) and `q` (0x71) **removed**, which shifts every later symbol back by two and restores the brace and the EOB marker to valid codes. Those two characters were never in the real file at all — their 9-bit lengths are the forgery.

## 8. The Repair

The fix is two assignments. Clearing the bogus lengths removes exactly 2/512 of weight, bringing the Kraft sum to precisely 1.0 and making the tree a valid prefix code:

```
litlen[0x64] = 0        # 'd' - bogus 9-bit length
litlen[0x71] = 0        # 'q' - bogus 9-bit length
Kraft sum before : 514/512 = 1.00390625   (MALFORMED)
Kraft sum after  : 512/512 = 1.0          (VALID)
```

With 44 symbols for 44 slots, canonical assignment now places the brace at code 510 and EOB at code 511, and the block terminates exactly where it should.

## 9. Verification

The archive conveniently carries its own oracle. Both the declared length and the declared CRC-32 match the repaired decode exactly, which proves the reconstruction is correct and not merely plausible:

```
[*] literal/length Kraft sum = 1.00390625  (MALFORMED)
[*] after repair          = 1.0
[*] size 131072 (want 131072) | crc cce1c38d (want cce1c38d)
[+] FLAG: cruXipher{sighunzips}
```

> Exact size match and exact CRC-32 match - the stream is fully recovered.

<p class="flag"><span>Flag</span><code>cruXipher{sighunzips}</code></p>

## 10. Why the Trick Works

The construction is elegant because a single two-symbol edit to the code-length table produces three compounding effects:

- **It blocks every standard tool.** An over-subscribed table is rejected by zlib outright, so no mainstream unzip implementation gets anywhere.
- **It defeats the naive workaround.** Writing a permissive inflater feels like the solution, but canonical ordering makes the overflow land on the brace and EOB specifically — so the flag is silently destroyed rather than revealed.
- **It fails quietly.** The bad output is 128 KB of printable ASCII of almost the right length, so nothing obviously signals that the decode went wrong.

The intended path is to stop treating the error as corruption and read it literally: *the table is not a valid prefix code*. Measuring the Kraft sum quantifies the damage at exactly two surplus 9-bit codes, frequency analysis identifies which two symbols are fraudulent, and the embedded CRC-32 proves the repair.

## Appendix A — Full Solver

Self-contained, no third-party dependencies. Usage: `python solve_t2f.py t2f-masterclass.zip`

- **cruXipher 2026 — t2f-program:** Page 4

```
import struct, sys, zlib
ORDER = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
class Bits:
    def __init__(self, d): self.d, self.p = d, 0
    def bit(self):
        b = (self.d[self.p >> 3] >> (self.p & 7)) & 1
        self.p += 1
        return b
    def bits(self, n):
        v = 0
        for i in range(n): v |= self.bit() << i
        return v
def build(lengths):
    """Canonical Huffman -> {(len, code): symbol}."""
    maxlen = max(lengths)
    count = [0] * (maxlen + 1)
    for l in lengths:
        if l: count[l] += 1
    code, nxt = 0, [0] * (maxlen + 2)
    for b in range(1, maxlen + 1):
        code = (code + count[b - 1]) << 1
        nxt[b] = code
    tbl = {}
    for sym, l in enumerate(lengths):
        if l:
            tbl[(l, nxt[l])] = sym
            nxt[l] += 1
    return tbl, maxlen
def decode(br, tbl, maxlen):
    code = 0
    for l in range(1, maxlen + 1):
        code = (code << 1) | br.bit()
        if (l, code) in tbl: return tbl[(l, code)]
    raise ValueError("undecodable symbol")
def local_payload(zip_bytes):
    """Return (deflate stream, crc32, uncompressed size) of the first entry."""
    assert zip_bytes[:4] == b"PK\x03\x04", "not a zip"
    crc, csize, usize = struct.unpack_from("<III", zip_bytes, 14)
    nlen, elen = struct.unpack_from("<HH", zip_bytes, 26)
    off = 30 + nlen + elen
    return zip_bytes[off:off + csize], crc, usize
def main(path):
    data, want_crc, want_size = local_payload(open(path, "rb").read())
    br = Bits(data)
    final, btype = br.bit(), br.bits(2)
    assert (final, btype) == (1, 2), "expected a single dynamic-Huffman block"
    hlit, hdist, hclen = br.bits(5) + 257, br.bits(5) + 1, br.bits(4) + 4
    cl = [0] * 19
    for i in range(hclen): cl[ORDER[i]] = br.bits(3)
    ct, cm = build(cl)
    lens = [decode(br, ct, cm) for _ in range(hlit + hdist)]
    litlen = lens[:hlit]
    start = br.p
    kraft = sum(2.0 ** -l for l in litlen if l)
    print(f"[*] literal/length Kraft sum = {kraft}  ({'VALID' if kraft==1 else 'MALFORMED'})")
    # Repair: symbols 'd'(0x64) and 'q'(0x71) carry bogus 9-bit lengths.
    # They over-subscribe the tree by exactly 2/512, which pushes the last
    # two real entries -- '{' (0x7b) and end-of-block (256) -- past code 511.
    litlen[0x64] = litlen[0x71] = 0
    print(f"[*] after repair          = {sum(2.0**-l for l in litlen if l)}")
    lt, lm = build(litlen)
    br.p = start
    out = bytearray()
    while True:
        s = decode(br, lt, lm)
        if s == 256: break          # end-of-block is reachable again
        out.append(s)               # HLIT==257 -> literals only, no matches
    crc = zlib.crc32(out) & 0xffffffff
    print(f"[*] size {len(out)} (want {want_size}) | crc {crc:08x} (want {want_crc:08x})")
    assert len(out) == want_size and crc == want_crc, "verification failed"
    i = out.index(b"cruXipher{")
    print("[+] FLAG:", out[i:out.index(b"}", i) + 1].decode())
if __name__ == "__main__":
    main(sys.argv[1])
```

- **cruXipher 2026 — t2f-program:** Page 5
