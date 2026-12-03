- **Category:** Web / mail-service callback
- Entry point

`http://crms.nren.tcc/`

- **Root cause:** The "Cat Reverse Mail Service" does not show the flag on the page. It delivers it by SMTP to the address assigned to the player's own VPN tunnel. You only have to listen on that address and press the button.
- **Skills:** Reading an error message, running a minimal SMTP listener on the VPN address

<p class="flag"><span>Flag</span><code>FLAG{eEA9-WUne-CloQ-Ofaz}</code></p>

## The brief

CRMS is the "Cat Reverse Mail Service", run by Tiger the cat from the Department of Feline Research. The page says Tiger has prepared a happy e-mail "with a nice surprise inside", and offers a single button: "I like you too. Send me the e-mail." Access the service at `http://crms.nren.tcc/`.

## Step 1 — Press the button and read the failure

The page is a Flask app on gunicorn. The only action is a `POST /send`. Pressing it the first time fails in a very informative way:

```
$ curl -s -X POST -c jar http://crms.nren.tcc/send
$ curl -s -b jar http://crms.nren.tcc/ | sed 's/<[^>]*>//g'
...
Tiger cat could not deliver the message
Something went wrong!
IP address: 2001:db8:ffff::12   Port: TCP/2525   Error: [Errno 111] Connection refused
```

This is the whole challenge in one line. The service does not print the flag. It tries to deliver it by SMTP, and the destination it chose — `2001:db8:ffff::12`, port 2525 — is the IPv6 address that the event VPN assigned to my own tunnel. The delivery was refused only because nothing was listening there yet.

```
$ ip -6 addr show tun0 | grep inet6
inet6 2001:db8:ffff::12/64 scope global
```

So "reverse mail service" is literal: the server connects back to the player and sends them the mail. I just have to be ready to receive it.

## Step 2 — Listen on the VPN address, port 2525

A real SMTP server answers at each stage of the conversation (greeting, `MAIL FROM`, `RCPT TO`, `DATA`), otherwise the client never sends the message body. A tiny SMTP responder is enough:

```
import socket
s=socket.socket(socket.AF_INET6,socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
s.bind(("::",2525)); s.listen(1)
conn,_=s.accept(); conn.sendall(b"220 catcher\r\n"); buf=b""
while True:
    d=conn.recv(4096)
    if not d: break
    buf+=d; u=d.strip().upper()
    if u[:4] in (b"EHLO",b"HELO"): conn.sendall(b"250 OK\r\n")
    elif u[:4] in (b"MAIL",b"RCPT"): conn.sendall(b"250 OK\r\n")
    elif u[:4]==b"DATA": conn.sendall(b"354 go\r\n")
    elif u[:4]==b"QUIT": conn.sendall(b"221 bye\r\n"); break
    elif d.endswith(b"\r\n.\r\n"): conn.sendall(b"250 queued\r\n")
print(buf.decode())
```

## Step 3 — Catch the mail

With the listener up, pressing the button again makes the delivery succeed, and the full message arrives — flag included:

```
CONN from 2001:db8:7cc::26:12
MAIL FROM:<tigercat@dfr.nren.tcc>
RCPT TO:<player>
Subject: Message from Tiger (not a tiger)
Hello hooman,
I'm sending you a secret code, to make you happy.
FLAG{eEA9-WUne-CloQ-Ofaz}
Do not share it with dogs!
Tiger the Cat — Department of Feline Research, NREN-TCC
```

<p class="flag"><span>Flag</span><code>FLAG{eEA9-WUne-CloQ-Ofaz}</code></p>

## Why this works — and the lesson

The flag was never in the HTML, so no amount of grepping the page would find it. The error message is the whole hint: it names the exact address and port the server will connect back to, and that address belongs to the player. The service effectively asks you to run a one-connection mail server on your own VPN endpoint.

The defensive reading: a service that dials back to a client-supplied (or client-derived) address is an outbound-SSRF pattern. Here it is benign and intended, but the same shape — "we will connect to you and hand over data" — is exactly how a real service can be turned into a data-exfiltration channel if the callback target is ever attacker-influenced.
