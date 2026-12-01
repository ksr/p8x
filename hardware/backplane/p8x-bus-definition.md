# P8X Bus Definition — Rev C3

This document is the authoritative human-readable description of the P8X backplane
bus. The machine-authoritative source is the `busnet()` function in
`generators/gen_eagle.py`; the PDF rendering of this same table is generated
by `generators/gen_bus_pdf.py`. When any conflict exists, trust the generator code.

---

## 1. Physical Interface

| Item | Spec |
|---|---|
| Connector | DIN 41612, 96-pin, 3 rows (A / B / C), 32 pins per row |
| Backplane | 8 slots, 28 mm pitch (KiCad build) |
| Card edge | Male right-angle DIN 41612; row A nearest board surface |
| Mating orientation | VERIFY against physical connectors before first fab |

Rows A and C carry signals. Row B is mostly ground guard between them, but B3–B26
now **alternate**: the odd pins (B3,B5,…,B25) stay GND (a guard between each
signal pair), and the even pins (B4,B6,…,B26) are **spare bus lines SPARE12–SPARE23**
— routed slot-to-slot so they can be used later without re-spinning the backplane.
B27 (CLRC), B28 (BSEL), B29 (IRQ) and B30 (SPARE11) are unchanged.

---

## 2. Pin Map

Pins 1–2 are power; pins 31–32 are ground. Signals occupy pins 3–30.

| Pin | Row A | Row B | Row C |
|-----|-------|-------|-------|
| 1 | +5V | +5V | +5V |
| 2 | +5V | +5V | +5V |
| 3 | D0 | GND | A0 |
| 4 | D1 | SPARE12 | A1 |
| 5 | D2 | GND | A2 |
| 6 | D3 | SPARE13 | A3 |
| 7 | D4 | GND | A4 |
| 8 | D5 | SPARE14 | A5 |
| 9 | D6 | GND | A6 |
| 10 | D7 | SPARE15 | A7 |
| 11 | -RES | GND | A8 |
| 12 | DOE0 | SPARE16 | A9 |
| 13 | DOE1 | GND | A10 |
| 14 | DOE2 | SPARE17 | A11 |
| 15 | DOE3 | GND | A12 |
| 16 | DLD0 | SPARE18 | A13 |
| 17 | DLD1 | GND | A14 |
| 18 | DLD2 | SPARE19 | A15 |
| 19 | DLD3 | GND | ALUS0 |
| 20 | PSEL0 | SPARE20 | ALUS1 |
| 21 | PSEL1 | GND | ALUS2 |
| 22 | PINC | SPARE21 | ALUS3 |
| 23 | PDEC | GND | ALUM |
| 24 | CLK | SPARE22 | CIN |
| 25 | CLKB | GND | SH0 |
| 26 | LDF | SPARE23 | SH1 |
| 27 | FC | CLRC | PSEL2 |
| 28 | FZ | BSEL | LDZN |
| 29 | FN | IRQ | SHCIN |
| 30 | FV | SPARE11 | SETC |
| 31 | GND | GND | GND |
| 32 | GND | GND | GND |

**Notes:**
- A27–A30 were reallocated from SPARE0–3 to flag lines FC/FZ/FN/FV (rev C2).
  SPARE numbering therefore starts at 4. There are no SPARE0–3.
- B3–B26 alternate: odd pins = GND (ground guard between signal pairs), even
  pins = SPARE12–SPARE23 (12 spare bus lines, routed slot-to-slot for future use
  without a backplane re-spin).
- rev C3 allocated the rev-B control signals: C27–C30 = PSEL2/LDZN/SHCIN/SETC
  (were SPARE4–7) and B27 = CLRC (was SPARE8). rev C added B28 = BSEL (ALU
  B-input mux select, was SPARE9). rev C also took B29 = IRQ (interrupt request,
  was SPARE10); SPARE11 remains on B30.

---

## 3. Signal Descriptions

### 3.1 Data Bus — D0–D7

