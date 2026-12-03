<p class="flag"><span>Flag</span><code>BREACH{RuL3_1$0_!s_l!n3aR}</code></p>

## TL;DR

1. **ticket.png** (997 × 64, 1-bit) holds the **last 64 generations** of an Elementary Cellular Automaton (ECA): one column per cell, one row per generation.
2. Brute-forcing all 256 Wolfram rules gives a single match: **Rule 150** (`new = left XOR center XOR right`) with **periodic boundaries**.
3. Rule 150 is **linear over GF(2)**: one step is a polynomial multiplication in `GF(2)[x]/(x^997+1)`. Because `gcd(1+x+x^2, x^997+1) = 1` the map is **invertible**, so the history is unique and can be run backwards.
4. The “enormous number of steps” is **not a guess**: it is stored in a **non-standard PNG chunk named** `stEP`: `0x000000E8D4A51000` = **10^12**.
5. Walking back `10^12 − 63` steps by **fast exponentiation** (~40 multiplications instead of a trillion steps, 0.2 s total) recovers generation 0, whose last 208 bits are the flag.

## 1. Looking at the input

Unzipping `RuleOfThumb.zip` yields two files: `README.md` (the challenge text) and `ticket.png`.

```
$ file ticket.png
ticket.png: PNG image data, 997 x 64, 1-bit grayscale, non-interlaced
```

A few observations that shape the whole solve:

- A **1-bit** black-and-white image with a 1-density of roughly 50% — it looks like pure noise.
- All 64 rows are **distinct** and all 997 columns are **distinct**, so the image is **not upscaled**: every pixel really

is one data cell, there are no 2×2 or 8×8 blocks to decode.

- The dimensions are oddly specific: **997 × 64**. 997 is **prime** — a detail that looks arbitrary but turns out to be

exactly what makes the challenge solvable (section 3).

- The title **“Rule of Thumb”** plus “*the system has been evolving*” points straight at a Wolfram **Rule**, i.e. an

Elementary Cellular Automaton.

Working hypothesis: 997 columns = 997 cells on a ring, 64 rows = 64 consecutive generations, time running top to bottom.

![](/blog/img/breachpoint-ctf-ii/rule-of-thumb-1.png)

> Figure 1 — ticket.png (997 × 64): the last 64 generations of the system, shown as stored (a white pixel is a 1 bit).

## 2. Step 1 — Identifying the rule

In an ECA every cell of the next generation depends on just three cells (left, center, right) of the previous one. That is 23 = 8 possible inputs, each mapped to 0 or 1, giving exactly 28 = **256 rules**. A space that small is simply enumerated — together with both boundary conventions (periodic / fixed zeros) and both polarities of the image:

```
def step(row, rule, boundary):
    if boundary == 'periodic':
        L, R = np.roll(row, 1), np.roll(row, -1)
    else:
        L = np.concatenate(([0], row[:-1])); R = np.concatenate((row[1:], [0]))
    idx   = (L << 2) | (row << 1) | R
    table = np.array([(rule >> i) & 1 for i in range(8)], dtype=np.uint8)
    return table[idx]
for pol in (0, 1):                       # try the image and its inverse
    g = a if pol == 0 else 1 - a
    for boundary in ('periodic', 'zero'):
        for rule in range(256):
            if all(np.array_equal(step(g[i], rule, boundary), g[i+1])
                   for i in range(len(g) - 1)):
                print("MATCH", pol, boundary, rule)
MATCH pol(invert=0) boundary=periodic rule=150
MATCH pol(invert=1) boundary=periodic rule=150
```

Exactly one answer: **Rule 150 with periodic boundaries**, matching all **63 of 63** row transitions. The “ring of 997 cells” hypothesis is confirmed, and since the rule maps row *i* to row *i*+1, time really does run downwards — row 0 is the oldest surviving generation.

The rule matching *both* polarities is not a bug: Rule 150 is **self-complementary**. Inverting the whole image still satisfies it, because XOR of three bits flips when all three are flipped. Worth remembering for the decoding step.

| Neighbourhood (left, center, right) | `111` | `110` | `101` | `100` | `011` | `010` | `001` | `000` |
|---|---|---|---|---|---|---|---|---|
| **New cell (150 = 0b10010110)** | `1` | `0` | `0` | `1` | `0` | `1` | `1` | `0` |

