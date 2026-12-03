- **Category:** Forensics / keyboard-layout decoding
- **Entry point:** A text file of garbled characters, downloaded from the challenge
- **Root cause:** Dr. Dvorak is a Dvorak-layout typist, but the workstation was set to standard QWERTY. He typed by muscle memory, so every physical key produced the QWERTY character instead of the intended Dvorak one. Mapping QWERTY back to Dvorak recovers the text.
- **Skills:** Recognising a keyboard-layout transposition, building a character map

<p class="flag"><span>Flag</span><code>FLAG{BCjM-6SpO-HVpI-N13B}</code></p>

## The brief

Dr. Simon Dvorak, a self-proclaimed "Home Row Evangelist", visited a shared workstation, typed an important document at great speed without looking at the keyboard, saved it and left. The result is complete nonsense. The task is to recover the correct document.

Two hints matter. The workstation used the standard QWERTY layout, and Dr. Dvorak produced the document while enthusiasts chanted "One layout! One home row! Dvorak Simplified!". So the man thinks in Dvorak, the machine thinks in QWERTY.

## Step 1 — Read the garbled file

The download is a single text file. The start of it looks like this:

```
$ head -2 dr_dvoraks_document.txt
Hdao isppdaufd;w ;frrsokdo;w alh kjs;d ,js aod ;kgpp f;glu X<DOKTw
Gk g; a uodak jslso ks ndismd kjd ld, Issohglakso sy kjd Lakgslap X<DOKT ...
```

It is not random. The word shapes and punctuation are preserved, which is the signature of a substitution, not encryption. And the title hint tells you exactly which substitution: a keyboard-layout swap between QWERTY and Dvorak.

## Step 2 — Understand the transposition

Dr. Dvorak's fingers press the physical keys that, on a Dvorak keyboard, would type his intended letters. But the machine is set to QWERTY, so each physical key emits the QWERTY character at that position. To undo it, I take each character in the file, find which physical key makes it on QWERTY, and read the character that the same key makes on Dvorak. In short, the recovery map is QWERTY → Dvorak.

A quick sanity check by hand: on QWERTY, the key for `h` sits where Dvorak's `d` is, `d` where Dvorak's `e` is, `a` stays `a`, and `o` maps to `r`. So the file's first word `Hdao` decodes to `Dear`. That confirms the mapping before writing any code.

## Step 3 — Apply the map

I build the full QWERTY→Dvorak table, including the shifted (capital and symbol) row, and translate the whole file:

```
q = "`qwertyuiop[]asdfghjkl;'zxcvbnm,./1234567890-="
d = "`',.pyfgcrl/=aoeuidhtns-;qjkxbmwvz1234567890[]"
# plus the shifted row:  ~QWERTYUIOP{}ASDFGHJKL:"ZXCVBNM<>?  ->  ~"<>PYFGCRL?
+AOEUIDHTNS_:QJKXBMWV?
m = {a:b for a,b in zip(q,d)} | {A:B for A,B in zip(shift_q, shift_d)}
print("".join(m.get(c,c) for c in open("dr_dvoraks_document.txt").read()))
```

## Step 4 — The recovered document

The nonsense turns into a clean letter, and the flag is written into it in plain words:

```
Dear colleagues, supporters, and those who are still using QWERTY,
It is a great honor to become the new Coordinator of the National QWERTY
Transition Initiative.
...
To our new supporters, I say: the journey will be challenging. Friends may
question your choices. Family members may refuse to switch layouts. Stay
strong, think about FLAG{BCjM-6SpO-HVpI-N13B}. Every great change begins
with a remapping file.
Thank you, and please collect your mandatory Dvorak transition manuals on
your way out.
```

<p class="flag"><span>Flag</span><code>FLAG{BCjM-6SpO-HVpI-N13B}</code></p>

## Why this works — and the lesson

A keyboard-layout swap is a pure substitution cipher with a fixed, public key. There is nothing to brute- force. The moment you recognise the signature — real words, real punctuation, but every letter shifted in a consistent way, plus a hint that screams "Dvorak" — the solution is just building the right character table. The only trap is the direction of the map: because the typist is the Dvorak user and the machine is QWERTY, you translate from QWERTY to Dvorak, not the other way round. Getting the direction backwards produces a second layer of garbage.
