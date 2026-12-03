- **DEAD REGISTER:** OT / ICS · Modbus TCP · CTF write-up

| Category | OT / ICS | Points | 150 |
|---|---|---|---|
| **Difficulty** | Medium | **Author** | Atlee |
| **Protocol** | Modbus TCP (port 502) | **Case FLAG** | NRWA-IR-26-0418 |

<p class="flag"><span>Flag</span><code>BREACH{dead_register_memory}</code></p>

## 1. Executive summary

The capture contains a single malicious Modbus transaction hidden among six minutes of routine HMI polling. At **03:17:18 UTC** the engineering workstation `10.40.10.100` issued one **Write Multiple Registers** (function code 16) to the PLC, targeting 14 consecutive holding registers that the vendor documentation marks *RESERVED / DIAGNOSTIC*. The 28 bytes written are ASCII text, two characters per 16-bit register. The PLC acknowledged the write.

No process variable was touched, which is exactly why the incident looked benign: the plant stayed within operating limits and the operator reported no configuration change. The PLC configuration *was* modified — just in registers that nothing reads.

## 2. Evidence provided

| File | Size | What it contributes |
|---|---|---|
| `plc_capture.pcapng` | 38,612 B | The traffic. 376 TCP packets, all Modbus TCP on port 502. Register map. Names the RESERVED/DIAGNOSTIC block **and** states the |
| `plc_config.txt` | — addressing convention — both are needed. |  |
| `maintenance.log` | — | Timeline. Two WARN lines bracket the moment of the write. |
| `incident_report.txt` | — | The misdirection: "operations within limits", "not intentionally modified". |
| `README.txt` | — | Flag format `BREACH{...}`. |

## 3. Step 1 — Profile the capture

No `tshark` was available, so the pcapng was parsed directly in Python (block walk -> Ethernet -> IPv4 -> TCP -> Modbus MBAP). The first useful move is not to read packets but to count them per host:

```
== conversations ==                      == requests by source / function code ==
10.40.10.20  -> 10.40.10.50   186         10.40.10.20   fc=3   Read Holding Regs     84
10.40.10.50  -> 10.40.10.20   186         10.40.10.20   fc=4   Read Input Regs       84
10.40.10.100 -> 10.40.10.50     3         10.40.10.20   fc=6   Write Single Reg      16
10.40.10.50  -> 10.40.10.100    1         10.40.10.20   fc=16  Write Multiple Regs    2
                                          10.40.10.100  fc=16  Write Multiple Regs    1
```

> Host and function-code distribution across the whole capture.

That is the whole challenge in one table. The HMI `10.40.10.20` accounts for 372 of 376 packets — a steady 2-second read/write poll. The engineering station appears **exactly once**, and its one transaction is a write. Capture span is 03:11:00.000 to 03:17:18.439 UTC, so the suspicious write is the final transaction recorded.

- **NRWA-IR-26-0418 · PLC NR-X400-07:** Page 1
- **DEAD REGISTER:** OT / ICS · Modbus TCP · CTF write-up

### Correlating with the journal

The maintenance log explains who, and flags the access as irregular on its own:

```
03:16:49 WARN Engineering workstation connected outside normal
             maintenance procedure
03:17:06 WARN Diagnostic session opened by user svc-maint
03:17:18      <-- the FC16 write (from the capture; not logged)
03:17:31 INFO PLC heartbeat normal; process values unchanged
```

The `03:17:31` heartbeat is consistent with the write while being no evidence against it — a heartbeat that samples process values cannot see a write to registers that hold none. Note also that the write itself produced **no log entry**.

## 4. Step 2 — Decode the write

The three request packets from the engineering station:

```
#372  03:17:18.421  10.40.10.100:49832 -> 10.40.10.50:502   len 21
      14880000002301100074000e1c4252454143487b64      .....#...t...BREACH{d
#373  03:17:18.423  10.40.10.100:49832 -> 10.40.10.50:502   len  8
      6561645f72656769                                ead_regi
#374  03:17:18.425  10.40.10.100:49832 -> 10.40.10.50:502   len 12
      737465725f6d656d6f72797d                        ster_memory}
#375  03:17:18.439  10.40.10.50:502 -> 10.40.10.100:49832   len 12
      14880000000601100074000e                        .........t..
```

> The complete exchange — request split over three segments, plus the PLC’s reply.

### Dissecting the reassembled request

| Field | Bytes | Value | Meaning |
|---|---|---|---|
| Transaction ID | `1488` | `0x1488` | Matches the reply — same transaction |
| Protocol ID | `0000` | `0` | Modbus |
| Length | `0023` | `35` | Verifies: 1+1+2+2+1+28 = 35 |
| Unit ID | `01` | `1` | Matches configured unit |
| Function code | `10` | `16` | Write Multiple Registers |
| Start address | `0074` | `116` | Zero-based offset -> reference **40117** |
| Quantity | `000e` | `14` | Registers 40117–40130 |
| Byte count | `1c` | `28` | 14 x 2 bytes, all present |
| Payload | `4252...` | `28 B` | ASCII, big-endian within each register |

The reply `1488 0000 0006 01 10 0074 000e` echoes the function code as `0x10` — the exception bit `0x80` is clear, so this was **not** rejected. The write succeeded.

## 5. The two things that make this “medium”

### (a) Offset 116 is not register 40116

A write to offset `0x0074` = 116 is easy to misread as reference 40116, which lands outside the reserved block and makes the finding look unremarkable. The configuration file states the convention explicitly:

```
Register numbering: traditional Modbus reference notation; packet
addresses are zero-based offsets from the corresponding table base.
```

- **NRWA-IR-26-0418 · PLC NR-X400-07:** Page 2
- **DEAD REGISTER:** OT / ICS · Modbus TCP · CTF write-up

