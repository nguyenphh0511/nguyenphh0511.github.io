## 1. The challenge

We are given a README describing a fictional 8-bit CPU and five raw-bytecode programs. The machine has three registers (**R0**, **R1**, **R2**) and 256 bytes of RAM. Before the first instruction R0 holds the input byte, R1 = R2 = 0, and RAM is all zeros.

The README never documents the instruction set. It only gives four program/input/output triples and asks us to:

- run `challenge.bin` with input `0x2a`;
- read `RAM[0x40..0x43]` after the machine halts;
- submit those four bytes as eight lowercase hex digits.

So the real task is **recovering an undocumented ISA from worked examples**, then writing an emulator for it.

## Supplied examples

| Program | Input | Output (R0 at halt) |
|---|---|---|
| `kront.bin` | `2a` | `4a` |
| `vexx.bin` | `00` | `00` |
| `vexx.bin` | `01` | `c3` |
| `blip.bin` | `2a` | `7e` |
| `snok.bin` | `ff` | `55` |

**Note:** `vexx.bin` was missing from my download, so the ISA had to be recovered from the remaining three programs. Section 6 shows why that turned out not to matter.

## 2. First look at the bytecode

The example programs are tiny, which is exactly what makes this solvable by hand:

```
kront.bin (19 bytes)
  50 30 01 07 60 30 10 01 50 31 60 30 20 33 61 31 10 01 70
blip.bin  (17 bytes)
  50 30 61 30 11 01 51 31 60 30 10 01 50 32 60 32 70
snok.bin  (12 bytes)
  50 0a 00 aa 50 0b 60 0a 20 aa 70 70
```

Two structural facts jump out immediately:

- All three programs end in `0x70`, and nothing else in the files is `0x70`. That is almost certainly **HALT**.
- Ignoring the trailing `0x70`, all three files have an **even** length. So instructions are **2 bytes** wide, and HALT is 1 byte.

Splitting the first byte into nibbles, the high nibble only ever takes the values 0, 1, 2, 5, 6, 7 — a plausible opcode field — while the low nibble is always 0, 1 or 2, which matches the three registers exactly. That gives the working hypothesis: **opcode in the high nibble, register in the low nibble, one operand byte**.

Paper CPU - cruXipher 2026 - page 1

## 3. Deriving the opcodes

## 3.1 snok.bin pins down store, load and xor

`snok.bin` is the shortest program and maps `ff` to `55`. Note that `0xff XOR 0xaa = 0x55`, and `0xaa` appears literally in the bytecode twice. Reading it as `5r=STORE`, `6r=LOAD`, `0r=MOV imm`, `2r=XOR imm`:

```
50 0a   RAM[0x0a] = R0      ; = 0xff  (the input)
00 aa   R0 = 0xaa
50 0b   RAM[0x0b] = R0      ; = 0xaa
60 0a   R0 = RAM[0x0a]      ; = 0xff
20 aa   R0 ^= 0xaa          ; = 0x55   <-- matches the expected output
70      HALT
```

## 3.2 blip.bin pins down ADD, and proves its operand is a register

The only unexplained opcode left in `blip.bin` is `1r`. The question is whether its operand is an immediate or a register index. Both readings are tested against `2a -> 7e`:

```
50 30   RAM[0x30] = R0      ; = 0x2a
61 30   R1 = RAM[0x30]      ; = 0x2a
11 01   R1 += R1            ; = 0x54    (register operand)
51 31   RAM[0x31] = R1
60 30   R0 = RAM[0x30]      ; = 0x2a
10 01   R0 += R1            ; = 0x7e    <-- matches
50 32   RAM[0x32] = R0
60 32   R0 = RAM[0x32]
70      HALT
```

Read as an immediate, `11 01` would give `R1 = 0x2a + 1 = 0x2b` and the final result would be `0x55`, not `0x7e`. So `1r s` **is** `Rr += Rs` with a register operand. `kront.bin` confirms the same model independently: `(0x2a XOR 0x33) + (0x2a + 0x07) = 0x19 + 0x31 = 0x4a`.