8-bit bidirectional data bus. At all times, exactly **one** card drives it or
it is idle (high via backplane pull-up RN1, 10 kΩ × 8). The driving card is
selected by the one-hot DOE field decode. Never drive D0–D7 from a bare
output; always use a tri-state buffer enabled by the card's assigned DOE code.

### 3.2 Address Bus — A0–A15

16-bit address bus, input-only to every card except the register bank. The
address is always driven by one of the 16-bit pointer registers (74169
counters) selected by PSEL0–2:

| PSEL2 | PSEL1 | PSEL0 | Pointer | Role |
|-------|-------|-------|---------|------|
| 0 | 0 | 0 | P0 | Program Counter (PC) |
| 0 | 0 | 1 | P1 | General-purpose pointer |
| 0 | 1 | 0 | P2 | General-purpose pointer |
| 0 | 1 | 1 | P3 | Stack Pointer (SP) — empty-descending |
| 1 | 0 | 0 | PT | Hidden microcode scratch pointer (absolute addressing) |
| 1 | 0 | 1 | PT2 | Second hidden scratch pointer, the `MOVW` write cursor (regbank rev D) |

PT and PT2 are microcode-only, not programmer-visible; codes 6 and 7 are unused.

### 3.3 DOE — Data Output Enable (4-bit field, A12–A15)

Selects which resource drives D0–D7 this microcycle. One-hot decoded per card
(74138). The field is 4 bits; codes 10–15 are reserved.

| Code | Bus Source |
|------|-----------|
| 0 | Idle (bus released; backplane pull-up holds high) |
| 1 | A register |
| 2 | B register |
| 3 | T (hidden temp) |
| 4 | T2 (hidden temp) |
| 5 | ALU result (via shifter) |
| 6 | FLAGS register |
| 7 | MEM read (memory or I/O, from addressed location) |
| 8 | PTRL — selected pointer, low byte |
| 9 | PTRH — selected pointer, high byte |
| 10–15 | Reserved |

### 3.4 DLD — Data LoaD (4-bit field, A16–A19)

Selects which register or destination latches D0–D7 on the rising CLK edge
(or issues a write strobe for MEMW). One-hot decoded per card (74138). Codes
10–15 are reserved.

| Code | Destination |
|------|-------------|
| 0 | None (no load) |
| 1 | A register |
| 2 | B register |
| 3 | T (hidden temp) |
| 4 | T2 (hidden temp) |
| 5 | FLAGS (restore from bus — not a computed flag update) |
| 6 | IR (instruction register) |
| 7 | MEMW — write strobe (memory or I/O) |
| 8 | PTRL — load selected pointer low byte |
| 9 | PTRH — load selected pointer high byte |
| 10–15 | Reserved |

### 3.5 Pointer Control — PSEL0–2, PINC, PDEC

| Signal | Description |
|--------|-------------|
| PSEL0, PSEL1, PSEL2 | Select which pointer (P0–P3, PT, PT2) drives the address bus and is the target of PINC/PDEC/PTRL/PTRH operations |
| PINC | Increment the selected pointer after this microcycle |
| PDEC | Decrement the selected pointer after this microcycle |

### 3.6 ALU Control — ALUS0–3, ALUM, CIN

These lines connect the control card's microcode ROM output directly to the
74181 ALU on the ALU card.

| Signal | Description |
|--------|-------------|
| ALUS0–3 | 74181 function select (S0–S3) — selects one of 16 arithmetic/logic operations |
| ALUM | 74181 mode: 0 = arithmetic, 1 = logic |
| CIN | Carry input to 74181 (Cn pin, **active-low** — CIN=1 means carry-in=0) |

### 3.7 Shift Control — SH0, SH1

| Signal | Description |
|--------|-------------|
| SH0 | Shift left: rotate ALU result one bit left before presenting to data bus |
| SH1 | Shift right: rotate ALU result one bit right before presenting to data bus |

Only one of SH0/SH1 should be asserted at a time. Both zero = pass-through.

