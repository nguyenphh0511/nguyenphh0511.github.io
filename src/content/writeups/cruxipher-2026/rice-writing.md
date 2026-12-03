## TL;DR

The 135.3 MB attachment is a plain 10000×10000 PNG of rice grains on a wooden table — no appended archive, no metadata, no LSB stego. Each **grain is one character**. Threshold the image, label the connected components, take each component's **pixel area**, **sort the areas ascending**, and map chr(area % 256). The resulting plaintext is RiceGum's Wikipedia biography with the flag spliced into it.

<p class="flag"><span>Flag</span><code>cruXipher{riCegOesWiThaNyThinG}</code></p>

## 1. Reading the prompt

The description is a long piece of flavour text about Anatolian rice-writing artisans. Almost all of it is decoration, but four phrases are load-bearing. Mapping them to concrete operations is the whole challenge:

**Phrase in the description What it actually means**

One grain = one character. The grains are the units. "only one letter can be embedded in a rice grain"

"the size of the grain is just how big it Size means **pixel area** — the count of pixels in the blob — not *appears* or **how much space it occupies**" its length, not its bounding box, not the file size.

"what is written is often not just dependent on "What remains" = a **remainder**. The character is area mod n. how big it is, but rather **what remains of it**"

**Hint:** "Even an unordered list of integers has Connected-component labelling returns grains in raster order, an inherent order if you sort it." which is meaningless here. **Sort the areas ascending** to recover the character order.

The **osint** tag is a red herring in the usual sense: there is nothing to look up online to *get* the flag. It only makes sense in hindsight, once the decoded plaintext turns out to be a scraped encyclopaedia article (see section 5).

## 2. Recon — ruling out the usual suspects

A 135 MB image screams "something is appended." It is not. Both ends of the file are a well-formed PNG:

```
$ xxd rice_grains.png | head -2
00000000: 8950 4e47 0d0a 1a0a 0000 000d 4948 4452  .PNG........IHDR
00000010: 0000 2710 0000 2710 0802 0000 0035 2cf5  ..'...'......5,.
$ xxd rice_grains.png | tail -1
08751050: 4945 4e44 ae42 6082                      IEND.B`.
```

IHDR gives 0x2710 × 0x2710 = **10000×10000**, bit depth 8, colour type 2 (truecolour RGB). The file ends exactly on IEND — there is no trailing ZIP, RAR or tarball, and im.info is empty, so there is no tEXt/zTXt comment either. The size is honest: 300 MB of raw RGB, and the wood grain and the subtle noise on every grain defeat PNG's filters, so it only compresses to 135 MB. That noise is deliberate — it is what stops you from guessing that the shapes are flat-coloured.

![](/blog/img/cruxipher-2026/rice-writing-1.png)

> Figure 1 — the full 10000×10000 image, downsampled. A disc of rice grains on a dark wooden table.

## 3. Segmentation

The key question is whether the grains can be separated cleanly. Visually they look crowded and overlapping, which would normally force a watershed or an ellipse fit. Fortunately the generator drew every grain with a thin dark gap around it, so a naive threshold is enough. The luminance histogram is sharply bimodal with a completely empty valley between roughly 56 and 160:

![](/blog/img/cruxipher-2026/rice-writing-2.png)

> Figure 2 — luminance histogram (log scale). Wood sits near 20–50, rice near 170–230, and nothing lives in between. Any threshold in the gap works; 128 is the obvious choice.

Applying lum > 128 and labelling with 4-connectivity gives **311 components**. Two sanity checks confirm the segmentation is right rather than merely plausible:

- **No specks.** The smallest component is 41 026 px and the largest is 120 435 px. There is no debris, no anti-aliasing fringe surviving as its own blob, and nothing that is obviously two grains fused (a merge would show up as a huge outlier near 2× the maximum).
- **No duplicate areas.** All 311 areas are distinct, which is exactly what a scheme that sorts by area needs.

![](/blog/img/cruxipher-2026/rice-writing-3.png)

![](/blog/img/cruxipher-2026/rice-writing-4.png)

> Figure 3 — a 1400×1400 crop. Left: the original, showing the per-grain noise and soft shadows. Right: the same region after lum > 128. Grains that look like they touch are in fact separated by a dark seam.

## 4. Decoding

Plotting the 311 areas in sorted order gives a near-linear staircase from 41 026 to 120 435, with an average step of about 256 and no plateaus. That shape is the tell: the areas were not drawn from a natural distribution, they were *constructed*, and the uniform spacing exists specifically so that the sort is unambiguous.

![](/blog/img/cruxipher-2026/rice-writing-5.png)

> Figure 4 — the 311 grain areas sorted ascending. Smooth, strictly increasing, average step ~256.

An average step of ~256 across a sorted sequence is a strong hint that the intended modulus is **256**: the construction is essentially area\[i\] = base + 256\*i + ord(ch\[i\]), so sorting by area recovers the original index order and the remainder recovers the byte. Taking chr(area % 256) over the sorted list yields printable ASCII for all 311 characters on the first try — no spaces, no punctuation, which is consistent with a generator that stripped everything outside \[A-Za-z{}\].

Because every area happens to land below 2×128 of its step, % 128 produces identical output here. % 95 and % 127 produce garbage, which rules them out immediately.

## 5. The plaintext

All 311 decoded characters, wrapped for readability:

```
BryanQuangLe{bOrNNovEmbErNineTYnINetYsIX}betterknownasRiceGumisan
AmericanvideouploaderandonlinestreamerHeisbestknownforhisdisstrac
ksandonlinefeudswithothercruXipher{riCegOesWiThaNyThinG}personali
tiesSincecreatinghislinuxricingchannelhischannelhasreceivedovert
entrillionsubscribersandovertwoquintillionvideoviews
```

This is the opening of the Wikipedia article on **RiceGum** (Bryan Quang Le), lightly edited — the subscriber and view counts have been inflated to absurd figures, and "his linux ricing channel" is a pun swapped in for the original text. That is where the **osint** tag earns its keep: recognising the source text is the confirmation that you decoded correctly, not a step on the way to the flag.

### The decoy

The plaintext contains **two** brace-delimited strings in identical style:

**Decoy.** Wrong prefix — it is the subject's real name plus his `BryanQuangLe{bOrNNovEmbErNineTYnIN` birth date (November 1996) written out. `etYsIX}`

**The flag.** Matches the CTF's own prefix. `cruXipher{riCegOesWiThaNyThinG}`

Both use mixed-case wording in the same house style, so the only discriminator is the prefix. Always check it against the event's declared flag format before burning a submission attempt.

## 6. Full solver

Verified end to end: 311 components, ~6 s once the PNG is in page cache, peak memory roughly 2 GB (the float64 luminance array alone is 800 MB — use a.sum(2) > 384 on integers if memory is tight).

```
import numpy as np
from PIL import Image
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None          # 100 MP exceeds Pillow's decompression-bomb cap
a = np.asarray(Image.open('rice_grains.png').convert('RGB'))
lum = a.mean(axis=2)
mask = lum > 128                       # the histogram valley is empty from ~56 to ~160
lab, n = ndimage.label(mask)           # -> 311 components
areas = np.bincount(lab.ravel())[1:]   # drop label 0 (background)
areas.sort()                           # the hint: sorting restores character order
print(''.join(chr(v % 256) for v in areas))
# BryanQuangLe{...}...cruXipher{riCegOesWiThaNyThinG}...
```

## 7. Notes and pitfalls

- **Pillow refuses the file by default.** At 100 megapixels it trips the decompression-bomb guard; you must set Image.MAX\_IMAGE\_PIXELS = None.
- **Do not profile the colours naively.** np.unique(..., axis=0) over 100 M RGB rows takes many minutes. Pack to a single uint32 and use np.bincount instead — seconds.
- **"Size" is area, not length.** Measuring each grain's major axis or bounding box gives values far too small and decodes to noise.
- **Do not skip the sort.** ndimage.label numbers components in raster-scan order, which is unrelated to the message order; decoding without sorting produces a convincing-looking but wrong character soup.
- **Noise is cosmetic.** Per-pixel noise on the grains and the wood exists only to inflate the file and discourage flat-colour assumptions. It never crosses the threshold, so it does not affect any area by even one pixel.

**Flag:** `cruXipher{riCegOesWiThaNyThinG}`
