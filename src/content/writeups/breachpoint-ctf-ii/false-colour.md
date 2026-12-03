**Challenge text.** “The eye sees RGB colours. A very pretty scene. The file sees more. Play with colours and try to paint with it. Show your creative side. Find the hidden flag.”

<p class="flag"><span>Flag</span><code>BREACH{false_color_reveals_the_hidden_layer}</code></p>

**TL;DR.** A 46 MB PNG hides a second PNG in its pixel LSBs, read along a prime-stride walk that cycles the colour channels in the order **G, A, B, R**. That inner image carries a pointer in its alpha channel to a third payload in its blue channel – which turns out to be a **decoy**. The real flag sits in a different container, at a different stride, found by sweeping every possible stride for the container signature rather than for the flag text.

Five fake flags are planted along the way. The challenge is less about any single clever trick and more about not trusting the breadcrumbs it hands you.

## 1. Recon: the file list lies

The archive unpacks to seven files. The first thing worth doing is checking magic bytes rather than extensions – which is exactly what “the file sees more” is nudging at.

| File | Real type | Verdict |
|---|---|---|
| bin/flag.txt | ASCII | Fake flag #1 |
| bin/pixelated.png | PNG, 3200x1203, 2 colours | Fake flag #2, dark-on-dark text |
| images/flowers.png | **JPEG** | Clean stock photo |
| images/green.png | **JPEG** | Clean stock photo |
| images/pixels.png | **AVIF** | Clean pixel art |
| images/image.png | PNG, 6000x4000, RGBA | The real carrier |

![](/blog/img/breachpoint-ctf-ii/false-colour-1.png)

> Figure 1 - bin/pixelated.png, contrast-boosted: BREACH{haha\_fooled\_you} Figure 2 - images/image.png, the 6000x4000 carrier: Ban Gioc waterfall, visually untouched

![](/blog/img/breachpoint-ctf-ii/false-colour-2.png)

The carrier is the only file with an alpha channel, and the alpha channel is where everything starts. Its statistics give the game away immediately:

```
R  min 0   max 255   mean 125.77
G  min 0   max 255   mean 143.88
B  min 0   max 255   mean 126.36
A  min 254 max 255   mean 254.98    <-- two values only, 397,438 px at 254
```

A fully opaque photo has no business containing 397,438 pixels of alpha = 254. Those are payload bits. The PNG also carries a `tEXt` chunk:

```
Comment: The image is only the carrier. GABR / 7919 / 104729
```

## 2. Layer 1: decoding GABR / 7919 / 104729

Two observations pin the scheme down before the hint is even needed.

- **Every** alpha = 254 pixel has x congruent to 0 (mod 4). The carrier pixels are therefore spaced 4 apart, so the stride is a multiple of 4.
- Re-index the image onto that sub-lattice and walk it with stride 104729: the modified pixels collapse into one **contiguous block** of 791,767 steps. A wrong stride scatters them uniformly, so this is proof the stride is right.

That gives the reading rule. `GABR` is the channel order, 7919 the start pixel, 104729 the stride:

```
p_i     = (7919 + i * 104729) mod 24,000,000      # pixel index
channel = [G, A, B, R][i mod 4]                   # one LSB per step
```

**The trap I nearly fell into.** I first tested whether R, G and B were modified at the *same* pixels as alpha and concluded they were untouched. They are untouched there – because the 4-channel cycle lands each channel on a *different* pixel. Alpha writes hit x = 0 (mod 4), green hits x = 3, blue x = 1, red x = 2. Checking each channel at its own phase shows all four drop to exactly 0.5000 neighbour-correlation inside the payload window:

```
phase 0 (G)  agree_in=0.5001   agree_out=0.5044
phase 1 (A)  agree_in=0.4980   agree_out=1.0000
phase 2 (B)  agree_in=0.4997   agree_out=0.5226
phase 3 (R)  agree_in=0.4996   agree_out=0.5077
```