### 3.8 Flag Lines — FC, FZ, FN, FV (formerly SPARE0–3)

Four flag bits driven by the ALU card to the control card's condition
multiplexer. Allocated from what was SPARE0–3 in rev C1.

| Signal | Flag | Polarity |
|--------|------|----------|
| FC | Carry | Active-high — 1 = carry out (ADD) / A≥B (SUB/CMP). See note below. |
| FZ | Zero | Active-high — 1 when ALU result is all-zeros |
| FN | Negative | Active-high — 1 when bit 7 of ALU result is set |
| FV | Overflow | Active-high — signed overflow (rev C), sign-bit method on the ALU card (U34/U35) |

**C flag polarity note:** the 74181 Cn+4 pin is active-low (it asserts low on
carry). Since rev B the ALU card inverts it (a U25 NAND, net `CFLGI`) before the
C-flag source mux, so FC is the conventional carry: FC=1 means carry out. The
microcode, emulator, monitor and FPGA RTL all use this sense. (Rev A latched the
raw pin, FC=1 meaning no carry; V was hardwired 0 until rev C.)

### 3.9 Clock — CLK, CLKB

| Signal | Description |
|--------|-------------|
| CLK | System clock. Registers and IR latch on the **rising edge**. |
| CLKB | Complement of CLK. Write strobes (MEMW) are gated with CLKB so address/data settle in the first half-cycle and the write strobe fires in the second. |

CLK and CLKB receive special layout treatment: guard traces on each side on
the backplane; optionally a 33 Ω series resistor at the driver on the control
card. AC termination footprints (R2/C13, R3/C14: 100 Ω + 150 pF to GND at
the far slot) are provided DNP — populate only if ringing observed on scope.

### 3.10 LDF — Load Flags

When asserted, causes the FLAGS register to latch the ALU result flags (C, Z, N, V)
at the end of the microcycle. This is distinct from DLD=FLAGS (code 5), which
restores FLAGS from the data bus.

### 3.11 -RES — Reset (active-low)

System reset, active-low. Drives all cards to a known state. The control card
generates -RES from the front-panel reset button and power-on RC circuit.

### 3.12 rev-B/C control signals (PSEL2, LDZN, SHCIN, SETC, CLRC, BSEL), IRQ and SPARE11

Allocated from spares in rev C3 (and rev C for BSEL) to carry the rev-B/C
microcode-word additions, all driven by the control card's pipeline latches:

| Signal | Pin | Consumer | Function |
|--------|-----|----------|----------|
| PSEL2 | C27 | Reg-bank | 3rd pointer-select bit (P0–P3, PT scratch=4, PT2 scratch=5 in rev D — MOVW). No new bus line: PSEL is already 3 bits and U33 decodes 5. |
| LDZN | C28 | ALU | Latch Z,N from the data bus on loads (without touching C/V) |
| SHCIN | C29 | ALU | Shifter shift-in = current C flag (rotate through carry) |
| SETC | C30 | ALU | Force C = 1 (SEC) |
| CLRC | B27 | ALU | Force C = 0 (CLC) |
| BSEL | B28 | ALU | ALU B-input mux select: 0 = B register, 1 = T register (microcode word bit 31, pipe U17.Q8; drives ALU-card U32/U33) |
| IRQ | B29 | Control | Maskable interrupt request (rev C, reserved). **Wired-OR, active-low**: cards assert it with **open-drain** drivers (e.g. 74HC07) — the HCT push-pull parts used elsewhere cannot be wire-ORed. The line has no high state of its own, so the backplane provides it: **`R4`, one 10 kΩ pull-up to VCC** (end zone, beside `RN1`). The control-card interrupt controller (DNP footprints U20/U21) samples it; that circuit is not yet built — see BACKLOG. (`-RES`, by contrast, is push-pull driven by the control card and needs no pull.) |

SPARE11 (B30) remains bused across all 8 slots, reserved; no card may use it
without a formal allocation recorded here.

---

## 4. Microcode Word Layout