> Table 1 — Truth table of Rule 150. Read closely it is just `a XOR b XOR c`, which is the key to the entire challenge.

## 3. Step 2 — Why time can be reversed

Most ECAs are **not** invertible: many different states collapse onto the same successor row, so stepping backwards explodes into a search tree. Rule 150 is different, because it is **linear over GF(2)**:

s′\[i\] = s\[i−1\] XOR s\[i\] XOR s\[i+1\] (all indices modulo n = 997)

Represent a state as the polynomial `s(x) = Σ si xi` in the ring

R = GF(2)\[x\] / (x997 + 1)

This ring models the periodic boundary **exactly**: multiplying by `x` is a cyclic shift by one cell. One generation of the automaton is then simply **multiplication by** p(x) = 1 + x + x996 (since x996 ≡ x−1 in R)

The system is reversible precisely when `p(x)` is a unit of R. Note that `p(x) = x−1(1 + x + x2)` and `x` is always a unit, so only `1 + x + x2` matters:

- `(1 + x + x2)(1 + x) = 1 + x3`, so any common divisor of `1+x+x2` and `x997+1` must divide `gcd(x3+1, x997+1) = xgcd(3,997)+1 = x+1`.
- But `x+1` does **not** divide `1+x+x2` (substituting x = 1 gives 1+1+1 = 1 ≠ 0).
- Hence `gcd(1+x+x2, x997+1) = 1`, **p is invertible**, and one step is a bijection on all 2997 states.

In other words: because **997 is prime and not divisible by 3**, the history is **unique** — every row has exactly one preimage. (Had the author picked a width divisible by 3 the transition matrix would be singular and no unique solution would exist.) The inverse `q = p−1` comes straight out of the **extended Euclidean algorithm** over `GF(2)[x]`; it is a dense polynomial with 665 non-zero coefficients.

## 4. Step 3 — Where the “enormous number of steps” hides

Reversal works, but how many steps back? Both brute-force angles are dead ends:

- **Stepping back one at a time:** I walked back 60,000 generations looking for a sparse row or any ASCII

substring — nothing. The flag is much further away than that.

- **Exploiting the orbit period:** the multiplicative order of 2 mod 997 is 332, so `x997+1 = (x+1)·f1·f2·f3` with each `fi` irreducible of degree 332. The orbit period is therefore on the order of `2332` — hopeless to

scan.

So the number must be in the file. Listing the PNG chunks:

```
import struct
d = open("ticket.png", "rb").read(); i = 8
while i < len(d):
    ln  = struct.unpack(">I", d[i:i+4])[0]
    typ = d[i+4:i+8].decode()
    print(typ, ln, d[i+8:i+8+ln].hex() if typ != "IDAT" else "<...>")
    i += 12 + ln
IHDR  13    000003e5 00000040 01000000 00
IDAT  8075  <...>
stEP  8     00 00 00 e8 d4 a5 10 00        <-- not a standard PNG chunk!
IEND  0
```

`stEP` does not exist in the PNG specification. Chunk semantics live in the case of each letter: a lowercase first letter means *ancillary* — viewers may ignore it, which is why the file opens normally and the chunk stays invisible; a lowercase second letter means *private*, i.e. an application-defined chunk. Its 8 big-endian bytes read:

0x000000E8D4A51000 = **1,000,000,000,000 = 1012**

That is the “enormous number of steps”. Lesson: with CTF images, always dump the chunks and metadata before guessing.

## 5. Step 4 — Rewinding 1012 − 63 steps in 0.2 seconds

The image holds the **last** 64 generations, so row 63 is generation 1012 and row 0 is generation `1012 − 63`. From row 0 we need to rewind `k = 1012 − 63 = 999,999,999,937` steps.

Simulating that step by step is out of the question: even an optimised O(n) back-step at about 20 µs per generation would run for more than **seven months**. But rewinding k steps is just **multiplication by qk**, and powers come from **repeated squaring**: roughly 40 multiplications of 997-bit polynomials.

```
def powmod(base, exp):          # q^exp mod (x^997 + 1), ~40 multiplications
    r = 1
    while exp:
        if exp & 1:
            r = mul(r, base)
        base = mul(base, base)
        exp >>= 1
    return r
q    = inverse(P)                            # extended Euclid: q = p^-1
back = steps - 63                            # 999_999_999_937
gen0 = to_bits(mul(powmod(q, back), to_poly(grid[0])))
print(int(gen0.sum()))                       # -> 95
```