The extracted stream is 395,883 bytes: a 45-byte header with magic `F00DBABE CAFE1234`, a SHA-256 of the payload, and an embedded PNG.

## 3. Layer 2: the inner image and its alpha hint

![](/blog/img/breachpoint-ctf-ii/false-colour-3.png)

> Figure 3 - the extracted 551x310 PNG, composited over white so its alpha text shows

Its `tEXt` chunks set the tone: *“The eye sees RGB. The file sees more.”*, Software `FalseColour`, and – the useful one – *“Three channels are enough. Usually.”* Stretching the alpha channel paints the hint:

![](/blog/img/breachpoint-ctf-ii/false-colour-4.png)

> Figure 4 - alpha channel of the inner PNG, contrast-stretched

Two of its three colour LSB planes hold fake flags, and its alpha LSB plane holds a structured container:

```
R LSB plane (raster)  ->  BREACH{RED_IS_NOT_THE_ANSWER}
G LSB plane (raster)  ->  BREACH{KEEP_LOOKING}
A LSB plane (raster)  ->  AC3C 01000000 0f 'B2:4241|S7:7919' + 32 bytes
```

The container format is simple and self-describing:

```
[ 4-byte magic ][ uint32 version ][ uint8 len ][ data ][ sha256(data) ]
```

Decoding the parameter string: `B2` = channel index 2 (blue), `4241` = start, `S7` = stride label, `7919` = stride.

## 4. Layer 3: the decoy trail

Following that pointer into the blue channel does produce data – two more containers:

```
blue LSB, start 4241, stride 7919:
  @0   FC3C v1 len=8   'DECOY!!!'         + sha256
  @49  FC3C v1 len=15  'B2:4241|S7:7919'  + sha256    <-- points at itself
```

One is labelled `DECOY!!!` outright; the other just restates the coordinates you already used. The pointer chain loops, and the painted hint – **BLUE IS NOT WHERE YOU THINK** – is the author saying the advertised coordinates are bait. Past byte 105 the stream is ordinary image noise.

A key realisation here: the 32-byte trailers are not ciphertext. `sha256("DECOY!!!")` and `sha256("B2:4241|S7:7919")` reproduce them exactly. They are integrity checks – which means a container can be recognised with **zero false positives**.

## 5. Layer 4: sweeping for the signature, not the flag

This is the step that actually solves the challenge. Searching every channel, bit plane, scan order and stride for the string `BREACH{` finds nothing beyond the decoys – the real payload is zlib-compressed, so the flag text is simply not present as bytes anywhere in the image.

The fix is to search for what a container always starts with. Every container has the literal version field `01 00 00 00` at offset 4, so sweep all 170,809 strides looking for those 32 bits instead:

```
for s in range(1, N):                      # every possible stride
    res = (P == T[0])
    for i in range(1, 16):                 # 16-bit prefilter on 01 00 00 00
        res &= (np.roll(P, -i*s) == T[i])
        if not res.any(): break
    # survivors -> verify all 32 bits, then parse and check sha256
```

Among the random hits, one container is real – a **new magic** at a **stride nobody pointed at**:

```
blue bit 0,  start 27040,  stride 17307
FC4F | version 1 | length 86
  [1 byte 0x2c][ sha256(flag), 32 B ][ zlib stream, 53 B ]
```

Note the format shift: `FC4F` uses a **uint32** length field where `FC3C` used a single byte – a last small trap for anyone who hard-coded the earlier parser. Inflating the 53-byte zlib stream gives the flag, and the stored digest confirms it:

```
sha256 stored  : 176eea9459c4b69b3793199582585da81671c99551aef03606540eebc04e7a80
sha256 of flag : 176eea9459c4b69b3793199582585da81671c99551aef03606540eebc04e7a80
INTEGRITY OK   : True
```

<p class="flag"><span>Flag</span><code>BREACH{false_color_reveals_the_hidden_layer}</code></p>

## 6. Every decoy in the challenge