## 3.3 The recovered instruction set

| Encoding | Operand | Semantics |
|---|---|---|
| `0r ii` | immediate | Rr = ii |
| `1r s` | register | Rr = (Rr + Rs) & 0xff |
| `2r ii` | immediate | Rr = Rr ^ ii |
| `3r s` | register | Rr = Rs (copy - see section 6) |
| `4r oo` | signed rel | if Rr != 0: jump by oo |
| `5r aa` | address | RAM\[aa\] = Rr |
| `6r aa` | address | Rr = RAM\[aa\] |
| `70` | - | HALT (1 byte) |

Opcodes 3 and 4 do not appear in any of the three example programs I had. They were recovered from `challenge.bin` itself, by structural reasoning — that is the interesting part of this challenge.

## 4. Disassembling challenge.bin

`challenge.bin` is 121 bytes = 60 two-byte instructions plus the trailing HALT, which confirms the 2-byte alignment holds here too.

```
0x00  50 40   RAM[0x40] = R0        ; state0 = input
0x02  31 00   R1 = R0
0x04  51 41   RAM[0x41] = R1        ; state1 = input
0x06  32 00   R2 = R0
```

Paper CPU - cruXipher 2026 - page 2

```
0x08  52 42   RAM[0x42] = R2        ; state2 = input
0x0a  61 40   R1 = RAM[0x40]
0x0c  21 3c   R1 ^= 0x3c
0x0e  62 41   R2 = RAM[0x41]
0x10  12 01   R2 += R1
0x12  52 43   RAM[0x43] = R2
0x14  31 00   R1 = R0
0x16  30 01   R0 = R1               ; loop counter = input
0x18  02 6d   R2 = 0x6d             ; <-- LOOP 1 head
0x1a  11 02   R1 += R2
0x1c  21 2c   R1 ^= 0x2c
0x1e  12 01   R2 += R1
0x20  22 17   R2 ^= 0x17
0x22  51 21   RAM[0x21] = R1
0x24  02 ff   R2 = 0xff
0x26  10 02   R0 += R2              ; R0 += 0xff  ==  R0 -= 1
0x28  61 21   R1 = RAM[0x21]
0x2a  32 01   R2 = R1
0x2c  40 02   jump-if-R0 by +2      ; no-op (see 5.1)
0x2e  40 ea   jump-if-R0 by -22     ; back to 0x18
0x30  60 43   R0 = RAM[0x43]
0x32  11 00   R1 += R0
0x34  21 b2   R1 ^= 0xb2
0x36  51 44   RAM[0x44] = R1
0x38  60 44   R0 = RAM[0x44]
0x3a  62 42   R2 = RAM[0x42]
0x3c  10 02   R0 += R2
0x3e  61 44   R1 = RAM[0x44]
0x40  02 40   R2 = 0x40             ; <-- LOOP 2 head
0x42  11 00   R1 += R0
0x44  21 4b   R1 ^= 0x4b
0x46  12 01   R2 += R1
0x48  22 5c   R2 ^= 0x5c
0x4a  51 22   RAM[0x22] = R1
0x4c  02 ff   R2 = 0xff
0x4e  10 02   R0 -= 1
0x50  61 22   R1 = RAM[0x22]
0x52  40 02   jump-if-R0 by +2      ; no-op
0x54  40 ec   jump-if-R0 by -20     ; back to 0x40
0x56  60 40   R0 = RAM[0x40]
0x58  20 6e   R0 ^= 0x6e
0x5a  50 40   RAM[0x40] = R0        ; final state0
0x5c  61 41   R1 = RAM[0x41]
0x5e  11 02   R1 += R2
0x60  21 7f   R1 ^= 0x7f
0x62  51 41   RAM[0x41] = R1        ; final state1
0x64  62 42   R2 = RAM[0x42]
0x66  12 00   R2 += R0
0x68  22 88   R2 ^= 0x88
0x6a  52 42   RAM[0x42] = R2        ; final state2
0x6c  60 40   R0 = RAM[0x40]
0x6e  61 41   R1 = RAM[0x41]
0x70  10 01   R0 += R1
0x72  62 42   R2 = RAM[0x42]
0x74  10 02   R0 += R2
0x76  50 43   RAM[0x43] = R0        ; final state3 = sum of the other three
0x78  70      HALT
```

