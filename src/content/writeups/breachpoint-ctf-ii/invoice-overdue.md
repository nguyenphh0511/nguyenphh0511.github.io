- **Event:** BreachPoint CTF II
- **Challenge:** Invoice Overdue
- **Category:** Digital Forensics
- **Difficulty:** Easy (100 points)
- **Author:** Stella
- **Flag format:** `BREACH{...}`
- **Portal:** `https://invoice.breachpoint.live/`
- **Artifact bundle:** `TheInvoiceOverdue.zip (15,133 bytes, 8 entries)`
- **Status:** Solved — 5/5 stage flags + final flag

## Final Flag

<p class="flag"><span>Flag</span><code>BREACH{1nc1d3nt_r3c0nstruct10n_c0mpl3t3d}</code></p>

The challenge ships five independent artifacts. Each conceals one stage flag behind a single, different encoding layer — no cryptography, no brute force. Submitting all five to the verification portal reveals the final flag. The intended skill being tested is breadth of artifact familiarity: email headers, OLE/VBA internals, PowerShell `-enc` payloads, XOR’d C2 traffic, and Sysmon/registry telemetry.

### Stage Flags at a Glance

| # | Artifact | Encoding layer | Flag |
|---|---|---|---|
| 1 | invoice.eml | Base64 in a rogue X-Relay-Debug header | `BREACH{h34d3r_sp00f1ng_1sn7_h4rd}` |
| 2 | Invoice\_8841.doc | Plaintext in a compressed VBA module stream | `BREACH{0l3_m4cr0_3num3r4t10n}` |
| 3 | payload.b64 | Base64 then UTF-16LE (PowerShell -enc) | `BREACH{d0ubl3_3nc0d1ng_str1k3s_ag41n}` |
| 4 | beacon\_data.txt | Base64 then single-byte XOR, key 0xA5 | `BREACH{x0r_b34c0n_tr4ff1c}` |
| 5 | sysmon\_events.txt | Hex in a Run-key REG\_SZ value | `BREACH{f1n4l_p3rs1st3nc3}` |
| Stage 5 carries an authoring defect — the literal hex decode is not the accepted flag. See *Stage 5* and *Pitfalls*. |  |  |  |
| Flag format: BREACH{...} |  |  | Page 1 |

## Artifacts Provided

Unpack the bundle into a scratch directory and leave the original archive untouched. Nothing here needs to be executed; every artifact is inert training data, and the embedded payloads are explicitly defanged by the author.

```
$ unzip -l TheInvoiceOverdue.zip
  Length      Date    Time    Name
---------  ---------- -----   ----
        0  2026-10-03 03:04   TheInvoiceOverdue/
        0  2026-10-03 03:04   TheInvoiceOverdue/evidence/
      698  2026-10-01 11:46   TheInvoiceOverdue/evidence/beacon_data.txt
      929  2026-10-03 03:04   TheInvoiceOverdue/evidence/invoice.eml
    37888  2026-09-30 16:46   TheInvoiceOverdue/evidence/Invoice_8841.doc
     1332  2026-10-01 11:31   TheInvoiceOverdue/evidence/payload.b64
     1904  2026-10-01 12:25   TheInvoiceOverdue/evidence/sysmon_events.txt
      785  2026-10-03 10:27   TheInvoiceOverdue/README.md
```

Three of the five text artifacts self-label their stage number in a comment header (`payload.b64` = Stage 3, `beacon_data.txt` = Stage 4, `sysmon_events.txt` = Stage 5), which fixes the mapping: the email is Stage 1 and the document is Stage 2. That matters, because the portal binds each flag to a specific stage number.

## Stage 1 — Email Header Analysis

**Artifact:** `invoice.eml` · **Technique:** base64 in a non-standard header

The message is a textbook overdue-invoice lure. The authentication results are uniformly damning, which is the narrative hook for the stage, but the flag is parked in a header that has no business existing on a real mail flow: `X-Relay-Debug`. Reading headers end to end rather than skimming the obvious SPF/DKIM/DMARC triplet is the whole lesson.