Holding registers use base `40001`, so offset 116 maps to `40001 + 116 = 40117`, and 14 registers cover **40117–40130** — precisely the block documented as *RESERVED / DIAGNOSTIC — Vendor service area*, no more and no less. The alignment is exact, which confirms the reading.

### (b) The payload is split across three TCP segments

The request was sent as 21 + 8 + 12 bytes. Inspecting packets individually — the default in most tooling without “follow stream” — yields only the teasing fragment `BREACH{d`. The remaining 20 bytes sit in two packets that carry no MBAP header at all, which is why a naive per-packet parser reports their first byte as a bogus function code (105, 109 — in fact the ASCII of `i` and `m`). Reassembling the TCP stream before parsing is mandatory.

## 6. Register-by-register decode

| Reference | Word | ASCII | Reference | Word | ASCII |
|---|---|---|---|---|---|
| `40117` | `0x4252` | `BR` | `40124` | `0x6769` | `gi` |
| `40118` | `0x4541` | `EA` | `40125` | `0x7374` | `st` |
| `40119` | `0x4348` | `CH` | `40126` | `0x6572` | `er` |
| `40120` | `0x7b64` | `{d` | `40127` | `0x5f6d` | `_m` |
| `40121` | `0x6561` | `ea` | `40128` | `0x656d` | `em` |
| `40122` | `0x645f` | `d_` | `40129` | `0x6f72` | `or` |
| `40123` | `0x7265` | `re` | `40130` | `0x797d` | `y}` |

> Each 16-bit holding register carries two ASCII characters, high byte first.

Concatenating the 14 words gives the 28-byte string:

<p class="flag"><span>Flag</span><code>BREACH{dead_register_memory}</code></p>

## 7. Why the rest of the traffic is a red herring

The HMI also writes, 18 times, so “a write happened” is not by itself the anomaly. Every HMI write lands on a documented control register:

| Source | FC | Offset | Reference | Documented purpose | Verdict |
|---|---|---|---|---|---|
| `10.40.10.20` | `6` | `20` | `40021` | Pump A start/stop command | Expected |
| `10.40.10.20` | `6` | `21` | `40022` | Pump A operating mode | Expected |
| `10.40.10.20` | `6` | `30` | `40031` | Dosing skid enable | Expected |
| `10.40.10.20` | `6` | `31` | `40032` | Dosing skid rate | Expected |
| `10.40.10.20` | `6` | `100` | `40101` | Valve position command | Expected |
| `10.40.10.20` | `6` | `101` | `40102` | Valve feedback trim | Expected |
| `10.40.10.20` | `16` | `20` | `40021` | Pump A block write | Expected |
| `10.40.10.20` | `16` | `30` | `40031` | Dosing skid block write | Expected |
| `10.40.10.100` | `16` | `116` | `40117` | **RESERVED / DIAGNOSTIC** | **Anomalous** |

The HMI writes correspond to the pump calibration, valve feedback test and dosing skid inspection recorded in the journal — consistent, documented, attributable. The engineering-station write is the only one with no logged counterpart and the only one aimed at a register with no process meaning.

- **NRWA-IR-26-0418 · PLC NR-X400-07:** Page 3
- **DEAD REGISTER:** OT / ICS · Modbus TCP · CTF write-up

## 8. OT takeaways

•

**Unused address space is an exfiltration and staging channel.** Vendor-reserved registers are writable, rarely monitored and absent from HMI screens and historian tags — ideal covert storage. Alarm on writes to any register that is not in the engineering register map, not only on out-of-range values in live ones.

•

**“Process values unchanged” is not “nothing happened.”** Integrity monitoring keyed to process variables cannot see configuration-space writes. The incident note’s conclusion that the PLC “was not intentionally modified” was drawn from the wrong telemetry.

•

**The PLC authenticated nothing.** Modbus TCP has no authentication or integrity protection; the write was accepted purely because it was well-formed. Only network position controls who may issue it — hence the value of segmenting the engineering workstation and enforcing read-only access outside change windows.

•

**The log recorded the session, not the action.** Two WARN lines noted the connection and the diagnostic session, but no entry describes the write. Device-level audit of write operations — or passive protocol monitoring on the segment — would have captured it.

•

**Parse streams, not packets.** Request-splitting across TCP segments is enough to defeat per-packet inspection. Any Modbus detection must reassemble before it dissects.

## Appendix — Minimal solve script

Given the reassembled engineering-station stream, the decode is four lines. `scapy` is used here for brevity; the original analysis used a hand-rolled pcapng walker, since neither scapy nor tshark was present.

```
from scapy.all import rdpcap, IP, TCP, Raw
import struct
pkts = rdpcap('plc_capture.pcapng')
stream = b''.join(bytes(p[Raw]) for p in pkts
                  if p.haslayer(Raw) and p[IP].src == '10.40.10.100'
                  and p[TCP].dport == 502)          # reassemble FIRST
tid, proto, ln, unit, fc = struct.unpack('>HHHBB', stream[:8])
addr, qty = struct.unpack('>HH', stream[8:12])
bc        = stream[12]
data      = stream[13:13 + bc]
assert fc == 16 and ln == 7 + bc                    # Write Multiple Registers
print('registers %d-%d' % (40001 + addr, 40001 + addr + qty - 1))
print(data.decode())                                # BREACH{dead_register_memory}
```

- Flag: `BREACH{dead_register_memory}` — 28 ASCII bytes recovered from holding registers 40117–40130 of PLC
- NR-X400-07, written by 10.40.10.100 at 2026-04-18 03:17:18.421 UTC and acknowledged by the PLC.
- **NRWA-IR-26-0418 · PLC NR-X400-07:** Page 4
