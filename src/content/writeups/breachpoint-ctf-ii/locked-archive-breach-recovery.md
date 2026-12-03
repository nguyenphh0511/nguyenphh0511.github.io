| Challenge file | Primitives | Difficulty | Status |
|---|---|---|---|
| locked\_archive\_player.zip (9 evidence artifacts) | RSA-4096-OAEP + AES-256-GCM, PBKDF2-HMAC-SHA256 | Medium | Solved, flag verified by GCM tag and SHA-256 digest |

<p class="flag"><span>Flag</span><code>BREACH{hybr1d_cr4pt0_k3y_m4n4g3m3nt_c0rr3l4t10n_succ3ss}</code></p>

## 1. Overview

**locked.arc** is a hybrid-encrypted container: the payload is sealed with AES-256-GCM, and that AES key is in turn wrapped with RSA-4096-OAEP. Recovering the flag therefore means walking the whole key-management chain backwards:

```
logs  ->  passkey  ->  PBKDF2-HMAC-SHA256  ->  unlock keystore
      ->  prod RSA-4096 private key  ->  unwrap AES-256 key
      ->  AES-256-GCM decrypt  ->  flag
```

The real difficulty is not the cryptography, it is the **triage**. Four of the nine supplied artifacts are decoys. The challenge description says so explicitly: *"Some of the recovered data may no longer reflect the active production state."*

## 2. Artifact triage

| Artifact | Role | Verdict |
|---|---|---|
| manifest.json | Points at key alias | **Decoy.** Self-flagged |
|  | `legacy-master-2023` | `DEPRECATED_SEE_AUDIT_LOG_SEC8492` |
| backup/ | RSA-**2048** private key | **Decoy.** syslog: `[WARN] ... marked as` |
| key\_2023\_legacy.pem |  | `INSECURE` |
| backup/ | RSA-4096, damaged | **Decoy (the good trap).** Fully recoverable, but it is |
| key\_2024\_recovery\_staging |  | a different key - see 3. |
| .pem.corrupt |  |  |
| backup/ | Active RSA-4096 public key | **Used** as ground truth to tell the real key from the |
| prod\_archive\_public.pem |  | staging key |
| backup/ | Password-wrapped private | **The real path.** Holds the production RSA-4096 |
| prod\_archive\_keystore.enc | key | private key |
| logs/\* | syslog, bash history, env | **The real path.** Together they reconstruct the |
|  | snapshot | passkey |

## 3. The corrupted staging key - a trap worth documenting

`key_2024_recovery_staging.pem.corrupt` has exactly one line overwritten with the literal string `CORRUPTED_SECTOR_DATA_IO_FAIL_0x9948281`. That string is 39 characters where 64 base64 characters should be, so every DER offset after it shifts and naive parsing fails.

Re-inserting a 64-character placeholder restores the alignment and reveals:

- **BreachPoint CTF 2 - Locked Archive: Breach & Recovery:** Page 1
- the missing bytes fall **entirely inside the modulus n** - which the public key already gives us;
- **p, q, d, dp, dq and qinv survive intact**;
- the key is self-consistent: `e * d == 1 (mod lcm(p-1, q-1))`.

So the key reconstructs perfectly - which is exactly why it is a good trap. The decisive check is against the public modulus:

```
p * q == public_n   ->   False      # this is the STAGING key, not production
```

To be certain, RSA-OAEP decryption was attempted against **every** 512-byte window of `locked.arc` using this key: zero hits. Confirmed decoy.

## 4. Reconstructing the container passkey

`syslog.log` leaks the policy template but never expands the variables:

```
[INFO] Container passkey generated using cluster policy standard:
       ${DATACENTER}-${CLUSTER_ENV}-${ROTATION_REF}-${HOT_PIN}
```

Three of the four values sit in `env_snapshot.conf` (`US-EAST`, `PROD`, `SEC8492`). `HOT_PIN` does not - it was only ever echoed into the operator's shell history:

```
export PIN_BASE=9481
echo "[DEBUG] Temporary operator token: ${PIN_BASE}"
```

`US-EAST-PROD-SEC8492-9481`

## 5. Opening the keystore - the InvalidTag pitfall

The keystore is AES-256-GCM with PBKDF2-HMAC-SHA256 (salt `salt_archive_vault_2024_09`, 150,000 iterations). With the correct passkey, `AESGCM.decrypt()` still raises **InvalidTag**.

This is the single most likely place to abandon a correct solution. It is tempting to conclude the passkey is wrong and start brute-forcing - we burned 10,000 PIN candidates and 576 template permutations before stepping back.

**The insight:** in GCM, confidentiality and authentication are independent. A tag mismatch says the data was not *authenticated*; it says nothing about whether the key is right. Bypass the tag and look at the keystream directly:

```
dec = Cipher(algorithms.AES(kek), modes.GCM(nonce)).decryptor()
pem = dec.update(payload[:-16])          # drop the trailing 16-byte tag
# -> b'-----BEGIN PRIVATE KEY-----\nMIIJ...'
```

A clean PEM header proves the passkey was right all along; the packer simply authenticated with an AAD that was never recorded in the logs. The recovered key is RSA-4096 and its public numbers match `prod_archive_public.pem` exactly.