Each microcode word is 32 bits wide, stored across four 28C64 EEPROMs
(u0.bin–u3.bin, 8 bits each). The ROM address is:

```
A[7:0]  = IR (instruction register)
A[11:8] = microstep (0–15)
A[12]   = condition flag selected by FCOND of the *previous* step (pipeline)
```

Step 0 of every opcode is the fetch cycle: MEM@P0 → IR, P0+.

Layout updated for rev B (3-bit PSEL + new flag/shift control bits):

| Bits | Field | Description |
|------|-------|-------------|
| 3:0 | DOE | Data output enable (see §3.3) |
| 7:4 | DLD | Data load destination (see §3.4) |
| 10:8 | PSEL | Pointer select (3 bits: P0–P3, PT scratch = 4, PT2 scratch = 5) |
| 11 | PINC | Pointer increment |
| 12 | PDEC | Pointer decrement |
| 16:13 | ALUS | ALU function select S0–S3 |
| 17 | ALUM | ALU mode (0=arithmetic, 1=logic) |
| 18 | CIN | Carry input (active-low pin, passed to 74181 Cn) |
| 19 | SH0 | Shift left |
| 20 | SH1 | Shift right |
| 21 | LDF | Load all four flags from the ALU result |
| 24:22 | FCOND | Selects which flag drives A12 for the *next* ROM lookup |
| 25 | URST | Micro-step reset (return to step 0 = next fetch) |
| 26 | HALT | Halt the clock |
| 27 | LDZN | Latch Z,N only, from the loaded byte (loads set flags) |
| 28 | SHCIN | Shifter shift-in = C flag (rotate through carry) |
| 29 | SETC | Force C = 1 |
| 30 | CLRC | Force C = 0 |
| 31 | BSEL | ALU B-input mux select: 0 = B register, 1 = T register |

The C flag is **conventional active-high** in rev B (C=1 = carry-out / A≥B); the
ALU card inverts the raw 74181 Cn+4 pin. SETC/CLRC force the C latch directly.

FCOND encoding (`FC` in `microcode/genucode.py`; the control card's condition mux
inputs): 0=never, 1=always, 2=C, 3=Z, 4=N, 5=V, 6=LT (N^V, signed A<B),
7=LE ((N^V)|Z, signed A≤B). The selected input drives A12.

---

## 5. Memory Map

| Range | Device | Card | Notes |
|-------|--------|------|-------|
| $0000–$17FF | EEPROM (28C64, or low 6 KB of a 28C256) | memory | ROM monitor + BIOS (rev E; BASIC is a disk program) |
| $1800–$FEFF | SRAM (2× 62256) | memory | General RAM (rev E; $1800–$1FFF is a low RAM island) |
| $FF00 | I/O: switches | I/O | Read (`SWITCHES`) |
| $FF02 | I/O: LEDs | LED / I/O | Write (`LEDS`) |
| $FF04–$FF05 | I/O: ACIA (6850) | I/O | `$FF04`=control/status, `$FF05`=data (`ACIAS`/`ACIAD`) |
| $FF06 | device-IRQ model | — | Emulator only: a write asserts a maskable IRQ (`IRQGEN`). On the TTL build the IRQ comes from the planned IRQ-controller card, not a store here. |
| $FF08–$FF09 | I/O: 2nd ACIA | I/O | The Kermit / serial-terminal port (`ACIA2S`/`ACIA2D`) |
| $FF10–$FF17 | CF-IDE | CF | 8-bit True IDE, memory-mapped task file |
| $FF18–$FF1F | CF-IDE drive 1 | CF (rev B) | Second drive's task file on its own header J5 (cf-card rev B, 2026-09-19). Not yet used by the firmware or emulator: both still select drive 1 with the device bit on `$FF10–$FF17` (BACKLOG NEXT, CF drive 1 port base) |
| $FF30–$FF3F | MDU (multiply/divide) | *(FPGA / emulator; no TTL card yet)* | `$FF30–$FF36` low regs + `$FF39–$FF3C` highs; `MDID`=`'M'` |
| $FF50–$FF54 | GL graphics-language port | *(FPGA graphics card / emulator)* | `GLDATA/GLSTAT/GLRB/GLERR/GLID`; `GLID`=`'G'` |
| $FF58–$FF5F | PS/2 keyboard + mouse | **PS/2** (routed in KiCad, not yet fabricated) | `PSADAT/PSAST/PSBDAT/PSBST/PSLINE/PSID`; `PSID`=`'K'`. See [ps2-card/](../ps2-card/README.md). |

