- **Category:** Web + steganography (LSB over RGBA)
- **Entry point:** The hidden `Data` metadata field of the suspect's account
- **Root cause:** The suspect's profile carries a PNG in a field no interface renders. The image hides the flag in the least significant bits of its pixels, length-prefixed, across all four RGBA channels.
- **Skills:** JWT forgery (carried from Chapter 2), object-id arithmetic (from Chapter 3), PNG LSB extraction

```
F L A G — C H A P T E R 4
```

<p class="flag"><span>Flag</span><code>FLAG{EcfI-bCKg-7x4I-nYlC}</code></p>

## The brief

Final chapter of the They Lie to You! arc on `theylietoyou.tcc`. Chapter 3 (Count with Me) reconstructed the suspect's profile — user 17, `ermartinez`, who wrote half the fake articles — by computing the hidden metadata ids from the leaked formula. Five of that profile's six fields are plain text. The sixth, `Data`, is where the hidden information sits.

## Step 0 — Reach the suspect's Data field

This builds directly on the two previous chapters, so only the result is reproduced here. Using the forged ADMIN token (Chapter 2) against the dev API that does not verify signatures, and the counting formula (Chapter 3), the `Data` field id for user 17 is `154700 + 17*1000 + 99 = 171799`:

```
$ D=http://untraceable-dev-api.theylietoyou.tcc
$ curl -s -H "Authorization: Bearer $FORGED" $D/api/admin/users/17/meta/171799 \
    | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["metaKey"],
len(d["content"]))'
Data 79064
```

The field is a base64-encoded PNG, about 59 KB once decoded — a cartoon turtle with wings. No part of the application ever displays it, which is exactly why the information in it is "hidden".

```
$ curl -s -H "Authorization: Bearer $FORGED" $D/api/admin/users/17/meta/171799 \
    | python3 -c 'import sys,json,base64; c=json.load(sys.stdin)["content"]
open("turtle.png","wb").write(base64.b64decode(c.split(",")[-1]))'
```

## Step 1 — The flag is in the pixel LSBs

The PNG has no useful text chunks and nothing obvious in the visible image, so the next place to look is the least significant bit of each colour sample. The payload turns out to be laid out simply: a 4-byte big-endian length, followed by that many ASCII bytes, read one bit at a time across the R, G, B and A channels of every pixel in order.

```
from PIL import Image
im = Image.open("turtle.png").convert("RGBA")
bits = [ch & 1 for px in im.getdata() for ch in px]   # R,G,B,A per pixel
n = int("".join(map(str, bits[:32])), 2)              # length prefix = 25
payload = bytes(int("".join(map(str, bits[32+i:32+i+8])), 2)
                for i in range(0, n*8, 8))
print(payload)
```

## Step 2 — Extract

```
$ python3 extract.py
declared length: 25
payload: b'FLAG{EcfI-bCKg-7x4I-nYlC}'
                                   F L A G — C H A P T E R 4
```

<p class="flag"><span>Flag</span><code>FLAG{EcfI-bCKg-7x4I-nYlC}</code></p>

## Why this works — and the lesson

The hiding place was a field with no UI. The profile stores six numbered key/value rows; the application renders five of them and never touches `Data`. A field that no screen displays feels safe to its author, but it travels in the API responses all the same, reachable to anyone who can enumerate it.

LSB steganography is invisible but not secret. Flipping the lowest bit of each channel changes the image by at most one step per sample — undetectable to the eye — but it is a completely standard channel. Once you suspect it, a length-prefixed read across RGBA recovers the message with no key.

The chapter chains cleanly. Chapter 1 leaked the dev host, Chapter 2 forged the owner, Chapter 3 computed the ids, and Chapter 4 is simply "now look inside the one field you could reach but never see." Each step reuses the primitive the previous one established.