```
$ cat invoice.eml
From: billing@acme-supplies.com
To: victim@corp.local
Subject: URGENT: Invoice #8841 Overdue - Immediate Action Required
Date: Tue, 03 Feb 2026 10:14:22 +0000
Message-ID: <invoice-8841@acme-supplies.com>
Received: from relay.acme-supplies.com (relay.acme-supplies.com
 [203.0.113.77]) by mail.corp.local with ESMTP id 8841A; Tue, 03 Feb 2026
 10:14:22 +0000
Received-SPF: fail (corp.local: domain of billing@acme-supplies.com does not
 designate 203.0.113.77 as permitted sender)
Authentication-Results: mail.corp.local; spf=fail
 smtp.mailfrom=billing@acme-supplies.com; dkim=fail (bad signature)
 header.d=acme-supplies.com; dmarc=fail
X-Relay-Debug: QlJFQUNIe2gzNGQzcl9zcDAwZjFuZ18xc243X2g0cmR9
```

The value is unpadded-looking but valid base64, and it starts with `QlJFQUNI` — which is `BREACH` encoded. That prefix is worth memorising: it means “a base64 flag lives here” at a glance.

```
$ echo "QlJFQUNIe2gzNGQzcl9zcDAwZjFuZ18xc243X2g0cmR9" | base64 -d
BREACH{h34d3r_sp00f1ng_1sn7_h4rd}
```

## Stage 2 — OLE / VBA Macro Enumeration

- **Artifact:** `Invoice_8841.doc` · **Technique:** OLE stream enumeration and VBA extraction
- **Flag format: BREACH{...}:** Page 2

The magic bytes `D0 CF 11 E0 A1 B1 1A E1` identify a legacy OLE2 compound file — the pre-OOXML Word format that still carries classic VBA macros.

```
$ file Invoice_8841.doc
Invoice_8841.doc: Composite Document File V2 Document, Little Endian,
Os: Windows, Version 10.0, Code page: 1252, Author: Shreya Patra,
Template: Normal, Last Saved By: Shreya Patra, Revision Number: 2,
Name of Creating Application: Microsoft Office Word,
Create Time/Date: Wed Sep 30 09:39:00 2026, Number of Pages: 1
```

Enumerating the directory confirms a macro project is present (`Macros/VBA/*`):

```
$ python -c "
import olefile
o = olefile.OleFileIO('Invoice_8841.doc')
for e in o.listdir():
    p = '/'.join(e); print(p, o.get_size(p))"
CompObj 114
SummaryInformation 4096
1Table 9835
Macros/PROJECT 414
Macros/VBA/Module1 2837
Macros/VBA/ThisDocument 1127
Macros/VBA/_VBA_PROJECT 2688
Macros/VBA/dir 562
WordDocument 4096
```

VBA module sources are stored compressed (MS-OVBA run-length compression), so decompress them properly with `olevba` rather than scraping strings:

```
$ python -m oletools.olevba Invoice_8841.doc
Sub AutoOpen()
    Dim p As String, x As String, y As String
    x = "powershell.exe -NoProfile -WindowStyle Hidden "
    y = "-enc <ENCODED_PAYLOAD_PLACEHOLDER>"
    p = x & y
    ' DEFANGED FOR TRAINING:
    ' Shell p
End Sub
Sub Document_Open()
    ' Decoy procedure.
    ' Intended to make the analyst inspect multiple entry points.
    Dim note As String
    note = "Invoice document initialization"
End Sub
Sub ShowVersion()
    Dim marker As String
    marker = "BREACH{0l3_m4cr0_3num3r4t10n}"
End Sub
Sub JunkCode()
    Dim a As Integer, b As Integer, c As String
    a = 17 : b = 42
    c = Chr(65) & Chr(67) & Chr(77) & Chr(69)
End Sub
```

Four procedures, and the stage name tells you why: *enumeration*. `AutoOpen()` is the real execution path, `Document_Open()` is an explicit decoy, `JunkCode()` is filler, and the flag sits in `ShowVersion()` — a procedure that is never called. Stopping at the first malicious-looking sub loses the stage.

- **Flag format: BREACH{...}:** Page 3

The macro also hands over the Stage 3 pivot: the dropper launches PowerShell with `-NoProfile -WindowStyle Hidden -enc`, telling you the next artifact is a base64 `-EncodedCommand` blob.

## Stage 3 — Double-Encoded PowerShell Payload

**Artifact:** `payload.b64` · **Technique:** base64 then UTF-16LE

A naive `base64 -d` produces text riddled with null bytes — the classic tell of UTF-16LE, which is exactly what PowerShell’s `-EncodedCommand` expects. That second layer is the “double encoding” the flag jokes about.

