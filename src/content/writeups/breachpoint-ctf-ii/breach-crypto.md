- **Category:** Crypto / Web
- **Points:** 100
- **Author:** Blaze
- **Target:** https://breachcrypto.vercel.app/
- **Flag format:** `BREACH{...}`
- **Difficulty:** Easy — linear chain, no guessing required <p class="flag"><span>Flag</span><code>BREACH{kdf_w34kn3ss_br34ks_43s256_v4ult}</code></p>

## 1. Challenge statement

*An encrypted archive protects portal credentials using AES-256. However, the encryption key is derived from a predictable 4-digit badge code, and the API leaks a key fingerprint oracle, allowing the secret key to be brute-forced in milliseconds.*

The brief names the weakness but not the parameters. Everything needed to turn it into a working exploit — the badge-code format, the exact KDF input string, and the fingerprint to match against — is scattered across public endpoints of the portal.

## 2. Attack chain at a glance

| # | Step | Source / primitive | Result |
|---|---|---|---|
| 1 | Enumerate the API surface | front-end JS bundle | 8 routes, incl. an admin flag endpoint |
| 2 | Read the public documents | `/api/documents/doc-1` | badge format `SEC-84XXXX` |
| 3 | Pull the KDF metadata | `/api/archive/metadata` | KDF recipe + 64-bit key fingerprint |
| 4 | Offline brute force | 10,000 SHA-256 pairs | `SEC-845921` in 27.8 ms |
| 5 | Parse and decrypt the | custom `LARC` container, | `archive_admin` credentials |
|  | blob | AES-256-CBC |  |
| 6 | Authenticate and escalate | `/api/auth/login` (JWT) | `role: administrator` |
| 7 | Read the flag | `/api/admin/flag` | flag |

## 3. Recon

### 3.1 The front end hands over the whole API

The landing page is an empty React root, so the interesting part is the bundle. Pulling it and grepping for route strings is faster than clicking through the UI:

```
$ curl -s -o index.js https://breachcrypto.vercel.app/assets/index-DdkHU44Z.js
$ grep -oE '/api[a-zA-Z0-9/_${}.-]*' index.js | sort -u
/api/admin/flag
/api/archive/download
/api/archive/metadata
/api/archive/status
/api/auth/login
/api/auth/me
/api/documents
/api/documents/${s.id}/download
```

`/api/admin/flag` is the objective and it is gated on a `Bearer` token, so the goal is credentials, not a direct read. Neither `/api/openapi.json` nor `/api/docs` is exposed (both 404), so the bundle is the only route inventory available.

### 3.2 The catalog and the archive status

```
$ curl -s https://breachcrypto.vercel.app/api/documents | python -m json.tool
[ { "id": "doc-1", ... "encrypted": false },
  { "id": "doc-2", ... "encrypted": false },
  { "id": "doc-3", ... "encrypted": false },
  { "id": "doc-archive", "filename": "backup.enc", "classification": "Restricted",
    "encrypted": true, "algorithm": "AES-256-CBC", "size_bytes": 451 } ]
$ curl -s https://breachcrypto.vercel.app/api/archive/status
{"archive":"backup.enc","archive_id":"ARCHIVE-042","algorithm":"AES-256-CBC",
 "key_derivation":"legacy-v1","status":"locked","size_bytes":451}
```

Three plaintext documents are readable without authentication. They are not padding — one of them is the key-management policy.

## 4. The two leaks

### 4.1 Leak A: the badge-code format (doc-1)

```
$ curl -s https://breachcrypto.vercel.app/api/documents/doc-1 | python -c \
  "import json,sys; print(json.load(sys.stdin)['content'])"
AUDIT REPORT: LEGACY STORAGE SYSTEM MIGRATION
...
KEY MANAGEMENT POLICY (RFC-840):
All automated migration archive encryption keys were derived using the personnel
badge standard: prefix 'SEC-84' followed by a 4-digit operator verification
code (SEC-84XXXX).
...
Assigned Archive ID: ARCHIVE-042
Vault Status: LOCKED
Verification metadata is cataloged in the archive status service.
```

The secret is `SEC-84` plus four digits. The prefix is fixed and public, so the real keyspace is **10,000 candidates (13.29 bits)**, not the 256 bits the algorithm name advertises. The closing line is an explicit nudge towards the archive service.

### 4.2 Leak B: the fingerprint oracle (metadata)

```
$ curl -s https://breachcrypto.vercel.app/api/archive/metadata
{"version":"legacy-v1",
 "context":"document-archive",
 "archive_id":"ARCHIVE-042",
 "derivation_algorithm":"SHA256(secret:archive_id:context)",
 "key_fingerprint":"71b6df967203c036",
 "magic":"LARC",
 "created_at":"2023-11-14T08:30:00Z"}
```

This single response is the whole break. It publishes:

