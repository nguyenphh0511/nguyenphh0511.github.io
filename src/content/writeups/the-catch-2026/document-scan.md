- **Category:** Network forensics, protocol reconstruction, QR decode
- **Entry point:** A packet capture of a network scanner's traffic
- **Root cause:** The scanner sends the page as a raw 8-bit grayscale raster over the Canon BJNP/MFNP protocol on TCP port 8610. Stripping the 16-byte packet headers and rebuilding the raster at the right width gives back the full page, and the flag is a QR code printed on it.
- **Skills:** tshark stream analysis, BJNP/MFNP packet parsing, raw raster reconstruction, QR decoding

<p class="flag"><span>Flag</span><code>FLAG{GOTO-NREN-BALL-BABY}</code></p>

## The brief

An important document was scanned at NREN headquarters and immediately shredded. The digital copy then disappeared, and nothing is left on the file servers. The only trace is a network capture of the scanner's traffic at the time of the incident. The task is to reconstruct the missing document from the PCAP. The challenge also ships a reference scan — a known reference document plus its own capture — "in case the scanner settings were the same". That reference is the calibration key.

## Step 1 — Find the scan transfer in the capture

The capture is large (about 37 MB). The protocol hierarchy shows almost all of it is a single raw TCP stream — not HTTP, not anything tshark decodes by name. The conversation list points straight at it:

```
$ tshark -r document_scan.pcapng -q -z conv,tcp
10.10.255.11:53769 <-> 10.10.1.9:8610   41163 frames   37 MB   <-- the scan
# everything else is background noise (TLS to Google, an ESET update, ...)
```

So `10.10.1.9` is the scanner and `10.10.255.11` is the host receiving the scan, over TCP port 8610. Dumping the scanner-to-host payload shows the magic bytes `4d 46 4e 50` = MFNP, the Canon "Multi-Function Network Protocol" (the BJNP family). The reference capture uses the exact same structure, which is what makes it useful.

## Step 2 — Parse the BJNP/MFNP framing

Each packet is a fixed 16-byte header followed by a payload whose length is the last 4 bytes of the header (big-endian):

```
offset 0   : "MFNP"            (4 bytes magic)
offset 4   : dev_type          (0x82)
offset 5   : cmd               (0x20 = data block, 0x21 = control)
offset 6-7 : zero
offset 8-9 : sequence number   (increments per packet)
offset 10-11: session id
offset 12-15: payload length    (big-endian uint32)
offset 16  : payload ...
```

Walking the stream and concatenating only the `cmd == 0x20` payloads yields one continuous blob — the raw scan raster:

```
def raster(stream):
    off, out = 0, bytearray()
    while off + 16 <= len(stream):
        if stream[off:off+4] != b"MFNP": off += 1; continue
        cmd  = stream[off+5]
        plen = int.from_bytes(stream[off+12:off+16], "big")
        if cmd == 0x20: out += stream[off+16:off+16+plen]
        off += 16 + plen
    return bytes(out)
```

## Step 3 — Rebuild the image, calibrated against the reference

The concatenated raster is about 34.8 MB. The provided `reference_scan.png` is `4960 x 7015` pixels (A4 at 600 DPI), and `4960 x 7015 = 34,794,400` — essentially one byte per pixel. So the scan is an 8- bit grayscale raster at that resolution. Reconstructing the reference raster at width 4960 and comparing to the known `reference_scan.png` confirms the format and the byte offset before I ever touch the document:

```
from PIL import Image
im = Image.frombytes("L", (4960, 7015), raster(document_stream)[:4960*7015])
im.save("document_recon.png")
               The reconstructed page: an invitation to the "NREN-TCC Annual Ball", with a QR code.
```

![](/blog/img/the-catch-2026/document-scan-1.png)

The page rebuilds cleanly — an invitation to the NREN-TCC Annual Ball, signed by "Ivanhoe Turtleboy, Ball Coordinator". In the lower-middle of the page there is a QR code.

## Step 4 — Decode the QR code

Cropping the QR region from the full-resolution reconstruction and decoding it gives the flag directly:

![](/blog/img/the-catch-2026/document-scan-2.png)

```
$ python3 -c 'import cv2; img=cv2.imread("qr.png")
d=cv2.QRCodeDetector(); print(d.detectAndDecode(img)[0])'
FLAG{GOTO-NREN-BALL-BABY}
```

<p class="flag"><span>Flag</span><code>FLAG{GOTO-NREN-BALL-BABY}</code></p>

## Why this works — and the lesson

A scanner on the network is a document in transit. The page was shredded and the file deleted, but the bytes had already crossed the wire in the clear. Anyone capturing the scanner's traffic captured the document with it.

Unencrypted appliance protocols give up their payload directly. BJNP/MFNP here carries the raster with no compression and no encryption. Once you recognise the magic bytes and the 16- byte framing, reassembly is just "strip headers, concatenate data blocks".

The reference capture is the calibration key. Guessing the width and pixel format of a raw raster is the only hard part, and the challenge hands you a known image plus its capture precisely so you can lock those parameters down before working on the real one.