```
$ python -c "
import base64
blob = base64.b64decode(open('payload.b64').read().strip())
print(blob.decode('utf-16-le'))"
# Invoice Overdue - Stage 3
# DEFANGED TRAINING ARTIFACT
# No network connection or command execution is performed.
$server    = "http://update-cdn-acme.lab"
$path      = "/beacon"
$key       = 0xA5
$interval  = 30
$userAgent = "Mozilla/5.0 (compatible; UpdateAgent/2.1)"
# Intended forensic clues:
# - HTTP C2-style URL        - /beacon endpoint
# - XOR key 0xA5             - 30 second beacon interval
# - Custom User-Agent
$stage3Marker = "BREACH{d0ubl3_3nc0d1ng_str1k3s_ag41n}"
# Network execution intentionally removed.
```

Beyond the flag, this is the keystone artifact for the investigation: it supplies the XOR key `0xA5` and the beacon cadence needed to finish Stage 4.

## Stage 4 — XOR-Obfuscated C2 Traffic

**Artifact:** `beacon_data.txt` · **Technique:** base64 then single-byte XOR

The capture is generous — it names both the encoding and the key, so no key recovery is required. Two identical responses are recorded, consistent with the 30-second polling noted in the payload.

- **Flag format: BREACH{...}:** Page 4

```
$ cat beacon_data.txt
[REQUEST 01]
DESTINATION=10.10.20.15
PORT=8080
METHOD=GET
URI=/beacon
USER_AGENT=Mozilla/5.0 (compatible; UpdateAgent/2.1)
[RESPONSE 01]
ENCODING=Base64
XOR_KEY=0xA5
DATA=5/fg5Obt3t2V1/rHlpHGlcv60deRw8OUxtg=
[FORENSIC_NOTE]
Repeated requests to /beacon occur at approximately 30-second intervals.
```

Decode base64 first, then XOR every byte with `0xA5`. Order matters: XOR-then-base64 yields noise.

```
$ python -c "
import base64
data = base64.b64decode('5/fg5Obt3t2V1/rHlpHGlcv60deRw8OUxtg=')
print(''.join(chr(b ^ 0xA5) for b in data))"
BREACH{x0r_b34c0n_tr4ff1c}
```

Sanity check on the method: the first ciphertext byte is `0xE7`, and `0xE7 XOR 0xA5 = 0x42 = 'B'`. Had the key been unknown, that known-plaintext relationship against `BREACH{` would have recovered it instantly.

## Stage 5 — Persistence in Sysmon Telemetry

**Artifact:** `sysmon_events.txt` · **Technique:** hex-encoded REG\_SZ value

Five synthetic events reconstruct the host-side intrusion. The flag is the `DETAILS` field of the Event ID 13 registry write — hex-encoded, as registry string data often appears in raw telemetry.

```
[EVENT 1]  EVENT_ID=1   2026-02-03 10:16:04   ACCT-PC01   CORP\jsmith
  IMAGE=C:\Windows\System32\WINWORD.EXE
  COMMAND_LINE="WINWORD.EXE" "C:\Users\jsmith\Downloads\Invoice_8841.doc"
  PARENT_IMAGE=C:\Windows\explorer.exe
[EVENT 2]  EVENT_ID=1   2026-02-03 10:16:07
  IMAGE=...\WindowsPowerShell\v1.0\powershell.exe
  COMMAND_LINE=powershell.exe -NoProfile -WindowStyle Hidden -enc <PAYLOAD>
  PARENT_IMAGE=C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE
[EVENT 3]  EVENT_ID=11  2026-02-03 10:16:08
  TARGET=C:\Users\jsmith\AppData\Local\Temp\invoice_update.tmp
[EVENT 4]  EVENT_ID=4688 (Security)  2026-02-03 10:16:07
  NEW_PROCESS=...\powershell.exe   CREATOR_PROCESS=...\WINWORD.EXE
[EVENT 5]  EVENT_ID=13  2026-02-03 10:16:09
  TARGET_OBJECT=HKCU\Software\Microsoft\Windows\CurrentVersion\Run
                \InvoiceUpdater
  VALUE_NAME=InvoiceUpdater
  VALUE_TYPE=REG_SZ
  DETAILS=4252454143487b66316e346c5f70337273317374317374336e63337d
```

