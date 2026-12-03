## 1. Summary

The capture contains two IRC sessions that flood a channel with repeated chatter. The visible text carries two clearly-labelled fake flags. The real payload is a **covert timing channel**: the message stream is used as a carrier, and Morse code is modulated onto it using two independent properties of the traffic — the **number of carrier messages** between pauses (dot vs. dash) and the **length of each pause** (letter / word separation). Decoding the channel on the `#ctf` stream recovers `T1M1NG_1S_3V3RYTH1NG`.

## Flag

<p class="flag"><span>Flag</span><code>cruXipher{T1M1NG_1S_3V3RYTH1NG}</code></p>

## 2. Reconnaissance

A first pass over the capture shows a small, tidy set of flows:

| Flow | Packets | Role |
|---|---|---|
| 192.168.1.23 \<-> 10.13.37.7:6667 | 6776 | IRC session, nick listener, channel #ctf |
| 192.168.1.42 \<-> 10.13.37.7:6667 | 1574 | IRC session, nick watcher, channel #offtopic |
| 192.168.1.23 -> 8.8.8.8:53 | 226 | DNS lookups (7 domains, random txids) |
| 192.168.1.23 -> 142.250.0.0/16:80 | 240 | 24 short HTTP GETs |

The DNS and HTTP traffic is filler. All 24 HTTP responses are byte-identical (`HTTP/1.1 200 OK … <html>ok</html>`), the DNS transaction IDs are random, and the queried names repeat at random. They exist to pad the capture.

Equally important is what is *not* there. Across the whole IRC stream the header fields that normally hide data are completely constant — `IP.ttl = 64`, `IP.id = 1`, `IP.tos = 0`, `TCP.window = 65160`, `TCP.urgptr = 0`. That rules out the usual header-based covert channels and points at timing.

## 3. The decoys

Following the TCP streams gives readable IRC. Both channels loop a fixed script:

```
#ctf   (to 192.168.1.23)                     x563 cycles
  r00t : anyone got the flag yet?
  n3o  : yeah lol it's right here
  n3o  : cruXipher{n0t_th3_fl4g_lol}      <-- decoy 1
  r00t : wait really??
  n3o  : trust me bro
  bot  : *** spam filter: slow down ***
#offtopic (to 192.168.1.42)                  x259 cycles
  eve     : the flag is in the timing     <-- the hint
  eve     : just kidding... or am I
  mallory : cruXipher{d3c0y_str34m}       <-- decoy 2
```

Both channel topics are set to *"keep your ears open"*. The two bracketed strings are decoys, but the line *"the flag is in the timing"* is a genuine hint, and the challenge name — *Wait For It* — says the same thing.

## 4. Finding the channel

The carrier messages arrive about every 10 ms. Plotting the inter-message gaps shows they are not uniform: a small number of gaps are far longer, and those long gaps fall into tight clusters rather than a smooth spread. That discreteness is the signature of a modulated channel.

Gap histogram, #ctf stream (147 long gaps out of 3379 messages):

| Cluster | Observed values | Count | Meaning |
|---|---|---|---|
| ~0.10 s | 0.09 / 0.10 / 0.11 | 108 | 1 unit - stay inside the letter |
| ~0.30 s | 0.26 - 0.34 | 39 | 3 units - end of letter |
| 2.04 s | 2.04 | 1 | end of transmission (message repeats) |

The 1:3 ratio is exactly Morse spacing. But pauses alone only tell you *where* letters end, not what the letters are. The second half of the encoding is the count of carrier messages in each interval between pauses, which is also bimodal:

| Carrier messages in interval | Observed | Symbol |
|---|---|---|
| ~10 | 9 - 14 | dot |
| ~30 | 27 - 38 | dash |

So each interval between two pauses carries one Morse element, encoded in how many messages it contains, and the pause that terminates it encodes the separator. Two independent quantities, one Morse stream.

**Why the obvious reading fails.** The natural first guess is the opposite mapping: short pause = dot, long pause = dash. That yields about 1.8 elements per letter, which is far below the Morse average of roughly 3, and it decodes to noise (`NEEETENEEETAELEI…`). The element count per letter is a useful sanity check when you are unsure which way round a timing channel is modulated.

## 5. Decoding

Applying the mapping to the `#ctf` stream gives clean Morse:

```
.----  --  .----  -.  --.  ..--.-  .----  ...  ..--.-
  1     M    1     N   G     _      1     S     _
...--  ...-  ...--  .-.  -.--  -  ....  .----  -.  --.
  3     V     3      R    Y    T   H     1     N   G
```

