- **Category:** Network reconnaissance / tarpit evasion, TCP fingerprinting
- **Entry point:** The bare CIDR `10.100.26.0/24` — no hostname, no port, no DNS record
- **Root cause:** The subnet is covered by LaBrea, a tarpit that answers for every unused address on every port. The behaviour that makes it work is also what gives it away: a fixed, tiny TCP receive window. Every fake endpoint advertises `win 3`, and only the real server advertises `win 64240`.
- **Skills:** Packet capture and BPF filtering, TCP/IP header fingerprinting, tarpit behaviour, DNS enumeration, reading the supplied material

<p class="flag"><span>Flag</span><code>FLAG{O2pS-yj4k-Qd8U-v9ft}</code></p>

## The brief

> “We've received a report about an unregistered web service operating somewhere in the 10.100.26.0/24 network. There is one problem: the subnet has become unusually noisy. Every address and every port seems eager to talk, driving our AI-driven automated scanner completely mad. Your task is to find the web service.”

The hint adds: “Archived documentation for CIDR 10.100.26.0/24 contains a link to this document. Maybe it can help.”

This challenge is built against scanners on purpose. 254 usable addresses times 65 535 ports is about 16.7 million endpoints, and the trap answers almost all of them with a full TCP handshake. A port scanner just reports a wall of “open”, which tells you nothing. So brute force is not only slow here, it is the wrong tool. The task has to be solved at the packet level, not at the port level.

## Step 0 — Getting onto the .tcc network

`.tcc` is an internal TLD and only resolves over the event VPN. Like in the earlier chapters, I raised the tunnel inside a container instead of on the host. There is no OpenVPN client on this machine, and the host already runs an unrelated WireGuard tunnel whose routes clash with the pushed `10.100.0.0/16`. A container keeps that conflict away from the host. For this task it also helps in a second way, because everything later depends on capturing raw packets on `tun0`.

```
MSYS_NO_PATHCONV=1 docker run -d --name tc-vpn --cap-add=NET_ADMIN --device /dev/net/tun \
    -v "./thecatch:/work:ro" alpine:latest sh -c 'sleep infinity'
docker exec tc-vpn apk add --no-cache openvpn curl bind-tools nmap tcpdump python3 poppler-utils
docker exec tc-vpn sh -c 'cd /work && openvpn --config ctfd_ovpn.ovpn --disable-dco \
                            --log /tmp/ovpn.log --daemon'
# the pushed resolver must be the ONLY nameserver, see the closing note
docker exec tc-vpn sh -c 'printf "nameserver 10.99.0.1\noptions timeout:3 attempts:3\n" >
/etc/resolv.conf'
```

The server pushes routes for `10.99.0.0/16` and `10.100.0.0/16`, and gives me an address out of `10.200.0.0/21`. Here it is `10.200.0.41`, which is the local address you will see in every capture below.

## Step 1 — Confirming the trap

The first probes do exactly what the brief describes. `curl` just hangs:

```
$ curl -s -m 8 -o /dev/null -w "%{http_code}\n" http://10.100.26.99/
000        # timed out, nothing received
```

A raw socket shows what really happens, and the difference is the important part. The connection is established, the request is accepted, and then nothing ever comes back.

```
10.100.26.99:80      -> connect=0.33s total=12.3s bytes=0 first=b''
10.100.26.1:80       -> connect-fail ConnectionRefusedError 0.3s
10.100.26.1:7777     -> connect-fail ConnectionRefusedError 0.3s
```

So there are two different behaviours inside the same /24. `.99` finishes the three-way handshake on port 80 and then stalls forever. `.1` refuses cleanly with an RST, on a normal port and on a nonsense port alike. That asymmetry is the first real signal, and it is worth keeping. It turns into the cheap filter in Step 4.

## Step 2 — The hint, and some honest dead ends

The hint talks about “archived documentation for CIDR 10.100.26.0/24”. The obvious reading is that an IPAM or some network-documentation service is sitting on the range, so that is where I started looking. I will list what I tried and what it cost, because the negative result is useful on its own.

```
$ dig +short SOA tcc @10.99.0.1
ns1.tcc. admin.tcc. 2026071201 604800 86400 2419200 604800      # zone exists
$ dig axfr nren.tcc @10.99.0.1          # Transfer failed
$ dig axfr 26.100.10.in-addr.arpa @10.99.0.1   # Transfer failed
$ dig +short -x 10.100.26.1 @10.99.0.1  # no PTR anywhere in the /24
$ dig +short TXT 26.100.10.in-addr.arpa @10.99.0.1   # nothing
```