- the **exact KDF**, including separator and field order: `SHA256(secret:archive_id:context)`;
- **both non-secret inputs**: `ARCHIVE-042` and `document-archive`;
- a **64-bit fingerprint of the derived key**, which is a free offline verifier.

With a verifier in hand, no network traffic is needed to test a guess. The search collapses into a local loop over 10,000 strings — no rate limit, no lockout, nothing for the defender to observe.

## 5. Brute-forcing the key

First attempt: treat the fingerprint as the leading 16 hex characters of the derived key. That yields no match across the full keyspace, which rules out the obvious reading.

The fingerprint is not a prefix of the key — it is `SHA256(key_bytes)[:16]`, a hash *of* the key. Sweeping a handful of candidate formulas (key prefix, key suffix, hash of raw bytes, hash of the hex string, MD5) alongside a few separator layouts finds it immediately, and costs less than reasoning about one variant at a time.

```
TARGET = "71b6df967203c036"
for i in range(10000):
    cand = f"SEC-84{i:04d}"
    k = sha256(f"{cand}:ARCHIVE-042:document-archive").digest()   # the derived key
    if sha256(k).hexdigest()[:16] == TARGET:                      # the fingerprint
        break
[+] badge code  : SEC-845921
[+] AES-256 key : ceac7f50debd2f4825d3a6bced12f80fdf690b50b52d0e077bf96ca6336f3d6e
[*] full 10,000-candidate sweep: 27.8 ms on one CPU core
```

The brief promised milliseconds, and that is literally what it takes: exhausting the entire keyspace runs in roughly 28 ms, with the hit landing at index 5921.

## 6. The LARC container

`backup.enc` is not a bare ciphertext. It is a small custom container, and the `magic` field in the metadata response already told us to expect `LARC` (`0x4C415243`):

```
$ curl -s -o backup.enc https://breachcrypto.vercel.app/api/archive/download
$ xxd backup.enc | head -3
00000000: 4c41 5243 0100 000b 4152 4348 4956 452d  LARC....ARCHIVE-
00000010: 3034 32e5 e85f 0223 d1aa 6531 ecb8 20e6  042.._.#..e1.. .
00000020: dc76 2db7 39b5 49b8 7879 f457 9c82 289c  .v-.9.I.xy.W..(.
```

| Offset | Size | Field | Value |
|---|---|---|---|
| 0x00 | 4 | magic | `LARC` |
| 0x04 | 2 | version | `0x0100` |
| 0x06 | 2 | id length (big-endian) | `0x000B` = 11 |
| 0x08 | 11 | archive id | `ARCHIVE-042` |
| 0x13 | 16 | IV | CBC initialisation vector |
| 0x23 | 416 | ciphertext | 416 = 26 x 16, consistent with AES-CBC |
| 451 bytes total: 35 bytes of header plus 416 bytes of ciphertext. The block-aligned tail is a cheap sanity check before |  |  |  |
| spending time on a decrypt attempt. |  |  |  |

## 7. Decrypt, authenticate, escalate

With the key and IV recovered, the archive decrypts cleanly under AES-256-CBC with PKCS#7 padding:

```
================================
LEGACY ADMINISTRATIVE ARCHIVE
================================
Classification: INTERNAL
Issued: 2023-11-14
Portal Username:
archive_admin
Portal Password:
V4ult#Adm1n_9x82KqLp
Archive ID:
ARCHIVE-042
...
```

Those credentials are live on the portal. The login route returns a signed JWT whose claims carry the privileged role that the flag route checks:

```
$ curl -s -X POST https://breachcrypto.vercel.app/api/auth/login \
    -H 'Content-Type: application/json' \
    -d '{"username":"archive_admin","password":"V4ult#Adm1n_9x82KqLp"}'
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhcmNoaXZlX2FkbWlu
Iiwicm9sZSI6ImFkbWluaXN0cmF0b3IiLCJpYXQiOjE3OTExMTYzMjksImV4cCI6MTc5MTIwMjcyOX0...",
 "token_type":"bearer","username":"archive_admin","role":"administrator"}
$ curl -s https://breachcrypto.vercel.app/api/admin/flag \
    -H "Authorization: Bearer $TOKEN"
{"status":"success","access":"GRANTED","system":"LOCKED-ARCHIVE-CORE",
 "operator":"archive_admin",
 "flag":"BREACH{kdf_w34kn3ss_br34ks_43s256_v4ult}",
 "message":"Administrative access verified. Legacy archive master credential
            successfully restored."}
```

The JWT payload decodes to `{"sub":"archive_admin","role":"administrator"}`. Worth noting that this is a legitimately signed HS256 token — the privilege escalation comes from recovered credentials, not from forging a signature.

## 8. Full exploit

One script, no manual steps, start to flag. Verified against the live instance on 2026-10-04:

```
#!/usr/bin/env python3
"""Breach_Crypto (BreachPoint CTF II) - full solve chain."""
import hashlib, requests
from Crypto.Cipher import AES
BASE   = "https://breachcrypto.vercel.app"
PREFIX = "SEC-84"            # from doc-1, KEY MANAGEMENT POLICY (RFC-840)
AID    = "ARCHIVE-042"       # from /api/archive/status
CTX    = "document-archive"  # from /api/archive/metadata
# 1. pull the fingerprint oracle
target = requests.get(f"{BASE}/api/archive/metadata").json()["key_fingerprint"]
print(f"[*] leaked fingerprint : {target}")
# 2. brute-force the 4-digit badge code offline (10^4 candidates)
key = code = None
for i in range(10000):
    cand = f"{PREFIX}{i:04d}"
    k = hashlib.sha256(f"{cand}:{AID}:{CTX}".encode()).digest()
    if hashlib.sha256(k).hexdigest()[:16] == target:
        key, code = k, cand
        break
assert key, "no match"
print(f"[+] badge code         : {code}")
print(f"[+] AES-256 key        : {key.hex()}")
# 3. parse the LARC container and decrypt AES-256-CBC
blob = requests.get(f"{BASE}/api/archive/download").content
assert blob[:4] == b"LARC", "bad magic"
idlen   = int.from_bytes(blob[6:8], "big")
off     = 8 + idlen
iv, ct  = blob[off:off + 16], blob[off + 16:]
pt      = AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
pt      = pt[:-pt[-1]]                     # strip PKCS#7
print(pt.decode())
# 4. replay the recovered credentials, then read the admin-only flag
lines = [l.strip() for l in pt.decode().splitlines()]
user  = lines[lines.index("Portal Username:") + 1]
pw    = lines[lines.index("Portal Password:") + 1]
tok   = requests.post(f"{BASE}/api/auth/login",
                      json={"username": user, "password": pw}).json()["access_token"]
flag  = requests.get(f"{BASE}/api/admin/flag",
                     headers={"Authorization": f"Bearer {tok}"}).json()["flag"]
print(f"[+] FLAG: {flag}")
$ python solve.py
[*] leaked fingerprint : 71b6df967203c036
[+] badge code         : SEC-845921
[+] AES-256 key        : ceac7f50debd2f4825d3a6bced12f80fdf690b50b52d0e077bf96ca6336f3d6e
...
[+] FLAG: BREACH{kdf_w34kn3ss_br34ks_43s256_v4ult}
```

## 9. Root cause and remediation

AES-256 was never attacked. Three independent design faults compose into a full compromise, and any one of them removed would have made the chain survivable:

| Fault | Why it matters | Fix |
|---|---|---|
| **Low-entropy secret.** A | 13.29 bits of real entropy. The 256-bit key | Generate the key from a CSPRNG, or |
| 4-digit code behind a fixed, | size is cosmetic — key strength is | use a passphrase with real entropy. |
| published prefix. | bounded by the entropy of the KDF input, | Never derive a vault key from a badge |
|  | not by the length of its output. | number. |
| **Unsalted, unstretched** | No salt means no per-archive separation | Argon2id, or scrypt/PBKDF2 with a |
| **KDF.** A single SHA-256 | and precomputation stays viable; one hash | high work factor and a random |
| over a predictable string. | round means a candidate costs a few | per-archive salt. Stretching turns 28 |
|  | microseconds, so the whole keyspace falls | ms into years for the same keyspace. |
|  | in milliseconds. |  |
| **Public key fingerprint.** An | This is the actual enabler: it converts an | Never expose any function of key |
| unauthenticated endpoint | online, observable, rate-limitable attack | material. If a key-identity check is |
| publishes | into a silent offline one with a free verifier. | genuinely needed, make it an |
| `SHA256(key)[:16]`. |  | authenticated HMAC over a server-chosen challenge. |

The flag says it plainly: `kdf_w34kn3ss_br34ks_43s256_v4ult`. A strong cipher with a weak key-derivation function is a weak system. Publishing a verifier for that weak KDF is what makes it a trivial one.

## 10. Takeaways for the next crypto challenge

- **Read the plaintext documents.** Unencrypted files in a crypto challenge are usually the key-schedule documentation, not flavour text.
- **A metadata endpoint that names its own KDF is the challenge.** When an API states the derivation formula and hands over a digest, it is handing over an offline oracle.
- **Do not over-commit to the first fingerprint formula.** Five fingerprint variants across nine input layouts over 10,000 candidates is still well under a second — cheaper than reasoning about which one the author meant.
- **Check the container before the crypto.** The `magic` field was advertised in the metadata, and the 16-byte-aligned tail confirmed the header length before a single decrypt attempt.
- **Decrypted credentials are a step, not the goal.** The vault held the way in; the flag sat behind the authenticated admin route.

BreachPoint CTF II • Breach\_Crypto (Crypto, 100 pts, author: Blaze) • solved and verified 2026-10-04.
