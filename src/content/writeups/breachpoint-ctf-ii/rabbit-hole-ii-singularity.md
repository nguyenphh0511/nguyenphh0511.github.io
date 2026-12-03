Writeup · 2026-10-04 · Steganography · Insane · 900 points `BREACH{spacetime_warps_the_flag}` — a four-stage steganography chain: challenge.png hides an encrypted payload in one DCT coefficient per block, the image's own pixel histogram supplies the decryption key, and a 3D reconstruction of scan.mkv supplies the byte order.

## Stage 1 — The payload in challenge.png

The payload is one DCT coefficient per 8x8 block, and it is invisible to every standard tool because nothing about the file is wrong.

challenge.png is a clean 640x400 8-bit grayscale PNG: three chunks, valid CRCs, no trailing data, no LSB anomaly, full 0-255 histogram with no gaps. The brief says so outright — every tool comes back clean, because they are all answering a global question about local data.

Split the image into 8x8 blocks (80 x 50 of them) and take a 2D DCT of each. Coefficient **(3,3)** is the carrier. In block-rows 0-12 — the dark sky at the top — its value has been overwritten with roughly plus or minus 46, where natural image content would sit near zero with a standard deviation of about 7.5. The bit is the **sign**; blocks are read in raster order.

### The clipping trap

A naive magnitude threshold gets this wrong, and that is what makes the stage hard. The sky is dark enough (pixel values around 5-10) that adding a 46-amplitude (3,3) basis function drives pixels below zero, where they clip at 0. Clipping removes part of the pattern, so the measured coefficient shrinks:

**Block Pixels equal to 0 Measured abs C(3,3)**

Carrier, unclipped 0 45 to 52

Carrier, clipped 1 to 14 31 to 47

Natural image content 0 35 or below

The two populations overlap on magnitude alone, but separate cleanly once you add a second feature: **a block containing a 0-valued pixel is almost certainly a carrier**. Of the 512 carriers, 500 contain clipped pixels; only 2 non-carrier blocks do. Clipping never flips the sign, so every bit still reads correctly once the block is identified.

The working rule is `(zeros == 0 and abs(C) >= 44) or (zeros > 0 and abs(C) >= 36)`, then force-include block (10,34) and drop block (10,71). That yields **exactly 512 carriers**, which is the number the challenge wants: 256 bits of decoy plus 256 bits of ciphertext.

Reading the 512 signs gives 64 bytes:

Bytes 0-31: `BREACH{apparent_horizon_mirage!}` — the decoy. The brief warns you: *the first thing*

•

*you pull out will look exactly like the flag. It isn't.*

Bytes 32-63: `ce17cb5b32f78099cab3f932d36764714629b490358a70ab9b53d56937d18ec2` — high

• entropy, and **not** a hash. It is ciphertext.

- **Rabbit Hole II: Singularity:** 1

## Stage 2 — The key comes from the image itself

The image encrypts its own payload: the key is a histogram summary of every pixel the payload does not occupy.

There is no password anywhere in the challenge, and nothing in the PNG container holds a key. The derivation is:

Mask out the 512 carrier blocks — 512 x 64 = 32,768 pixels.

1

Histogram the remaining 223,232 pixels.

2

Rank values 0-255 by frequency, descending, ties broken by value ascending.

3

Take the 16 most common values as 16 raw bytes **in rank order**. That is the seed.

4

Keystream = SHA-256(seed followed by a 4-byte big-endian counter starting at 0), concatenating

5 digests until you have enough bytes. For 32 bytes, one digest is enough.

XOR the 32 ciphertext bytes with that keystream.

6

```
mask = np.zeros(img.shape, bool)
for b in carrier_block_indices:
    r, c = divmod(b, 80)
    mask[r*8:r*8+8, c*8:c*8+8] = True
h = np.bincount(img[~mask], minlength=256)
seed = bytes(np.argsort(-h, kind="stable")[:16].tolist())
keystream = hashlib.sha256(seed + (0).to_bytes(4, "big")).digest()
scrambled = bytes(x ^ y for x, y in zip(ciphertext, keystream))
```

The seed comes out as `070806090a0b0c050d0e0f1011121314` — the 16 values are 7, 8, 6, 9, 10, 11, 12, 5, 13, 14, 15, 16, 17, 18, 19, 20, which are simply the brightness levels of the dark sky, in order of how much of it they cover. The keystream is `b355ad284283f2f8b1df9a41ba172514275dd9d8329a6af4ec36b22a5294d1a3`, and the XOR gives:

```
}Bfsptra{lcsipAeatmHh_R_wegCeE_a
```

Printable ASCII, 32 bytes, with `B`, `R`, `E`, `A`, `C`, `H`, `{` and `}` each appearing exactly once. It is the flag with its characters in the wrong order.

Two things make this derivation work as a design. The key region is disjoint from the carrier blocks, so the author could compute it before embedding anything — there is no circularity. And ranking only the top 16 values is coarse enough that it survives the embedding entirely.

It is also self-diagnosing. On my first attempt the first 20 bytes decrypted to readable text and bytes 20-22 came out as control characters. A keystream that is wrong produces 32 bytes of noise, not 20 good ones — so the key was right and three ciphertext bytes were wrong. That pinned the error to carrier ranks 416-439 and led straight to the misclassified block (10,34), a carrier so heavily clipped that its coefficient had fallen to 31.5.

## Stage 3 — The order comes from scan.mkv

The video is a 36-frame orbit around 32 markers on a 4x8 grid at distinct depths; reconstruct the cloud and the depth ordering is the byte order.

- **Rabbit Hole II: Singularity:** 2

scan.mkv is 36 frames of 480x480 grayscale FFV1. Buried in a bright glow are 32 small discs, each rendered at a **unique constant brightness of 5 + 3k** for k = 0 to 31. The background is quantised to avoid every value congruent to 2 mod 3 in the range 5-98, reserving exactly those 32 values for the markers — so each disc segments out by exact pixel value, with no thresholding. Every disc draws the same 13-pixel core; a smaller count means it is partly occluded, which is both a filter for clean measurements and, later, a free consistency check.

Frame 0 is the key frame. All 32 discs sit in a tight 4x8 grid near image centre, and the layout reads straight off the pixels — disc k occupies row k//8 counted from the bottom, column k%8 from the left:

```
row 227:  o  p  q  r  s  t  u  v      discs 24-31
row 235:  g  h  i  j  k  l  m  n      discs 16-23
row 243:  8  9  a  b  c  d  e  f      discs  8-15
row 251:  0  1  2  3  4  5  6  7      discs  0-7
```

From there it is ordinary structure-from-motion. Take the centroid of every unoccluded disc in every frame (586 clean observations), then bundle-adjust with orthographic cameras — per-frame rotation, scale and translation — and points constrained to (col, row x sy, z) with z free per disc.

That converges at **0.389 px RMS**, which is the quantisation floor: the disc cores land on integer pixel centres, so a perfect fit still carries about 0.4 px of rounding. A free-point bundle adjustment with no lattice constraint reaches 0.256 px and returns the identical depth ordering. A perspective model drives the focal length to infinity, so the camera really is orthographic.

Three independent checks agree:

Constrained BA and free-point BA produce the same order.

•

The recovered structure is a clean 4x8 lattice: PC2 tracks the row index with within-row scatter of 0.02

• against a row spacing of 0.55.

All 78 inter-disc occlusion events in the video are consistent with the reconstructed depths — in every

• frame where two discs overlap, the one that stays whole is the one in front.

Depth gaps run from 1.19 to 2.43 in reconstruction units against a noise level near 0.05, so no two adjacent discs are ambiguous. Sorting ascending along the grid normal gives the permutation:

```
1 22 29 14 27 19 8 11 13 7 10 15 17 12 18 28 21 24 31 6 4 3 23 5 20 25 30 2 9 16 26 0
```

## Stage 4 — Reassembly

Apply the permutation as a gather, `flag[i] = scrambled[order[i]]`, and the flag falls out:

```
scrambled  }Bfsptra{lcsipAeatmHh_R_wegCeE_a
order      1 22 29 14 27 19 8 11 ...
flag       BREACH{spacetime_warps_the_flag}
```

The other three conventions (scatter, and either direction reversed) produce garbage, so the result is self-confirming — exactly one of the four readings is a well-formed flag, and it is also a sentence about what the whole challenge has been describing.

### Solver

- **Rabbit Hole II: Singularity:** 3

Stages 1, 2 and 4 in full. Stage 3's permutation is hard-coded here; deriving it is the bundle adjustment described above.