I also swept `nren.tcc` for about 150 infrastructure names (`ipam`, `netbox`, `phpipam`, `racktables`, `wiki`, `archive`, `docs`, …). It only returned hosts that belong to other challenges. A port-80 sweep of the services subnet `10.99.26.0/24` turned up twelve web servers, and again all of them were other tasks:

```
Host
```

`Title Belongs to`

Department of Hidden Messages another challenge

```
10.99.26.11
```

Quantum Keys TCC Repository Chapter 4

```
10.99.26.13
```

DSRepos — Scientific Datasets Repository another challenge

```
10.99.26.22 / .24
```

TCC NREN HD (osTicket) Chapter 3

```
10.99.26.32
```

The National Research and Education Network News Chapter 1

```
10.99.26.42
```

Welcome to Secure Terminal Server another challenge

```
10.99.26.60
```

None of them documents a CIDR. The conclusion, and the thing that unblocks the challenge, is that the “archived documentation” is not a host on the network at all. It is the file attached to the challenge itself, `its_a_trap.zip`, which holds a single PDF.

```
$ unzip -o its_a_trap.zip
  inflating: its_a_trap.pdf
$ pdftotext -layout its_a_trap.pdf - | head -20
  6th WSEAS International Conference on Information Security and Privacy,
  Tenerife, Spain, December 14-16, 2007
                    CESNET Intrusion Detection System
                              PAVEL VACHEK
                               CESNET CERTS
  ...
  Abstract: This paper describes a simple system for detecting hacker- and
  virus-induced intrusions. Its main component is the LaBrea program
  distributed under GPL licence, running on a PC server under Linux.
```

> The lesson, plainly. The hint points at a document, not a service. The archived CIDR documentation links to this 2007 CESNET paper, and the paper names the exact software that makes the noise: LaBrea. Everything after this point is just reading the paper carefully. I would have saved about twenty minutes of DNS enumeration by opening the attachment first.

## Step 3 — What the paper tells you

The paper describes CESNET's IDS, built around LaBrea, one of the original tarpits, written by Tom Liston in 2001. Two passages decide the challenge.

> “LaBrea pretends that real machines exist on these monitored addresses: it creates virtual servers which accept incoming TCP connections and hold them as long as possible so that they cannot cause harm elsewhere.”

That explains the noise. LaBrea answers ARP for every unassigned address in the range and makes up a server there. And then, the key part:

> “CONNECTION TRAPPING: After the TCP connection has been established successfully (SYN – SYN+ACK – ACK), LaBrea keeps advertising a very small TCP Receive Window. As a result, this connection never terminates by itself while requiring a very small bandwidth.”

That is the answer. The tiny receive window is not a side detail. It is the trick a tarpit uses to hold a scanner still without spending bandwidth. The sender can only put a few bytes on the wire, then it has to wait for a window update that never arrives. And because this window is a fixed, hard-coded, deliberately abnormal value, it makes a perfect fingerprint.

Going back to a capture I took during the very first scan, the signature was already there in plain sight:

```
$ tcpdump -i tun0 -n 'src net 10.100.26.0/24'
IP 10.100.26.21.80 > 10.200.0.41.49742: Flags [S.], seq 2968879802, ack ..., win 3, length 0
IP 10.100.26.28.80 > 10.200.0.41.49742: Flags [S.], seq 1881047493, ack ..., win 3, length 0
IP 10.100.26.24.80 > 10.200.0.41.49742: Flags [S.], seq 4059961866, ack ..., win 3, length 0
IP 10.100.26.26.80 > 10.200.0.41.49742: Flags [S.], seq 3026135769, ack ..., win 3, length 0
   ... 114 packets captured, every single one win 3 ...
```

A window of 3 bytes. No real TCP stack offers that on a SYN+ACK; a stock Linux server opens with 64 240. One more thing: the fake replies carry no TCP options at all, no MSS, no window scaling, no SACK. That is a second, independent tell.

## Step 4 — Two filters that collapse 16.7 million endpoints

Filter A — real hosts send RST

LaBrea only squats addresses that are unused. So a genuine machine behaves normally on a port where nothing is listening: it replies RST. One probe to a single absurd port across the whole /24 separates the two groups, and it costs only 254 packets.

