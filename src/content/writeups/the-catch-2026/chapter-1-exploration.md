- **Category:** Web / API reconnaissance, information disclosure
- Entry point

`http://theylietoyou.tcc/story-line`

- **Root cause:** A flag was written into a Javadoc comment on a DTO, and springdoc rendered it into the publicly reachable OpenAPI document.
- **Skills:** JS bundle analysis, framework fingerprinting, OpenAPI enumeration

<p class="flag"><span>Flag</span><code>FLAG{McUs-Wrjs-8MbE-SiIt}</code></p>

## The brief

An unknown actor runs a disinformation site at `theylietoyou.tcc`, publishing made-up stories to discredit the national research and education network. Law enforcement has been notified and wants as much information about the operation as possible. The stated starting point is `http://theylietoyou.tcc/story-line`.

The chapter is called Exploration, and that is exactly what it rewards. Nothing here needs an exploit. The whole path is just enumerating what the target already serves to anonymous visitors.

## Step 0 — Getting onto the .tcc network

`.tcc` is an internal TLD and only resolves over the event VPN, so the first problem is connectivity, not the challenge itself. The participant config (`ctfd_ovpn.ovpn`) is an OpenVPN profile pointing at `vpn.thecatch.cz:1194/udp`.

This host has no OpenVPN client and no admin rights to install the TAP driver, so I raised the tunnel inside a container instead. There is a second benefit worth mentioning: the server pushes a route for `10.100.0.0/16`, which clashes with another VPN already active on the host. Keeping the tunnel in a container isolates that routing conflict completely.

```
docker run -d --name tcc --cap-add=NET_ADMIN --device /dev/net/tun \
    --dns 1.1.1.1 alpine:latest sleep infinity
docker cp ctfd_ovpn.ovpn tcc:/work/ctfd_ovpn.ovpn
docker exec tcc sh -c 'apk add --no-cache openvpn curl bind-tools grep jq'
docker exec tcc sh -c 'openvpn --config /work/ctfd_ovpn.ovpn --daemon \
                         --log /tmp/vpn.log'
```

OpenVPN does not rewrite `/etc/resolv.conf` on its own without an up-script, so the pushed resolver has to be applied by hand. Otherwise `.tcc` still will not resolve even though the tunnel is up:

```
# PUSH_REPLY: route 10.99.0.0/16, route 10.100.0.0/16, dhcp-option DNS 10.99.0.1
grep -oE 'dhcp-option DNS [0-9.]+' /tmp/vpn.log | awk '{print $3}' \
  | sed 's/^/nameserver /' > /etc/resolv.conf
$ getent hosts theylietoyou.tcc
10.99.26.42
```

## Step 1 — The entry point is an empty shell

Fetching the advertised page returns 495 bytes of nothing: a Vite-built single-page application whose body is an empty `<div id="root">`. There is no content in the HTML at all. Every story on the site is rendered client-side.

```
$ curl -s http://theylietoyou.tcc/story-line
<!DOCTYPE html>
<html lang="en">
  <head>
    <title>The National Research and Education Network News</title>
    <script type="module" crossorigin src="/assets/index-ubZeohZh.js"></script>
    <link rel="stylesheet" crossorigin href="/assets/index-Bq9I7IVK.css">
  </head>
  <body><div id="root"></div></body>
</html>
```

One detail worth noting before wasting time on it: this host serves the SPA as a fallback for every unknown path. `/robots.txt`, `/sitemap.xml` and `/.git/HEAD` all answer 200 with the same 495 bytes. Those are not findings. Judge by response size, not by status code.

## Step 2 — Read the JavaScript bundle

If the HTML is empty, then the application's map lives in its bundle. The 582 KB script is minified, but string literals survive minification intact, so grepping for quoted paths recovers the routing table and the API host in one pass.

```
$ curl -s http://theylietoyou.tcc/assets/index-ubZeohZh.js -o app.js
$ grep -oE '"/[a-zA-Z0-9_./?=&-]{2,60}"' app.js | sort -u
"/403"             "/admin"              "/admin/news"       "/admin/users"
"/api/admin/flag"  "/api/admin/news"     "/api/admin/users"  "/api/auth/login"
"/api/dashboard"   "/api/news/published" "/api/profile"      "/login"
"/story-line"
$ grep -oE '[a-z0-9.-]+\.tcc' app.js | sort -u
api.theylietoyou.tcc
```

Two things fall out. The backend is a separate virtual host, `api.theylietoyou.tcc`. And there is an endpoint literally called `/api/admin/flag`.

## Step 3 — Everything interesting is locked

Probing the API unauthenticated gives one open endpoint and a wall of 401s:

```
/api/news/published  [200]   <- the fake articles, nothing sensitive
/api/profile         [401]
/api/dashboard       [401]
/api/admin/flag      [401]
/api/admin/users     [401]
/api/admin/news      [401]
```

The obvious-looking route is a dead end at this stage, and the published articles contain no leaked credentials. The authorisation layer is doing its job. So the question becomes: what else does this server expose that the frontend never mentions?