Decoding the hex straight from the file:

```
$ grep -o 'DETAILS=[0-9a-f]*' sysmon_events.txt | cut -d= -f2 | xxd -r -p
BREACH{f1n4l_p3rs1st1st3nc3}
```

- **Flag format: BREACH{...}:** Page 5

**The portal rejects that string.** Decoding byte by byte shows why — the substring `1st` appears twice:

```
42:B 52:R 45:E 41:A 43:C 48:H 7b:{
66:f 31:1 6e:n 34:4 6c:l 5f:_
70:p 33:3 72:r 73:s 31:1 73:s 74:t   <- "p3rs1st"
31:1 73:s 74:t                       <- "1st"  (duplicated)
33:3 6e:n 63:3 33:3 7d:}             <- "3nc3}"
```

The hex is 28 bytes and decodes faithfully — the duplication is baked into the artifact, not a transcription slip. The author clearly intended *“final persistence”*, so the accepted flag is the de-duplicated reading, which the portal confirms:

```
BREACH{f1n4l_p3rs1st3nc3}      <- accepted
BREACH{f1n4l_p3rs1st1st3nc3}   <- literal hex decode, rejected
```

## Submission — Recovering the Final Flag

The portal at `invoice.breachpoint.live` is a server-side form: `POST /verify` with `stage` and `flag` fields. Progress is held in a session cookie, so submissions must share one cookie jar — otherwise each stage verifies in isolation and the final flag never unlocks.

```
$ curl -s -c jar.txt https://invoice.breachpoint.live/ -o /dev/null
$ for pair in \
    "1:BREACH{h34d3r_sp00f1ng_1sn7_h4rd}" \
    "2:BREACH{0l3_m4cr0_3num3r4t10n}" \
    "3:BREACH{d0ubl3_3nc0d1ng_str1k3s_ag41n}" \
    "4:BREACH{x0r_b34c0n_tr4ff1c}" \
    "5:BREACH{f1n4l_p3rs1st3nc3}" ; do
    curl -s -b jar.txt -c jar.txt -X POST \
      https://invoice.breachpoint.live/verify \
      --data-urlencode "stage=${pair%%:*}" \
      --data-urlencode "flag=${pair#*:}" \
    | grep -oE 'Stage [0-9] verified|Incorrect flag|All five stages verified'
  done
Stage 1 verified.
Stage 2 verified.
Stage 3 verified.
Stage 4 verified.
All five stages verified.
```

With all five accepted, the response body exposes the reward:

```
INVESTIGATION COMPLETE
All five flags verified.
Your final flag:
BREACH{1nc1d3nt_r3c0nstruct10n_c0mpl3t3d}
```

## Incident Reconstruction

Stitching the artifacts together produces a complete, if compact, intrusion narrative. Host `ACCT-PC01`, user `CORP\jsmith`, total elapsed time from delivery to persistence: under two minutes.

| Flag format: BREACH{...} | Page 6 |
|---|---|
| **Time (UTC)** **Source** **Observation** |  |
| 10:14:22 invoice.eml Spoofed “overdue invoice” lure delivered from billing@acme-supplies.com via relay 203.0.113.77. SPF fail, DKIM bad signature, DMARC fail — the message should never have been delivered. |  |
| 10:16:04 Sysmon EID 1 jsmith opens Invoice\_8841.doc from the Downloads folder; parent is explorer.exe, i.e. a manual double-click. |  |
| 10:16:07 Sysmon EID 1 / Security VBA AutoOpen() spawns powershell.exe with -NoProfile -WindowStyle Hidden -enc. The |  |
| 4688 WINWORD.EXE -> powershell.exe parent/child pair is the single highest-fidelity detection point in the whole chain. |  |
| 10:16:08 Sysmon EID 11 PowerShell drops %LOCALAPPDATA%\\Temp\\invoice\_update.tmp. |  |
| 10:16:09 Sysmon EID 13 Persistence established: HKCU\\...\\CurrentVersion\\Run\\InvoiceUpdater (REG\_SZ) — user-scoped autorun, no admin rights needed. |  |
| ongoing beacon\_data.txt HTTP C2 beaconing to 10.10.20.15:8080, GET /beacon every ~30s, User-Agent “Mozilla/5.0 (compatible; UpdateAgent/2.1)”, responses base64 + XOR-0xA5 encoded. Payload config names the C2 as http://update-cdn-acme.lab. |  |