To guard against an off-by-one in the generation numbering I swept `delta = 0..69` (rewinding `1012 − delta`

steps); only `delta = 63` produced valid ASCII.

The recovered state has **95 one-bits out of 997**, where a generic row of this system carries about 500. This is clearly hand-crafted rather than noise:

![](/blog/img/breachpoint-ctf-ii/rule-of-thumb-2.png)

*Figure 2 — the recovered generation 0: almost entirely zeros, with all the information packed into a small cluster at the* **far right edge***.*

![](/blog/img/breachpoint-ctf-ii/rule-of-thumb-3.png)

> Figure 3 — the first 64 generations starting from that state: the message immediately spreads outwards along its light cone, and after 1012 steps it is mixed into the noise of Figure 1.

## 6. Step 5 — Decoding the message

Of the 997 bits in generation 0, the **first 789 are all zero**; everything lives in the **last 208 bits** = 26 bytes × 8 bits = 26 ASCII characters, **right-aligned**. Since `997 mod 8 = 5`, prepend `(−997) mod 8 = 3` zero bits so the bytes line up, then pack MSB-first:

```
pad = (-997) % 8                        # = 3
buf = np.zeros(997 + pad, dtype=np.uint8)
buf[pad:] = gen0                        # right-aligned
msg = np.packbits(buf).tobytes().lstrip(b"\x00")
print(msg.decode())                     # BREACH{RuL3_1$0_!s_l!n3aR}
```

![](/blog/img/breachpoint-ctf-ii/rule-of-thumb-4.png)

> Figure 4 — the final 208 bits of generation 0 split into 26 bytes with their ASCII characters (a dark cell is a 1 bit).