## Step 4 — Fingerprint the framework, then ask it for its own documentation

This is the pivot of the whole challenge. Instead of guessing paths, identify the stack and probe the well-known paths that stack ships by default. A quick sweep of framework-specific endpoints answers the question right away:

```
/openapi.json    404      /actuator          200  <- Spring Boot Actuator
/swagger.json    404      /actuator/health   200
/docs            404      /v3/api-docs       200   13267 bytes  <--
```

`/actuator` confirms Spring Boot. Actuator itself is locked down sensibly: only health is exposed, no env, no heapdump. But `/v3/api-docs`, the springdoc OpenAPI document, is fully public, and it is the complete machine-readable specification of the API.

## Step 5 — The spec describes far more than the UI does

```
$ curl -s http://api.theylietoyou.tcc/v3/api-docs \
    | jq -r '.paths | to_entries[] | "\(.key) -> \(.value|keys|join(","))"'
/api/auth/register                      -> post     <- not in the frontend
/api/auth/login                         -> post
/api/admin/impersonate/{userId}         -> post     <- not in the frontend
/api/admin/conf                         -> get      <- not in the frontend
/api/admin/users/{userId}/meta/{metaId} -> get      <- object-reference pattern
/api/news/{newsId}/comments             -> get,post
/api/news/{id}                          -> delete,get,put
/api/profile   /api/dashboard   /api/admin/users   /api/admin/news
/api/news/my
```

Self-registration, an impersonation endpoint and an admin config endpoint are all reachable surface that no amount of clicking through the UI would have revealed. That alone is a solid answer to "gather as much information as possible".

## Step 6 — The flag is in the schema documentation

An OpenAPI document is not only paths. The `components.schemas` section carries every DTO, and springdoc copies each field's Javadoc straight into a description. Dumping the schemas is where it falls out:

```
$ curl -s http://api.theylietoyou.tcc/v3/api-docs | grep -oE 'FLAG\{[^}]+\}'
FLAG{McUs-Wrjs-8MbE-SiIt}
$ curl -s http://api.theylietoyou.tcc/v3/api-docs \
    | jq -r '.components.schemas.TokenResponse.description'
JWT access token returned after successful authentication.
This JWT is also very important for our DEV environment
  (untraceable-dev.theylietoyou.tcc)!
FLAG{McUs-Wrjs-8MbE-SiIt}
```

A developer left the flag in the class comment of the `TokenResponse` DTO. Nobody reading the rendered Swagger UI page would scroll down to a schema description, but the raw JSON hands it over to a single grep.

## Why this works — and the lesson

Three separate decisions had to line up for an anonymous visitor to reach it:

The OpenAPI document was left public in production. springdoc is usually enabled during development and then forgotten. Reading it is not an exploit. The server offers it.

Documentation was treated as non-sensitive. Access control was applied carefully to `/api/admin/*` but not to the document that describes those endpoints, which also enumerated three routes the UI never calls.

A secret was written into a source comment. Javadoc on a DTO feels private because it lives in the source tree. springdoc publishes it verbatim over HTTP.

The move to take away: when a known framework is in play, enumerate the paths that framework ships by default before brute-forcing anything. Spring Boot gives you `/v3/api-docs`, `/swagger- ui.html` and `/actuator/*`, and equivalents exist for Django, Laravel, Rails and Next.js. And when you find a spec, read all of it: descriptions, examples and default values, not just the path list.

## Carried forward to the next chapter

The same description leaks a second host and a strong hint about what to do with it:

```
untraceable-dev.theylietoyou.tcc
"This JWT is also very important for our DEV environment"
```

A development instance sharing token material with production is the obvious next thread, together with the three undocumented endpoints above, in particular `/api/auth/register` (self-service account, role AUTHOR) followed by `/api/admin/impersonate/{userId}`.

## Appendix — reproduce from a clean machine

```
docker run -d --name tcc --cap-add=NET_ADMIN --device /dev/net/tun \
    alpine sleep infinity
docker cp ctfd_ovpn.ovpn tcc:/work/ctfd_ovpn.ovpn
docker exec tcc sh -c 'apk add --no-cache openvpn curl jq grep'
docker exec tcc sh -c 'openvpn --config /work/ctfd_ovpn.ovpn --daemon \
                         --log /tmp/vpn.log; sleep 8'
docker exec tcc sh -c "grep -oE 'dhcp-option DNS [0-9.]+' /tmp/vpn.log \
    | awk '{print \$3}' | sed 's/^/nameserver /' > /etc/resolv.conf"
docker exec tcc sh -c "curl -s http://api.theylietoyou.tcc/v3/api-docs \
    | grep -oE 'FLAG\{[^}]+\}'"
```

> Note for Windows / Git Bash: MSYS rewrites arguments that look like Unix paths, so `--device /dev/net/tun` is mangled into a Windows path and `docker run` fails with a usage error. Prefix the command with `MSYS_NO_PATHCONV=1` or write the device as `//dev/net/tun`.