```
import numpy as np, hashlib
from scipy.fftpack import dct
from PIL import Image
img = np.array(Image.open("challenge.png"))
blocks = img.astype(float).reshape(50, 8, 80, 8).transpose(0, 2, 1, 3)
D = dct(dct(blocks - 128.0, axis=2, norm="ortho"), axis=3, norm="ortho")
C = D[:13, :, 3, 3].ravel()                           # carrier coefficient
zeros = (blocks[:13] == 0).sum(axis=(2, 3)).ravel()   # clipped pixels per block
sel = ((zeros == 0) & (abs(C) >= 44)) | ((zeros > 0) & (abs(C) >= 36))
sel[10 * 80 + 34] = True      # carrier clipped down to |C| = 31.5
sel[10 * 80 + 71] = False     # natural block at |C| = 52.4
idx = np.nonzero(sel)[0]
assert len(idx) == 512
bits = (C[idx] > 0).astype(np.uint8)
payload = np.packbits(bits.reshape(-1, 8), axis=1).ravel().tobytes()
decoy, ciphertext = payload[:32], payload[32:]
mask = np.zeros(img.shape, bool)
for b in idx:
    r, c = divmod(b, 80)
    mask[r*8:r*8+8, c*8:c*8+8] = True
hist = np.bincount(img[~mask], minlength=256)
seed = bytes(np.argsort(-hist, kind="stable")[:16].tolist())
keystream = hashlib.sha256(seed + (0).to_bytes(4, "big")).digest()
scrambled = bytes(x ^ y for x, y in zip(ciphertext, keystream))
order = [1, 22, 29, 14, 27, 19, 8, 11, 13, 7, 10, 15, 17, 12, 18, 28,
         21, 24, 31, 6, 4, 3, 23, 5, 20, 25, 30, 2, 9, 16, 26, 0]
print(bytes(scrambled[i] for i in order).decode())
# BREACH{spacetime_warps_the_flag}
```

## The dead end, and why it was worth hitting

The decoy cannot be rearranged into the flag, and there is a two-line proof — finding it is what forced the realisation that the second half is ciphertext.

Once you have a 32-byte permutation and a 32-byte flag-shaped string, applying one to the other is irresistible. It does not work, and you can prove it before writing any code.

In `BREACH{apparent_horizon_mirage!}` the characters `B`, `R`, `E`, `A`, `C`, `H`, `{` and `}` each occur **exactly once** — the inner text is all lowercase. A permutation only moves bytes, so for the output to read `BREACH{...}` those eight characters must land back where they started. Any valid permutation therefore **fixes indices 0-6 and 31**. The depth ordering fixes none of them: disc 1 sits at rank 0, disc 2 at rank 27, disc 3 at rank 21. So the decoy is not a scrambled flag, and no reading of the video will make it one.

The character sets settle it from the other direction too. The real flag contains no `o` and no `n`; the decoy contains no `v`. They are different multisets — neither can be an anagram of the other.

I confirmed it by exhaustion before trusting the argument: every three-word anagram over a 370,000-word dictionary (checked against the raw digest, permuted digests, and the digest's byte multiset), 616 million two-dictionary-word-plus-free-token variants, roughly 700 disc relabellings, all 230 powers of the permutation, grid transpositions, per-frame camera-depth orderings, and 64,800 candidate depth axes. All

- **Rabbit Hole II: Singularity:** 4

negative, consistently.

That is the useful part. The impossibility proof is what rules out the obvious reading and points at the only remaining one: if the decoy is not the scrambled flag, the scrambled flag has to be the other 32 bytes, and since those are not printable, something has been applied to them. From there the question becomes *what key*, and the answer is in the image.

### One loose end

The PNG carries a side channel nobody needs for the flag. Pillow discards per-row filter types, and this image uses filter 0 on 367 rows and filter 2 on 33 — every filter-2 row inside rows 0-63. Reading 1 for filter 2 across those 64 rows gives exactly 64 bits:

```
a0 1f fb 1f 44 46 59 d3
```

The author describes this as a yes/no check on a candidate flag, and says it is not a SHA-256. It does not match CRC-32, Adler-32 or CRC-64 in XZ, ECMA-182 or ISO form over the flag, the scrambled text or the decoy, in either bit order. Either the bit mapping differs from mine or it encodes something else. If you work it out, I would like to know.

### Credits

Challenge by ZenRage. Thanks to the author for the nudges that kept this moving without giving it away.

- **Rabbit Hole II: Singularity:** 5