| # | Location | Content |
|---|---|---|
| 1 | bin/flag.txt | BREACH{it's\_not\_that\_obvious} |
| 2 | bin/pixelated.png | BREACH{haha\_fooled\_you} |
| 3 | inner PNG, red LSB plane | BREACH{RED\_IS\_NOT\_THE\_ANSWER} |
| 4 | inner PNG, green LSB plane | BREACH{KEEP\_LOOKING} |
| 5 | blue walk 4241 / 7919 | FC3C container labelled DECOY!!! |
| **#** | **Location** | **Content** |
| - | blue walk 4241 / 7919 | Second FC3C container pointing back at itself |
| - | carrier alpha, ~97 KB | Max-entropy filler (the compressed inner PNG) |
| - | images/\*.png | Three files with deliberately wrong extensions |

## 7. Full solve script

Run from the extracted challenge directory. Both SHA-256 assertions pass, so the chain is verified end to end rather than merely plausible.

```
#!/usr/bin/env python3
"""False Colour - full solve chain."""
import numpy as np, zlib, hashlib, struct, io
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
# ---------- Layer 1: image.png, walk GABR / start 7919 / stride 104729 ----------
car = np.array(Image.open("images/image.png")).reshape(-1, 4)   # RGBA, 24,000,000 px
N, STRIDE, START = car.shape[0], 104729, 7919
GABR = np.array([1, 3, 2, 0])                                   # G,A,B,R -> RGBA indices
n = 4 * 791767 + 64                                             # payload length in steps (+slack)
i = np.arange(n, dtype=np.int64)
pix = (START + i * STRIDE) % N
bits = (car[pix, GABR[i % 4]] & 1).astype(np.uint8)
bits = bits[:len(bits) // 8 * 8]
msg = np.packbits(bits.reshape(-1, 8), axis=1).ravel().tobytes()
assert msg[:8] == b"\xf0\x0d\xba\xbe\xca\xfe\x124"              # F00DBABE CAFE1234
png = msg[msg.index(b"\x89PNG"): msg.index(b"IEND") + 8]
assert hashlib.sha256(png).digest() == msg[13:45]               # header integrity check
open("stage2.png", "wb").write(png)
# ---------- Layer 2+3: the pointers (both are traps) ----------
sub = np.array(Image.open("stage2.png").convert("RGBA")).reshape(-1, 4)
M = sub.shape[0]                                                # 551 x 310 = 170,810
def walk(chan, start, stride, bit=0):
    j = np.arange(M, dtype=np.int64)
    b = ((sub[(start + j * stride) % M, chan] >> bit) & 1).astype(np.uint8)
    return np.packbits(b[:M // 8 * 8].reshape(-1, 8), axis=1).ravel().tobytes()
alpha = walk(3, 0, 1)                                           # AC3C -> "B2:4241|S7:7919"
blue  = walk(2, 4241, 7919)                                     # FC3C "DECOY!!!" + self-ref
# ---------- Layer 4: the real container ----------
real = walk(2, 27040, 17307)
assert real[:4] == b"FC4F"
length  = struct.unpack("<I", real[8:12])[0]
payload = real[12:12 + length]
digest, blob = payload[1:33], payload[33:]
flag = zlib.decompress(blob)
assert hashlib.sha256(flag).digest() == digest
print(flag.decode())
```

## 8. Takeaways

- **Let the data pick the parameters.** The stride was confirmed by the fact that it makes the modified pixels contiguous – not by trusting the hint. The same trick located the payload boundary without guessing.
- **Check each channel at its own phase.** A channel-cycling walk writes each channel at a different pixel offset, so a naive “is this channel touched?” test at one position answers no for three of the four channels.
- **Search for structure, not for the answer.** Grepping for `BREACH` fails the moment a payload is compressed or encrypted. A container header, a magic, or a self-verifying checksum is a far better needle – and a checksum gives zero false positives.
- **Treat in-band hints as untrusted input.** Every pointer in this challenge was honest about its format and dishonest about its destination. The painted line *BLUE IS NOT WHERE YOU THINK* was a literal instruction to distrust the parameters it shipped with.
