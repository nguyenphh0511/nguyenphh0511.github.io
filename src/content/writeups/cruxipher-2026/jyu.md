## Challenge

*"just a pcap file patented in 1936"* — attachment: **secret.pcap** (26 KB).

## TL;DR

The capture is a plaintext TCP session on the loopback interface carrying an interactive **vim** session in which someone types the flag into `flag.txt`. Recovering the client keystrokes and replaying the editor commands gives a string of gibberish; the hint *"patented in 1936"* points at the **Dvorak** keyboard layout (US patent granted to August Dvorak in 1936). Mapping the recovered text from Dvorak back to QWERTY yields the flag.

The challenge title is the same joke: typing `JYU` on a Dvorak keyboard produces `CTF`.

## 1. First look at the capture

```
$ file secret.pcap
secret.pcap: pcap capture file, microsecond ts (little-endian)
  - version 2.4 (No link-layer encapsulation, capture length 262144)
```

Link type 0 (NULL / loopback) with a 4-byte address-family header, 308 packets, a single TCP conversation `127.0.0.1:56243 <-> 127.0.0.1:9999`. Because the link layer is BSD loopback rather than Ethernet, a small hand-rolled parser is the quickest way in (Wireshark / `tshark` also works, but was not installed on the solve box):

```
import struct
d = open('secret.pcap','rb').read()
off = 24                                   # global pcap header
while off < len(d):
    ts, tu, cl, ol = struct.unpack('<IIII', d[off:off+16]); off += 16
    pkt = d[off:off+cl]; off += cl
    ip  = pkt[4:]                          # skip NULL family word
    tcp = ip[(ip[0] & 0xf) * 4:]           # skip IP header
    sport, dport = struct.unpack('>HH', tcp[0:4])
    payload = tcp[(tcp[12] >> 4) * 4:]
```

## 2. Identifying the protocol

The server→client direction is full of terminal control sequences:

```
9999 -> 56243  b'\x1b[?1049h\x1b[>4;2m\x1b[?1h\x1b=\x1b[?2004h...'
9999 -> 56243  b'\x1b[H\x1b[2J\x1b[?25l\x1b[24;1H"flag.txt" [New]'
9999 -> 56243  b'\x1b[?25l\x1b[m\x1b[24;1H\x1b[1m-- INSERT --\x1b[m...'
```

`\x1b[?1049h` is the alternate-screen switch, and the status line shows `"flag.txt" [New]` followed by `-- INSERT --`. This is an unencrypted terminal relay (the sort of thing a raw `nc` or telnet-like service gives you) with a live **vim** session on the other end. The interesting data is therefore the **client**→**server** direction: the raw keystrokes.

## 3. Extracting the keystrokes

Filtering on `sport != 9999` and dropping the terminal capability replies (DCS/CSI answerbacks that start with `\x1b`, e.g. `\x1bP1+r436F=323536\x1b\\`) leaves one byte per packet — one keypress per packet, timestamps roughly half a second apart:

```
i j p g Q c l d . p ? k 1 m { b . y , p r t  <ESC>
b c w 0 p t { j m f o y . p  <DEL x7>  j 4 l y g p 3 +  <ESC>
: w q <CR>
```

Raw byte string:

```
b'ijpgQcld.p?k1m{b.y,prt\x1bbcw0pt{jmfoy.p\x7f\x7f\x7f\x7f\x7f\x7f\x7fj4lygp3+\x1b:wq\r'
```

## 4. Replaying the vim session

The keystrokes cannot simply be concatenated — there is an `ESC` in the middle, so part of the stream is normal-mode commands. Replaying it the way vim would:

| Keys | Mode | Effect on the buffer |
|---|---|---|
| `i` | normal | enter insert mode |
| `jpgQcld.p?k1m{b.y,prt` | insert | buffer = jpgQcld.p?k1m{b.y,prt |
| `ESC` | insert | back to normal, cursor on final "t" |
| `b` | normal | jump to start of the current word ("prt") |
| `cw` | normal | change word: deletes "prt", enters insert |
| `0pt{jmfoy.p` | insert | buffer = jpgQcld.p?k1m{b.y,0pt{jmfoy.p |
| `7 x BACKSPACE` | insert | deletes "jmfoy.p" (a deliberate red herring) |
| `j4lygp3+` | insert | buffer = jpgQcld.p?k1m{b.y,0pt{j4lygp3+ |
| `ESC :wq CR` | normal | write and quit |

Two traps are built into this step: the `b cw` pair silently rewrites the last word, and the seven backspaces remove text that was typed *after* it. Naively concatenating every printable byte produces a wrong, longer string.

Final file contents:

```
jpgQcld.p?k1m{b.y,0pt{j4lygp3+
```

## 5. "Patented in 1936" — the Dvorak layout

Thirty characters, flag-shaped punctuation in the right places (`?` at position 10, `+` at the end), but not readable. The description is the hint: August Dvorak was granted the US patent for the **Dvorak Simplified Keyboard** in **1936**. The victim had the Dvorak layout active, so each physical key they pressed was transmitted as the Dvorak character; converting Dvorak characters back to the QWERTY letters printed on the same keys recovers the intended text.

The title confirms the direction: `J`→`C, Y`→`T, U`→`F`, i.e. `JYU` → `CTF`.

```
q   = "`1234567890-=qwertyuiop[]\\asdfghjkl;'zxcvbnm,./"
dv  = "`1234567890[]',.pyfgcrl/=\\aoeuidhtns-;qjkxbmwvz"
qs  = '~!@#$%^&*()_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?'
dvs = '~!@#$%^&*(){}"<>PYFGCRL?+|AOEUIDHTNS_:QJKXBMWVZ'
m = dict(zip(dv, q)); m.update(zip(dvs, qs))
text = 'jpgQcld.p?k1m{b.y,0pt{j4lygp3+'
print(''.join(m.get(c, c) for c in text))
```

The shifted row matters here: on a Dvorak keyboard `?` sits on the QWERTY `[` key (shift) and maps back to `{`, while `{` sits on the QWERTY `-` key and maps back to `_`. Mixing up those two (or mapping shifted `,` / `.` as if they were `<` / `>` positions) is what turns a clean flag into near-miss garbage.

## Flag

`cruXipher{v1m_netw0rk_c4ptur3}`

## Appendix — full solve script

```
import struct
d = open('secret.pcap', 'rb').read()
off, keys = 24, b''
while off < len(d):
    ts, tu, cl, ol = struct.unpack('<IIII', d[off:off+16]); off += 16
    pkt = d[off:off+cl]; off += cl
    ip  = pkt[4:]
    tcp = ip[(ip[0] & 0xf) * 4:]
    sport, dport = struct.unpack('>HH', tcp[0:4])
    pl = tcp[(tcp[12] >> 4) * 4:]
    if pl and sport != 9999 and len(pl) <= 3:   # drop terminal answerbacks
        keys += pl
s = keys.decode('latin1')
s = s[s.index('i') + 1 : s.index(':wq')]        # between the "i" and ":wq"
buf = list(s[:s.index('\x1b')])                 # first insert run
buf = buf[:-3]                                  # "b" then "cw" kills "prt"
for c in '0pt{jmfoy.p':
    buf.append(c)
for _ in range(7):                              # seven backspaces
    buf.pop()
buf += list('j4lygp3+')
text = ''.join(buf)
q   = "`1234567890-=qwertyuiop[]\\asdfghjkl;'zxcvbnm,./"
dv  = "`1234567890[]',.pyfgcrl/=\\aoeuidhtns-;qjkxbmwvz"
qs  = '~!@#$%^&*()_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?'
dvs = '~!@#$%^&*(){}"<>PYFGCRL?+|AOEUIDHTNS_:QJKXBMWVZ'
m = dict(zip(dv, q)); m.update(zip(dvs, qs))
print('file :', text)
print('FLAG :', ''.join(m.get(c, c) for c in text))
# file : jpgQcld.p?k1m{b.y,0pt{j4lygp3+
# FLAG : cruXipher{v1m_netw0rk_c4ptur3}
```

## Takeaways

- Unusual pcap link types (NULL/loopback, raw IP, USB) break naive extraction — check `file` output before trusting a parser.
- When a capture contains an interactive terminal, the client→server direction is the keylog; terminal capability negotiation (DCS `+q` / `+r`) is noise to filter out.
- Keystroke recovery is not concatenation — editor commands and backspaces must be replayed.
- A year in a challenge description is usually a patent, standard or publication date. 1936 = Dvorak.
