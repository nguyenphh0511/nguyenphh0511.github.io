- **Category:** VPN connectivity, IPv4 / IPv6 readiness
- **Entry point:** `http://yesterday.nren.tcc` (IPv4) and `http://tomorrow.nren.tcc` (IPv6)
- **Root cause:** Not a vulnerability. The task only checks that the player can reach the `.tcc` network over both IPv4 and IPv6. Each test page prints one half of the flag.
- **Skills:** OpenVPN setup, pushed-resolver DNS, basic HTTP

<p class="flag"><span>Flag</span><code>FLAG{7JTu-5A8s-bPlH-f4rD}</code></p>

## The brief

The task says plainly: nobody can work securely without a VPN. Install and configure OpenVPN, activate the tunnel, visit the two testing pages, and collect the code that proves the connection is IPv4 and IPv6 ready. The IPv4 page is `http://yesterday.nren.tcc` and the IPv6 page is `http://tomorrow.nren.tcc`.

So this is the warm-up. There is no exploit here. The only real work is getting onto the `.tcc` network cleanly, which is the same plumbing that every later challenge depends on.

## Step 0 — Getting onto the .tcc network

`.tcc` is an internal TLD and resolves only over the event VPN. On this host there is no OpenVPN client and no admin rights to install the TAP/TUN driver, so I raised the tunnel inside a container instead. That also keeps the pushed routes away from an unrelated VPN already running on the host.

```
MSYS_NO_PATHCONV=1 docker run -d --name tc-vpn --cap-add=NET_ADMIN --device /dev/net/tun \
    -v "~/Downloads:/work:ro" alpine:latest sh -c 'sleep infinity'
docker exec tc-vpn apk add --no-cache openvpn curl bind-tools
docker exec tc-vpn sh -c 'cd /work && openvpn --config ctfd_ovpn.ovpn --disable-dco \
    --log /tmp/ovpn.log --daemon'
# the pushed resolver must be the only nameserver
docker exec tc-vpn sh -c 'echo nameserver 10.99.0.1 > /etc/resolv.conf'
```

The server pushes routes for `10.99.0.0/16` and `10.100.0.0/16`, hands out an IPv4 address in `10.200.0.0/21` and an IPv6 address in `2001:db8:ffff::/64`. Both are needed, because the two test pages are reached over the two different families.

## Step 1 — The IPv4 half

`yesterday.nren.tcc` is the IPv4 test. Fetching it returns the first part of the code:

```
$ curl -s http://yesterday.nren.tcc/ | sed 's/<[^>]*>//g'
IPv4 VPN Test
Your VPN is IPv4 ready, first part of code is FLAG{7JTu-5A8s.
```

So the first half is `FLAG{7JTu-5A8s`.

## Step 2 — The IPv6 half

`tomorrow.nren.tcc` is the IPv6 test. The tunnel already carries IPv6, so the same `curl` works and returns the second part:

```
$ curl -s http://tomorrow.nren.tcc/ | sed 's/<[^>]*>//g'
IPv6 VPN Test
Your VPN is IPv6 ready, second part of code is -bPlH-f4rD}.
```

The second half is `-bPlH-f4rD}`.

## Step 3 — Join the two halves

Concatenating the two parts gives the full flag:

```
FLAG{7JTu-5A8s  +  -bPlH-f4rD}   =   FLAG{7JTu-5A8s-bPlH-f4rD}
```

<p class="flag"><span>Flag</span><code>FLAG{7JTu-5A8s-bPlH-f4rD}</code></p>

## Why this works — and the point of it

This challenge is a readiness check, not an attack. The lesson it teaches is still worth stating: reaching the IPv6 page proves the tunnel is dual-stack. A VPN that only carried IPv4 would silently fail every IPv6-only service later in the game. Forcing the player to prove both families up front saves a lot of confusing dead ends later.

> Pitfall — DNS. Alpine's musl resolver queries every nameserver in `/etc/resolv.conf` in parallel and takes whichever answers first. Leaving a public resolver next to the pushed `10.99.0.1` makes `.tcc` lookups fail now and then, so the pushed resolver must be the only entry.