A note on polarity: since Rule 150 is self-complementary there are in principle two complementary solutions. Just try both — the one that decodes to readable ASCII is the intended one (here it matches the file's own polarity, where a 1 bit is a white pixel).

## 7. Verification

Getting readable text is not proof. Take the recovered generation 0, run it **forward** `1012 − 63` steps (fast exponentiation again) plus 63 more, and compare against the original image:

```
$ python solve_full.py
[+] image    : 997 cells x 64 generations
[+] ECA rule : [150]
[+] stEP     : 1000000000000
[+] back 999999999937 steps, popcount = 95
[+] FLAG     : BREACH{RuL3_1$0_!s_l!n3aR}
[+] verify   : OK - rebuilt 64/64 rows
```

All **64 of 64 rows** are reproduced pixel for pixel, so the recovered state is the unique and correct one. The whole script runs in **0.19 s**.

## 8. Flag

<p class="flag"><span>Flag</span><code>BREACH{RuL3_1$0_!s_l!n3aR}</code></p>

Read as leetspeak: **“Rule 150 is linear”** — exactly the property used to break the challenge. The flag is its own solution.

## 9. Takeaways

- **Dump metadata before brute-forcing.** A non-standard PNG chunk (ancillary + private) is completely

invisible to image viewers yet can carry the one parameter you need. `pngcheck -v`, or twenty lines of Python, is enough.

- **Recognise linear ECAs.** Rules 60, 90, 102 and 150 are pure XOR, hence multiplication in a GF(2)

polynomial ring. Invertibility reduces to a single `gcd` — no SAT solver or backtracking required.

- **Huge step counts mean exponentiation.** Once the transformation is linear, “1012 steps” and “40

multiplications” are the same thing. Simulation is the last resort, not the first.

- **The width 997 is not arbitrary.** In a CTF an awkward constant is usually a signal: here it guarantees

invertibility (prime, and not divisible by 3).

- **Always verify in the forward direction.** Replaying your candidate solution and matching every pixel is the

only way to know you did not just get lucky with a readable substring.

## Appendix A — Full solve script

Run it in the same directory as `ticket.png`; it only needs `numpy` and `pillow`. The script detects the rule, reads the step count from the `stEP` chunk, solves, and verifies itself.

```
#!/usr/bin/env python3
"""Rule of Thumb - solver.
ticket.png = the last 64 generations of ECA Rule 150 on a 997-cell ring.
The step count is hidden in a custom PNG chunk named "stEP" = 10^12.
Rule 150 is linear over GF(2) => invertible => walk back 10^12-63 steps
with fast polynomial exponentiation in GF(2)[x]/(x^997+1).
"""
import struct
import numpy as np
from PIL import Image
N = 997
MOD = (1 << N) | 1                       # x^997 + 1
P = 1 | (1 << 1) | (1 << (N - 1))        # 1 + x + x^996  <-> left ^ center ^ right
# ---------- 1. Read the image + pull the step count from the stEP chunk ----------
def read_png(path):
    grid = np.array(Image.open(path).convert("1")).astype(np.uint8)
    steps = None
    blob = open(path, "rb").read()
    i = 8
    while i < len(blob):
        ln = struct.unpack(">I", blob[i:i + 4])[0]
        typ = blob[i + 4:i + 8]
        if typ == b"stEP":
            steps = int.from_bytes(blob[i + 8:i + 8 + ln], "big")
        i += 12 + ln
    return grid, steps
# ---------- 2. Identify the ECA rule ----------
def eca_step(row, rule):
    idx = (np.roll(row, 1) << 2) | (row << 1) | np.roll(row, -1)
    tbl = np.array([(rule >> i) & 1 for i in range(8)], dtype=np.uint8)
    return tbl[idx]
def detect_rule(grid):
    return [r for r in range(256)
            if all(np.array_equal(eca_step(grid[i], r), grid[i + 1])
                   for i in range(len(grid) - 1))]
# ---------- 3. Polynomial arithmetic over GF(2)[x]/(x^997+1) ----------
def clmul(x, y):
    r = 0
    while y:
        b = y & -y
        r ^= x << (b.bit_length() - 1)
        y ^= b
    return r
def reduce_mod(r):
    while r.bit_length() > N:
        r = (r & ((1 << N) - 1)) ^ (r >> N)
    return r
def mul(x, y):
    return reduce_mod(clmul(x, y))
def divmod_poly(a, b):
    q, db = 0, b.bit_length() - 1
    while a and a.bit_length() - 1 >= db:
        sh = a.bit_length() - 1 - db
        q ^= 1 << sh
        a ^= b << sh
    return q, a
def inverse(p):
    """Extended Euclid: find p^-1 mod (x^997+1)."""
    r0, r1, s0, s1 = MOD, p, 0, 1
    while r1:
        q, r = divmod_poly(r0, r1)
        r0, r1 = r1, r
        s0, s1 = s1, s0 ^ clmul(q, s1)
    assert r0 == 1, "not invertible"
    return reduce_mod(s0)
def powmod(base, exp):
    r = 1
    while exp:
        if exp & 1:
            r = mul(r, base)
        base = mul(base, base)
        exp >>= 1
    return r
def to_poly(bits):
    v = 0
    for i in np.nonzero(bits)[0]:
        v |= 1 << int(i)
    return v
def to_bits(poly):
    return np.array([(poly >> i) & 1 for i in range(N)], dtype=np.uint8)
# ---------- 4. Solve ----------
def main():
    grid, steps = read_png("ticket.png")
    print("[+] image    :", grid.shape[1], "cells x", grid.shape[0], "generations")
    print("[+] ECA rule :", detect_rule(grid))
    print("[+] stEP     :", steps)
    q = inverse(P)                       # one step backwards
    assert mul(P, q) == 1
    back = steps - (grid.shape[0] - 1)   # row 0 = generation steps-63
    gen0 = to_bits(mul(powmod(q, back), to_poly(grid[0])))
    print("[+] back", back, "steps, popcount =", int(gen0.sum()))
    # bits -> ASCII, right-aligned (the message sits in the last 208 bits)
    pad = (-N) % 8
    buf = np.zeros(N + pad, dtype=np.uint8)
    buf[pad:] = gen0
    msg = np.packbits(buf).tobytes().lstrip(b"\x00")
    print("[+] FLAG     :", msg.decode())
    # Verification: replay forward and match every row of the image
    row = to_bits(mul(powmod(P, back), to_poly(gen0)))
    ok = np.array_equal(row, grid[0])
    for i in range(1, grid.shape[0]):
        row = np.roll(row, 1) ^ row ^ np.roll(row, -1)
        ok &= np.array_equal(row, grid[i])
    print("[+] verify   :", "OK - rebuilt 64/64 rows" if ok else "FAIL")
if __name__ == "__main__":
    main()
```