## 5. Working out the jump instruction

Opcode 4 is the only genuinely tricky part. It appears twice, and both times as the same four-byte pattern:

```
0x2c:  40 02  40 ea          0x52:  40 02  40 ec
```

## 5.1 Why the naive reading fails

Paper CPU - cruXipher 2026 - page 3

The obvious reading is the classic *skip-and-jump* idiom: a conditional jump of +2 that hops over a 2-byte unconditional jump backwards. With offsets relative to the **next** instruction, `40 ea` at 0x2e targets `0x30 - 22 = 0x1a` and `40 ec` at 0x54 targets `0x56 - 20 = 0x42` — both plausible loop heads. The problem is that the two instructions are **byte-for-byte identical**, so they cannot be one conditional and one unconditional jump.

Worse, every single-condition reading collapses the loop. Writing the pair as *C(+2)* then *C(-22)* with offsets relative to the next instruction:

- if C is *R0 == 0*: when R0 = 0 the first jump lands on 0x30; otherwise the second is not taken and we fall through to 0x30.
- if C is *R0 != 0*: when R0 != 0 the first jump lands on 0x30; otherwise the second is not taken and we fall through to 0x30.
- if C is *always*: the first jump lands on 0x30.

In **all three cases** control reaches 0x30 after a single pass. The loop body would execute exactly once and roughly a third of a 121-byte program would be dead code — not how this challenge is built.

## 5.2 The reading that works

The resolution is that the offset is relative to the **start of the jump instruction**, not to the next one, and opcode 4 is a plain **jump-if-not-zero**. Under that rule:

| Instruction | Target | Effect |
|---|---|---|
| `0x2c: 40 02` | `0x2c + 2 = 0x2e` | the next instruction anyway - a no-op |
| `0x2e: 40 ea` | `0x2e - 22 = 0x18` | loop 1 head |
| `0x52: 40 02` | `0x52 + 2 = 0x54` | a no-op |
| `0x54: 40 ec` | `0x54 - 20 = 0x40` | loop 2 head |

Both backward jumps land **exactly** on a `MOV R2, imm` instruction (`02 6d` at 0x18 and `02 40` at 0x40). Two independent offsets both landing precisely on an instruction boundary that reads as a loop header is not a coincidence — this is the intended semantics. The `40 02` instructions are simply padding, consistent with the rest of the program, which is full of deliberately redundant store/reload pairs such as `51 21 … 61 21`.

With this model, loop 1 reduces to `R1 = (R1 + 0x6d) ^ 0x2c` repeated *input* times, and loop 2 to `R1 = (R1 + R0) ^ 0x4b` with R0 counting down — two real mixing loops.

## 6. Working out opcode 3 (and why the ambiguity is harmless)

Opcode 3 also never appears in the available examples. The two serious candidates are **register copy** (`Rr = Rs`) and **register subtract** (`Rr -= Rs`). Three arguments settle it:

- **The program has no other way to copy a register.** Opcodes 0 and 2 take immediates; opcode 1 only adds. Without a copy instruction the ISA cannot move a value between registers at all.
- **The program decrements with** `MOV R2, 0xff; ADD R0, R2`**.** If a subtract existed, the generator would have used it somewhere — it never does.
- **The loop counter only makes sense under the copy reading.** With `3r s = Rr = Rs`, the pair at 0x14/0x16 sets `R0 = input`, so loop 1 runs `0x2a` = 42 times — the iteration count is driven by the input, exactly as a challenge keyed on a specific input byte should be. Under the subtract reading the counter becomes `0x3e`, unrelated to the input.

