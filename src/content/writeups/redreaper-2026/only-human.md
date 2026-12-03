<p class="flag"><span>Flag</span><code>RxR{s33_w1th_y0ur_3y3s}</code></p>

## Challenge

The challenge provides a single artifact, **transmission.wav**, with the hint *"sorry i cant see!"* and the format **RxR{...}**. The task framing ("ONLY HUMAN??!") and the DFIR category point toward analysing the file rather than simply reading it.

## 1. Reconnaissance

The file is a standard RIFF/WAVE container: PCM, 44.1 kHz, mono, 16-bit, ~7.0 seconds. Inspecting the header reveals a **LIST / INFO / ICMT** comment chunk containing text:

```
$ xxd transmission.wav | head
RIFF....WAVEfmt ........ (PCM 44100 Hz, 16-bit, mono)
LIST..INFOICMT=..ICMT
  trap: RxR{str1ngs_w0nt_s4v3_y0u}
  -- listen, do not grep
```

This string is a **decoy**. The embedded note literally says *"listen, do not grep"* and labels itself **trap:** — it rewards anyone who blindly runs `strings` and submits the first flag-shaped match. The real flag is in the audio itself.

## 2. The Insight

The hint *"sorry i cant see!"* is the key. A flag that cannot be *seen* but can be *heard* — combined with "listen, do not grep" — is the classic signature of data hidden in a **spectrogram**: text painted into the frequency domain of the signal. The waveform sounds like shaped noise, but plotting frequency against time renders the characters visually.

## 3. Solution

Decode the WAV manually (SciPy's reader chokes on the non-standard chunk ordering), then compute a Short-Time Fourier Transform and render it as an image:

```
import struct, numpy as np
from scipy import signal
from PIL import Image
raw = open('transmission.wav','rb').read()
pos = 12                      # walk RIFF chunks manually
while pos + 8 <= len(raw):
    cid = raw[pos:pos+4]
    sz  = struct.unpack('<I', raw[pos+4:pos+8])[0]
    if cid == b'data':
        data = np.frombuffer(raw[pos+8:pos+8+sz], '<i2').astype(float)
    pos += 8 + sz
f, t, Sxx = signal.spectrogram(data, 44100,
                               nperseg=2048, noverlap=2048-128)
S = 10*np.log10(Sxx + 1e-12)      # dB scale
S -= S.min(); S /= S.max()
img = np.flipud((S*255).astype(np.uint8))
Image.fromarray(img).save('spectrogram.png')
```

The flag appears as bright text drawn in the ~2–5 kHz band. Any spectrogram viewer (Audacity, Sonic Visualiser, `spek`) shows the same thing.

![](/blog/img/redreaper-2026/only-human-1.png)

Spectrogram of transmission.wav (lower-frequency band, contrast-enhanced). The flag is written in the audio.

## 4. Flag

`RxR{s33_w1th_y0ur_3y3s}` — "see with your eyes", a nod to decoding audio by looking at it.

## Key Takeaways

- **Trust the hint.** "sorry i cant see!" and "listen, do not grep" both steer you to the spectrogram.
- **Beware planted decoys.** The ICMT metadata flag (`str1ngs_w0nt_s4v3_y0u`) is a trap for lazy string-dumping.
- **Audio carries two channels of data** — the samples you hear and the frequency picture you can see. Always check both.

ONLY HUMAN??! — DFIR 100 — solved via spectrogram analysis.