The 2.04 s pause marks the loop point. Reading from it, the transmitted string is `T1M1NG_1S_3V3RYTH1NG`, repeated twice in the capture (the second copy is cut off mid-letter when the capture ends). The leetspeak substitutions I->1 and E->3 and the explicit Morse underscore (`..--.-`) confirm this is flag content rather than prose.

## The decoy stream

The `#offtopic` stream is modulated identically and worth decoding as a cross-check. It uses three pause levels rather than two — about 0.07 s, 0.21 s and 0.47 s, i.e. the full Morse 1 / 3 / 7 unit set including a word gap — and spells:

```
-.  ..  -.-.  .   /   -  .-.  -.--
 N   I   C    E       T   R   Y
```

`NICE TRY`: plain words with real word gaps and no leetspeak, consistent with the fake flag carried in the same channel. The contrast between the two streams is itself the confirmation that the `#ctf` payload is the real one.

## 6. Solver

Full decoder, using scapy. It prints both streams.

```
from scapy.all import rdpcap, IP, TCP, Raw
MORSE = {'.-':'A','-...':'B','-.-.':'C','-..':'D','.':'E','..-.':'F','--.':'G',
 '....':'H','..':'I','.---':'J','-.-':'K','.-..':'L','--':'M','-.':'N','---':'O',
 '.--.':'P','--.-':'Q','.-.':'R','...':'S','-':'T','..-':'U','...-':'V','.--':'W',
 '-..-':'X','-.--':'Y','--..':'Z','-----':'0','.----':'1','..---':'2','...--':'3',
 '....-':'4','.....':'5','-....':'6','--...':'7','---..':'8','----.':'9','..--.-':'_'}
pk = rdpcap('capture.pcap')
def decode(client, count_threshold):
    # timestamps of the PRIVMSG carrier messages sent to this client
    msgs = [float(p.time) for p in pk
            if TCP in p and Raw in p and p[IP].dst == client
            and p[TCP].sport == 6667 and b'PRIVMSG' in p[Raw].load]
    # a 'mark' is any gap clearly longer than the ~10 ms carrier rate
    marks = [(i, msgs[i] - msgs[i-1]) for i in range(1, len(msgs))
             if msgs[i] - msgs[i-1] > 0.04]
    # each interval = (carrier messages since last mark, pause that ends it)
    iv = [(marks[k][0] - marks[k-1][0], marks[k][1]) for k in range(1, len(marks))]
    unit = min(pause for _, pause in iv)      # 1 Morse unit
    letters, cur = [], ''
    for n_msgs, pause in iv:
        cur += '.' if n_msgs < count_threshold else '-'    # element
        if pause > 5.0 * unit:   letters += [cur, '|']; cur = ''   # transmission break
        elif pause > 4.5 * unit: letters += [cur, ' ']; cur = ''   # word gap
        elif pause > 2.0 * unit: letters += [cur];       cur = ''  # letter gap
    if cur:
        letters.append(cur)
    return ''.join(t if t in (' ', '|') else MORSE.get(t, '?')
                   for t in letters if t)
print('#ctf      ->', decode('192.168.1.23', 20))
print('#offtopic ->', decode('192.168.1.42', 15))
```

Output:

```
#ctf      -> 1M1NG_1S_3V3RYTH1NG|T1M1NG_1S_3V3RYTH1NM
#offtopic -> NICE|TRY|NICE|TRY|NICE|TRK
```

The leading fragment and the trailing `M` / `K` are the capture starting and stopping mid-transmission; realigning on the `|` break gives the message.

## 7. Takeaways

- Repetitive, high-volume chatter in a capture is often a carrier, not the content. Deduplicate the payloads first — here 8350 IRC packets reduce to nine distinct lines — and whatever is left to vary is where the data is.
- Check the constant fields early. TTL, IP ID, TOS, window and urgent pointer being fixed across thousands of packets eliminated the header-based channels in one step.
- A timing channel can carry more than one quantity at once. The pauses and the message counts were separate dimensions of the same stream, and the challenge only solves when both are read together.
- Validate a candidate demodulation with a statistic before trusting the output. Average elements per letter distinguished the correct mapping from the inverted one immediately.

## Flag

<p class="flag"><span>Flag</span><code>cruXipher{T1M1NG_1S_3V3RYTH1NG}</code></p>

Morse carries no case, so the recovered plaintext is caseless; the uppercase rendering matches how the leetspeak substitutions were written. If the scoreboard rejects it, the same plaintext in lowercase (`cruXipher{t1m1ng_1s_3v3ryth1ng}`) is the only other form the capture supports.