**Corroborating signal:** the payload is 3,288 bytes = 3,272 + 16. A PKCS#8 RSA-4096 PEM is exactly 3,272 bytes, so the plaintext length alone identifies the content before any key is tried.

## 6. Reverse-engineering the BINARY\_ARC v2 container

No specification is provided. Two observations recover the layout:

- **BreachPoint CTF 2 - Locked Archive: Breach & Recovery:** Page 2
- a run of **eight consecutive 0x00 bytes** near the end - impossible inside ciphertext, so it must be a structural length field (a u64 holding 57, which lands exactly on EOF);
- RSA-OAEP was tried against every 512-byte window, and succeeded at **offset 52** - not offset 23 as a naive header reading suggests.

| Offset | Size | Field |
|---|---|---|
| 0 - 3 | 4 | Magic `LOCK` |
| 4 - 5 | 2 | Version, u16 big-endian = 2 |
| 6 - 21 | 16 | key\_id = `a3f9b2017c844e12` |
| 22 - 33 | 12 | AES-GCM nonce |
| 34 - 49 | 16 | AES-GCM authentication tag |
| 50 - 51 | 2 | u16 big-endian = 512 (wrapped-key length) |
| 52 - 563 | 512 | RSA-4096-OAEP(SHA-256) wrapped AES-256 key |
| 564 - 595 | 32 | SHA-256 of the plaintext (integrity field) |
| 596 - 603 | 8 | u64 big-endian = 57 (ciphertext length) |
| 604 - 660 | 57 | AES-256-GCM ciphertext |

The misdirection is deliberate: nonce and tag are stored **before** the wrapped key, and the ciphertext sits at the very end - not the conventional `nonce || ciphertext || tag` ordering.

## 7. Final decryption

The AAD is given twice - in `env_snapshot.conf` as `AAD_STRING` and on the packer's command line in the shell history: `LOCKED-ARCHIVE-V2-SECURE-CONTAINER`. Here the GCM tag **does** verify, and the SHA-256 field at offset 564 matches the recovered plaintext - so the result is cryptographically confirmed, not guessed.

`BREACH{hybr1d_cr4pt0_k3y_m4n4g3m3nt_c0rr3l4t10n_succ3ss}`

## 8. Key takeaways

- **InvalidTag does not mean the wrong key.** GCM authentication and encryption are separable; always inspect the keystream before concluding a passphrase is wrong.
- **Recoverable is not the same as relevant.** The staging key restores flawlessly yet is useless - only the `p * q == n` check against the public key settles it.
- **Long zero runs inside supposed ciphertext are always structure.** They are the fastest lever for reversing an undocumented container format.
- **Plaintext length is a fingerprint.** 3,272 bytes identified a PKCS#8 RSA-4096 PEM before a single decryption attempt.
- **BreachPoint CTF 2 - Locked Archive: Breach & Recovery:** Page 3

## Appendix A - End-to-end solver

Run from the directory containing `evidence/`. Requires `cryptography`.

```
import base64, hashlib, json, pathlib
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
EV = pathlib.Path('evidence')
# 1. rebuild the passkey from the logs
env = dict(l.split('=', 1) for l in
           (EV/'logs/env_snapshot.conf').read_text().splitlines()
           if '=' in l and not l.startswith('#'))
passkey = f"{env['DATACENTER']}-{env['CLUSTER_ENV']}-{env['ROTATION_REF']}-9481"
# 2. unlock the keystore (tag will not verify - decrypt the keystream)
ks  = json.loads((EV/'backup/prod_archive_keystore.enc').read_text())
kek = hashlib.pbkdf2_hmac('sha256', passkey.encode(),
                          base64.b64decode(ks['kdf']['salt']),
                          ks['kdf']['iterations'], 32)
nonce, payload = base64.b64decode(ks['nonce']), base64.b64decode(ks['payload'])
pem  = Cipher(algorithms.AES(kek), modes.GCM(nonce)).decryptor().update(payload[:-16])
priv = serialization.load_pem_private_key(pem, None)
# 3. parse BINARY_ARC v2
arc = (EV/'locked.arc').read_bytes()
assert arc[:4] == b'LOCK'
gcm_nonce, gcm_tag = arc[22:34], arc[34:50]
wrap_len = int.from_bytes(arc[50:52], 'big')
wrapped  = arc[52:52+wrap_len]
digest   = arc[52+wrap_len:52+wrap_len+32]
ct_len   = int.from_bytes(arc[52+wrap_len+32:52+wrap_len+40], 'big')
ct       = arc[52+wrap_len+40:52+wrap_len+40+ct_len]
# 4. unwrap and decrypt
aes_key = priv.decrypt(wrapped, padding.OAEP(padding.MGF1(hashes.SHA256()),
                                             hashes.SHA256(), None))
flag = AESGCM(aes_key).decrypt(gcm_nonce, ct + gcm_tag, env['AAD_STRING'].encode())
assert hashlib.sha256(flag).digest() == digest
print(flag.decode().strip())
```

- **BreachPoint CTF 2 - Locked Archive: Breach & Recovery:** Page 4