$FF20–$FF2F (old graphics device door) and $FF40–$FF4F (old geometry-engine
window) are RETIRED — the single-interface migration made the GL port the one
graphics interface; both windows float `$FF`.

I/O decode: address bits A8–A15 all high ($FFxx). Sub-decoded by a 74138 on each
I/O-bearing card (the I/O card owns `$FF00–$FF0F`; a card at a higher window such
as the PS/2 card adds its own window compare + register decode). The canonical
source for every symbol above is `generators/gen_memmap.py`. Cards must register
their I/O address allocation in this document before building.

---

## 6. Bus Protocol Summary

1. At the start of each microcycle the control card presents DOE, DLD, PSEL,
   PINC, PDEC, ALUS, ALUM, CIN, SH0, SH1, LDF, URST from the microcode ROM.
2. The addressed pointer drives A0–A15.
3. The DOE-selected card tri-states D0–D7 with the appropriate data.
4. On the **rising CLK edge**: the DLD-selected register latches D0–D7; if
   LDF is set, FLAGS latches ALU result flags.
5. If PINC/PDEC: the selected pointer increments/decrements after the clock edge.
6. If URST: the microstep counter resets to 0 (next cycle is a fetch).
7. The FCOND field of this step selects which flag drives A12 for the *next*
   ROM lookup (condition pipeline — the branch decision for the following step).
8. Write cycles (DLD=MEMW): the card uses CLKB as a write strobe so data/address
   are stable before the strobe asserts.

---

## 7. DOE/DLD Code Allocation by Card

| Card | DOE codes used | DLD codes used |
|------|---------------|----------------|
| Register bank | 8 (PTRL), 9 (PTRH) | 8 (PTRL), 9 (PTRH) |
| ALU card | 1 (A), 2 (B), 3 (T), 4 (T2), 5 (ALU result), 6 (FLAGS) | 1 (A), 2 (B), 3 (T), 4 (T2), 5 (FLAGS restore) |
| Control card | — | 6 (IR) |
| Memory / I/O / CF / PS/2 | 7 (MEM read) | 7 (MEMW write) |
| All | 0 (idle) | 0 (none) |

---

## 8. Revision History

| Rev | Date | Change |
|-----|------|--------|
| A | — | Initial bus definition |
| B | — | Signal positions established; B2 tied GND (incompatible with rev C) |
| C | — | Power rearranged: 6×+5V top (A1–C2), 6×GND bottom (A31–C32); row B3–B26 full GND guard |
| C1 | — | SPARE0–3 on A27–A30 |
| C2 | 2026-06 | A27–A30 reallocated to FC/FZ/FN/FV; SPARE8–11 opened on B27–B30; eight official spares (SPARE4–11) |
| C3 | 2026-06 | rev-B control signals allocated: C27–C30 = PSEL2/LDZN/SHCIN/SETC, B27 = CLRC (were SPARE4–8); SPARE9–11 remain on B28–B30 |
| C  | 2026-06 | 2nd ALU-input mux added: B28 = BSEL (was SPARE9), ALU B-side selects B reg / T reg; SPARE10–11 remain on B29–B30 |
| C  | 2026-06 | Interrupt support: B29 = IRQ (was SPARE10); control-card controller provisioned as DNP footprints (U20/U21); SPARE11 remains on B30 |
| C  | 2026-06-19 | Row B even pins B4–B26 become spare bus lines SPARE12–23; the odd pins stay GND guards |