```
$ nmap -Pn -n -T3 -p 64999 10.100.26.0/24 --max-retries 4 -oG /tmp/hp.gnmap
$ grep "64999/closed" /tmp/hp.gnmap | awk '{print $2}'
10.100.26.1
10.100.26.10
10.100.26.66
```

Three real hosts out of 254 addresses. Everything else either answered “open” (the tarpit) or was dropped under LaBrea's bandwidth throttle.

Filter B — the window size, as a BPF expression

Filter A is a handy shortcut, but Filter B is the solid one. It makes no assumption about which hosts are real, and it works straight on the wire. The TCP window field is at offset 14 of the TCP header, so the test is one line of BPF:

```
src net 10.100.26.0/24 and tcp[13] & 0x12 = 0x12 and tcp[14:2] != 3
#   |                        |                      |
#   |                        |                      +-- window is NOT LaBrea's 3
#   |                        +-- SYN+ACK only (flags byte, SYN|ACK = 0x12)
#   +-- replies from the target subnet
```

With that filter on, the scanner can be as loud as it wants. The tarpit answers, however many millions, are dropped in the kernel, and only a real stack survives to be printed.

## Step 5 — Scanning behind the filter

```
#!/bin/sh
tcpdump -i tun0 -n -s 80 -w /tmp/real.pcap \
  "src net 10.100.26.0/24 and tcp[13] & 0x12 = 0x12 and tcp[14:2] != 3" &
TD=$!
sleep 2
nmap -Pn -n -T4 -p 1-65535 10.100.26.1 10.100.26.10 10.100.26.66 --max-retries 1 --open
sleep 3; kill $TD
tcpdump -r /tmp/real.pcap -n
```

A full 65 535-port sweep of three hosts is 196 605 probes, and it yields seven packets:

```
IP 10.100.26.66.22   > 10.200.0.41: Flags [S.], win 64240, options [mss 1315]
IP 10.100.26.10.22   > 10.200.0.41: Flags [S.], win 64240, options [mss 1315]
IP 10.100.26.1.22    > 10.200.0.41: Flags [S.], win 64400, options [mss 1315]
IP 10.100.26.10.5666 > 10.200.0.41: Flags [S.], win 64240, options [mss 1315]
IP 10.100.26.66.5666 > 10.200.0.41: Flags [S.], win 64240, options [mss 1315]
IP 10.100.26.1.5666  > 10.200.0.41: Flags [S.], win 64400, options [mss 1315]
IP 10.100.26.66.2025 > 10.200.0.41: Flags [S.], win 64240, options [mss 1315]   <-- unique
```

Normal windows, and an MSS option, exactly what a real Linux stack produces. Port 22 (SSH) and port 5666 (NRPE monitoring) show up on all three hosts, so they are shared infrastructure and not interesting. Port 2025 on `10.100.26.66` shows up exactly once. That is the unregistered service.

## Step 6 — The flag

```
$ curl -s -i http://10.100.26.66:2025/ | head -8
HTTP/1.0 200 OK
Server: SimpleHTTP/0.6 Python/3.13.5
Date: Tue, 06 Oct 2026 08:07:28 GMT
Content-type: text/html
Content-Length: 3292
Last-Modified: Mon, 31 Aug 2026 15:27:40 GMT
<title>In memoriam — Pavel Vachek</title>
$ curl -s http://10.100.26.66:2025/ | grep -oE 'FLAG\{[^}]+\}'
FLAG{O2pS-yj4k-Qd8U-v9ft}
```

Just a plain `python3 -m http.server` on a non-standard port, which is exactly why it could only be found by telling it apart from the noise, never by guessing.

The page is a memorial to Pavel Vachek († 3 February 2025), the author of the attached paper. He was a CESNET engineer who helped found CESNET-CERTS, the first security team in the Czech Republic, and who lectured on LaBrea and brought it to CESNET. The challenge closes the loop on purpose: the tarpit you have to defeat is the tool he introduced, and the document that teaches you how to defeat it is the paper he wrote.

> “This tarpit for scanners runs on LaBrea — one of the first security tools, which Pavel lectured about and, in effect, brought to CESNET. He remains in our memory, and we carry on his work.”

## Why the intended path works

A tarpit has to be abnormal to function. Holding a connection open cheaply means advertising a near-zero window. The property that makes LaBrea effective is the same property that makes it identifiable. A defence that must behave unlike a real host can always be fingerprinted as not-a- real-host.