### ATT&CK mapping

| Technique | ID | Evidence |
|---|---|---|
| Phishing: Spoofed Attachment | T1566.001 | invoice.eml, failed SPF/DKIM/DMARC |
| User Execution: Malicious File | T1204.002 | Manual open of Invoice\_8841.doc |
| Command and Scripting: Visual Basic | T1059.005 | VBA AutoOpen() in Module1 |
| Command and Scripting: PowerShell | T1059.001 | powershell.exe -enc, hidden window |
| Obfuscated Files or Information | T1027 | Base64 + UTF-16LE, XOR 0xA5 |
| Boot/Logon Autostart: Run Key | T1547.001 | HKCU Run\\InvoiceUpdater |
| Application Layer Protocol: Web | T1071.001 | GET /beacon, custom User-Agent |

### Indicators of Compromise

- **Type:** **Indicator**
- **Sender:** `billing@acme-supplies.com`
- **Relay IP:** `203.0.113.77`
- **C2 host / port:** `10.10.20.15:8080 · http://update-cdn-acme.lab/beacon`
- **User-Agent:** `Mozilla/5.0 (compatible; UpdateAgent/2.1)`
- **Dropped file:** `%LOCALAPPDATA%\Temp\invoice_update.tmp`
- **Registry:** `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\InvoiceUpdater`
- **Maldoc:** `Invoice_8841.doc · author metadata “Shreya Patra”`
- Note: 203.0.113.0/24 is TEST-NET-3 and 10.10.20.15 is RFC 1918 — both non-routable by design. These indicators are
- synthetic and safe to publish.
- **Flag format: BREACH{...}:** Page 7

## Pitfalls and Lessons

G **Stage 5 has a typo in the artifact.** The hex decodes to `p3rs1st1st3nc3` with `1st` repeated, but the answer key holds the correct spelling `p3rs1st3nc3`. When a faithfully decoded flag is rejected, re-read it as English before assuming the decode is wrong.

G **Do not trust grep against a compressed VBA stream.** Running `grep -a 'BREACH{' Invoice_8841.doc` returns the flag twice, and the copy inside `Macros/VBA/Module1` reads `3num3r@4t10n`. That `@` (0x40) is an MS-OVBA compression *flag byte* interleaved into the token stream, not flag content. Decompressing the module properly resolves it to `3num3r4t10n`.

G **Enumerate every macro procedure.** The flag lives in `ShowVersion()`, which is never invoked, while `Document_Open()` is a deliberate decoy. Triage that stops at the first `Shell` call misses it.

G **Respect encoding order.** Stage 3 is base64 then UTF-16LE; Stage 4 is base64 then XOR. Reversing either order yields garbage and tends to send people hunting for a cipher that is not there.

G **Keep the session cookie.** The portal tracks progress server-side. Five independent requests without a shared cookie jar each report success but never assemble into the completion state.

G **The stage numbers are given, not guessed.** Three artifacts declare their stage in a header comment, which pins the remaining two by elimination.

## Defensive Takeaways

G **Alert on Office spawning interpreters.** A `WINWORD.EXE -> powershell.exe` parent/child relationship has almost no legitimate use and would have caught this chain three seconds after the document was opened.

G **Enforce DMARC.** The lure failed SPF, DKIM and DMARC simultaneously; a `p=reject` policy stops the intrusion at delivery.

G **Block macros from the internet.** Mark-of-the-Web enforcement on downloaded Office documents neutralises the `AutoOpen()` execution path entirely.

G **Monitor HKCU Run keys.** User-writable autorun locations need no privileges and remain the cheapest persistence available; Sysmon EID 13 coverage here is high value and low noise.

G **Hunt on beacon regularity.** Fixed ~30s intervals to a single URI with a hand-rolled User-Agent is a strong behavioural signature, independent of whatever payload encoding is in use.

G **Log PowerShell properly.** Script Block Logging (EID 4104) would have captured the decoded `-enc` payload, exposing the C2 configuration without any offline decoding work.

- Writeup prepared from the artifact bundle and verification portal. All payloads in the challenge are defanged by the author; no
- code was executed and no callbacks were made during analysis. Tooling: `python`, `oletools/olevba`, `olefile`, `base64`,
- `xxd`, `curl`.
- **Flag format: BREACH{...}:** Page 8