Paper CPU - cruXipher 2026 - page 4

Running the emulator with the counter instrumented confirms it: **loop 1 takes 41 back-edges, i.e. 42 iterations**, matching the input byte exactly.

Finally, the ambiguity was quantified rather than assumed. Sweeping six candidate semantics for opcode 3 against three jump models and two offset bases gives:

- **Opcode 3 read as:** **RAM\[0x40..0x43\]**
- **copy / or / xor / reverse-subtract:** `4456e680`
- **subtract:** `44aa9280`
- **and:** `4480cc90`

Four of the six readings — including every plausible one — converge on the same answer, because R1 and R2 are both zero at the two initialisation sites where the opcode's exact behaviour would otherwise matter. The jump semantics turn out not to affect `RAM[0x40..0x43]` at all: every jump variant produces `4456e680`, and only the degenerate *unconditional-jump-relative-to-instruction-start* reading fails to halt.

## 7. The emulator

The whole machine is about thirty lines of Python:

```
def run(prog, inp):
    R = [inp, 0, 0]
    RAM = [0] * 256
    pc = 0
    while 0 <= pc < len(prog):
        start = pc
        op = prog[pc]; pc += 1
        hi, lo = op >> 4, op & 0xf
        if hi == 7:                       # HALT
            break
        a = prog[pc]; pc += 1
        if   hi == 0: R[lo] = a                      # MOV imm
        elif hi == 1: R[lo] = (R[lo] + R[a]) & 0xff  # ADD reg
        elif hi == 2: R[lo] ^= a                     # XOR imm
        elif hi == 3: R[lo] = R[a]                   # MOV reg
        elif hi == 4:                                # JNZ rel
            off = a - 256 if a > 127 else a
            if R[lo] != 0:
                pc = start + off
        elif hi == 5: RAM[a] = R[lo]                 # STORE
        elif hi == 6: R[lo] = RAM[a]                 # LOAD
    return R, RAM
prog = list(open('challenge.bin', 'rb').read())
_, RAM = run(prog, 0x2a)
print(''.join('%02x' % RAM[x] for x in range(0x40, 0x44)))
```

Validation against the three available examples passes:

| Program | Input | Expected | Emulated |
|---|---|---|---|
| `kront.bin` | `2a` | `4a` | `4a OK` |
| `blip.bin` | `2a` | `7e` | `7e OK` |
| `snok.bin` | `ff` | `55` Paper CPU - cruXipher 2026 - page 5 | `55 OK` |

## 8. Result

Running `challenge.bin` with input `0x2a` and reading the four state bytes:

| Address | Value | Derivation |
|---|---|---|
| `RAM[0x40]` | `44` | `0x2a ^ 0x6e` |
| `RAM[0x41]` | `56` | `(state1 + R2) ^ 0x7f` |
| `RAM[0x42]` | `e6` | `(state2 + state0) ^ 0x88` |
| `RAM[0x43]` | `80` | `(0x44 + 0x56 + 0xe6) & 0xff` |

<p class="flag"><span>Flag</span><code>cruXipher{4456e680}</code></p>

## 9. Takeaways

- **Even-length files plus a unique trailing byte** give you instruction width and the halt opcode before you decode anything else.
- **Nibble-split the opcode byte early.** A low nibble that never exceeds the register count is a strong hint about the encoding.
- **Test immediate-vs-register operand readings numerically.** One example with a known output usually eliminates one of them outright.
- **When a jump reading makes a third of the program dead, the reading is wrong.** Here, trying the offset base relative to the instruction start instead of the next instruction made both back-edges land exactly on loop headers.
- **Quantify ambiguity instead of guessing.** Sweeping every candidate semantics showed that four of six readings agree, which turns a guess into a result with a known blast radius.

Paper CPU - cruXipher 2026 - page 6