Emulation is shallower than the real thing. LaBrea builds just enough TCP to finish a handshake. It does not reproduce the option set, the window behaviour, or the RST-on-closed-port behaviour of a real stack. Any one of those gaps is enough.

The filter belongs below the scanner. The brief says an “AI-driven automated scanner” was driven mad, and that is the joke. The defence targets tools that reason about ports. Move one layer down, to the TCP header, and the whole 16.7-million-endpoint search space collapses to a seven- packet result.

Read the supplied material first. The attachment named the technology outright. Scanning harder would never have produced that. It was handed over at the start.

## Notes for defenders

A tarpit is a reasonable control. It really does slow down mass scanning and cost attackers time. But it should be understood for what it is:

It is obfuscation, not access control. The real service was reachable by anyone the whole time. The tarpit only made it tedious to locate. Nothing here needed an exploit, a credential, or a bypass.

Its fingerprint is constant and public. A fixed `win 3` with no TCP options is documented in the tool's own paper. Any attacker who identifies the product, from a banner, a paper, or one packet capture, filters it out in a single BPF expression.

Leaving the real host inside the tarpitted range is what made it findable. It was the only address in the /24 that behaved like a real machine, so the noise around it worked as a spotlight instead of cover.

A non-standard port is not a security measure. Port 2025 took no longer to find than port 80 once I had the discriminator.

## Full reproduction

```
# 1. tunnel, inside a container, DNS pinned to the pushed resolver
MSYS_NO_PATHCONV=1 docker run -d --name tc-vpn --cap-add=NET_ADMIN --device /dev/net/tun \
    -v "./thecatch:/work:ro" alpine:latest sh -c 'sleep infinity'
docker exec tc-vpn apk add --no-cache openvpn curl bind-tools nmap tcpdump
docker exec tc-vpn sh -c 'cd /work && openvpn --config ctfd_ovpn.ovpn --disable-dco \
                            --log /tmp/ovpn.log --daemon'
docker exec tc-vpn sh -c 'printf "nameserver 10.99.0.1\n" > /etc/resolv.conf'
# 2. the attachment names the technology: LaBrea -> "very small TCP Receive Window"
unzip -o its_a_trap.zip && pdftotext -layout its_a_trap.pdf - | grep -i -A3 'Receive Window'
# 3. shortlist real hosts: only they RST a closed port
docker exec tc-vpn nmap -Pn -n -T3 -p 64999 10.100.26.0/24 --max-retries 4 -oG /tmp/hp.gnmap
docker exec tc-vpn sh -c 'grep "64999/closed" /tmp/hp.gnmap | awk "{print \$2}"'
# 10.100.26.1  10.100.26.10  10.100.26.66
# 4. scan behind the window-size filter; only a real stack survives
docker exec tc-vpn sh -c 'tcpdump -i tun0 -n -s 80 -w /tmp/real.pcap \
   "src net 10.100.26.0/24 and tcp[13] & 0x12 = 0x12 and tcp[14:2] != 3" & \
   sleep 2; nmap -Pn -n -T4 -p 1-65535 10.100.26.1 10.100.26.10 10.100.26.66 \
       --max-retries 1 --open >/dev/null 2>&1; \
   sleep 3; pkill tcpdump; tcpdump -r /tmp/real.pcap -n'
# ... 10.100.26.66.2025 > ... win 64240 ...
# 5. flag
docker exec tc-vpn sh -c "curl -s http://10.100.26.66:2025/ | grep -oE 'FLAG\{[^}]+\}'"
# FLAG{O2pS-yj4k-Qd8U-v9ft}
```

> Pitfall — nmap's --host-timeout. LaBrea throttles its own replies, so a `-p-` scan inside this subnet runs much slower than usual. An early attempt with `--host-timeout 150s` returned “3 hosts up” and no ports at all. That was the scan being cut off before it finished, not nothing listening. The passive capture avoids this, because the filter records the SYN+ACK the moment it arrives, whether or not nmap lives long enough to report it. Pitfall — DNS. Alpine's musl resolver queries every nameserver in `/etc/resolv.conf` in parallel and takes whichever answers first. So leaving a public resolver next to `10.99.0.1` makes `.tcc` lookups fail now and then. The pushed resolver must be the only entry. Pitfall — Windows / Git Bash. MSYS rewrites arguments that look like Unix paths, so `--device /dev/net/tun` and container-side paths in `docker cp` / `docker exec` get mangled into Windows paths and the command fails. Prefix with `MSYS_NO_PATHCONV=1`, or write the path as `//dev/net/tun`.
