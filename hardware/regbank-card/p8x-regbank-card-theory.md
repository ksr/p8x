# Register Bank Card — Theory of Operation

The register bank holds the machine's four **16-bit pointer registers** —
P0 (the program counter), P1/P2 (general purpose), P3 (the stack pointer) — plus
a hidden scratch pointer **PT** (PSEL = 4) — and, in rev D, a second scratch
pointer **PT2** (PSEL = 5) for `MOVW` (see the rev-D note in §3.1). It is also the
**address-bus driver**:
the 16-bit address bus is *always* driven by exactly one of these pointers, so the
P8X has no separate memory-address register. The card increments/decrements the
active pointer, loads pointer bytes from the data bus, and can read a pointer byte
back onto the data bus.

> Source of truth: the `# REGISTER BANK CARD` section of
> [`../../generators/gen_eagle.py`](../../generators/gen_eagle.py).

---

## 1. Inputs and outputs

### Inputs (from the backplane)

| Signal | Purpose |
|--------|---------|
| `D0–D7` | byte to load into a pointer's low or high half; also the readback path's tristate source |
| `PSEL0–2` | selects the active pointer (0–3 = P0–P3, 4 = PT, 5 = PT2) |
| `PINC` / `PDEC` | increment / decrement the active pointer this clock |
| `DLD0–3` | data-load field — decoded here to "load pointer low/high" |
| `DOE0–3` | data-output field — decoded here to "drive pointer low/high onto D0–7" |
| `CLK` | counter / latch clock |
| `-RES` | reset — forces P0 (PC) to `$0000` |

### Outputs (to the backplane)

| Signal | Destination | Meaning |
|--------|-------------|---------|
| `A0–A15` | address bus | the active pointer's value (memory + I/O + CF decode it) |
| `D0–D7` | data bus | a selected pointer byte, when the DOE field asks for it (e.g. pushing the PC) |

---

## 2. Block diagram

```
  PSEL0-2 ─► ┌────────────┐ -SEL0..5 (one-hot)
             │U33 74138   ├───────────────┬─────────────┬───────────────┐
             │ SEL decode │                │             │               │
             └────────────┘                ▼             ▼               ▼
                                    ┌──────────┐  ┌──────────┐    ┌──────────────┐
  D0-7 ─load─► ┌──────────────┐     │P0: U1-4  │  │P1: U5-8  │ …  │PT:  U41-44   │
              │load/cnt decode│     │4× 74169  │  │4× 74169  │    │PT2: U45-48   │
  DLD0-3 ─►   │U30 U32 U40 U53│────►│16-bit    │  │16-bit    │    │4× 74169 each │
  PINC/PDEC ─►│U34 U35 U39    │cnt  │ up/down  │  │ up/down  │    └──────┬───────┘
              └──────────────┘ /load└────┬─────┘  └────┬─────┘           │
                                         │PQ           │PQ               │PQ
                                  ┌──────▼─────────────▼─────────────────▼──────┐
                                  │ pointer-select buffers (74244, gated -SELp) │  selected
                                  │ U17-U24 (P0-P3) + U49/50 (PT) + U51/52 (PT2)│  pointer →
                                  └──────────────────────┬───────────────────────┘  PB0-15
                                                         │PB0-15 (internal pointer bus)
                          ┌──────────────────────────────┼───────────────────────┐
                          ▼ (always enabled)              ▼ (readback)             │
                  ┌───────────────┐              ┌─────────────────────┐          │
                  │U25/U26 74244  │              │U27/U28 74257 mux    │ POEHP    │
                  │ ADDR DRIVERS  │              │ pick lo or hi byte  │◄────      │
                  └──────┬────────┘              └─────────┬───────────┘          │
                         ▼ A0-A15 (to bus)                 ▼ RB0-7                 │
                                                  ┌─────────────────┐  -POE        │
  DOE0-3 ─►┌────────┐ -POEL/-POEH                 │U29 74244 RDBK   ├──► D0-7      │
           │U31 DOE │────────────────────────────►│ OUT (to D bus)  │  (to bus)   │
           └────────┘                             └─────────────────┘             │
  -RES ─► U36 (74244) forces 0x0000 into P0 on reset ◄──────────────────────────┘
```

---

## 3. How it works

### 3.1 Each pointer is four 74169s in a carry chain
A 16-bit pointer is built from four 74169 synchronous up/down counters (4 bits
each): `L0,L1` for the low byte, `H0,H1` for the high byte. They count as one
16-bit unit because the carry chain is cascaded: every slice's `!ENP` is the
pointer's `-CNTp` (the master count-enable), slice 0's `!ENT` is tied low, and each
later slice takes its `!ENT` from the previous slice's `!RCO` (ripple-carry-out).
Only when a slice is at terminal count does it enable the next — that is the textbook
fully-synchronous cascade, so all 16 bits change on the same clock edge with no
ripple delay in the *outputs*.

`UDB` (derived from `PDEC`) sets the count **direction** for all slices: PINC →
count up, PDEC → count down. Loading a pointer half drives `D0–7` into the slice
`A/B/C/D` inputs and pulses `!LOAD`.

PT (PSEL = 4) was different hardware **in rev A–C** — two 74377 octal latches
instead of counters, because there the scratch pointer was only ever *loaded*,
never counted. **Rev D makes PT four 74169 counters like P0–P3 and adds a second
scratch pointer PT2 (PSEL = 5)** — see the note below.

> **Rev D — PT counts, and PT2 is added (designed and routed 2026-10-11; not yet fabricated).** The 16-bit ops
> `PHW`/`PLW`/`LPW1`/`LPW2` *increment* PT (`PINC` at PSEL = 4) to walk from a
> word's low byte to its high byte, so the load-only 74377 latches were no longer
> sufficient: PT is now four 74169 up/down counters (`U41–U44`). `MOVW dst,src`
> needs a **second** scratch pointer **PT2 (PSEL = 5)** as its write cursor, since
> a memory→memory move holds two addresses live at once — PT2 is another four
> 74169s (`U45–U48`) with its own 74244 buffer pair (`U51/U52`) gated by `-SEL5`.
> The count decoder `U39` widened from a 74139 (PSEL0/1 → `-CNT0..3`) to a 74138
> that decodes the full 3-bit PSEL (`-CNT0..5`), so PT and PT2 count too; `U53`
> (74HCT32) ORs the PT2 load strobes `-LDL5`/`-LDH5` the way `U40` makes PT's. The
> select buffers are `U49/U50` (PT) and `U51/U52` (PT2). **No backplane change** —
> `PSEL` is already 3 bits and `U33` already decodes select 5 (this also defines
> the previously-floating PSEL = 5 case noted in the backplane VERIFY notes), ~10
> chips added on this card (53 ICs total). The microcode, emulator, assembler and
> `p8cc.py` emit and model both: `MOVW` (opcode `$78`, microcode and emulator done
> 2026-06-27) uses PT as its read cursor and PT2 as its write cursor.

### 3.2 Pointer selection → the internal pointer bus (PB0–15)
`PSEL0–2` drive `U33` (74138), producing the one-hot select `-SEL0..-SEL5`. The
selected pointer's counter outputs (`PQ`) are gated onto the internal **pointer
bus PB0–15** by that pointer's pair of 74244 buffers (`U17–U24` for P0–P3,
`U49/U50` for PT, `U51/U52` for PT2). Exactly one pointer drives PB at a time.

### 3.3 Address drivers (U25/U26) — always on
Two 74244s (`U25/U26`) copy PB0–15 straight to the backplane address bus `A0–A15`,
and they are **permanently enabled** (`!G1=!G2=GND`). That is deliberate: the
address bus must always carry *some* pointer (there is no MAR), so whichever
pointer is selected onto PB is what the rest of the machine sees as the address.

### 3.4 Loading a pointer (from the data bus)
The `DLD` field is decoded by `U30` (74138) into `-LDL`/`-LDH` (load low/high
byte). These are then routed to the correct pointer:
- For P0–P3, `U32` (74139) decodes `PSEL0/1` into per-pointer load strobes
  `-LDL0..3 / -LDH0..3`, gated by `PSEL2` via `U40` so they only fire for the
  P0–P3 group.
- For PT, `U40` combines (active-low OR) the load with `-SEL4` to make
  `-LDL4 / -LDH4`; for PT2, `U53` does the same with `-SEL5` to make
  `-LDL5 / -LDH5`. These drive the `!LOAD` of the PT / PT2 counters.

So "load P2 high byte" = DLD decodes to load-high, PSEL=2 routes it to P2's `H0/H1`
`!LOAD` lines, and those slices capture `D0–7`.

### 3.5 Increment / decrement
`PINC`/`PDEC` go to `U34` (NOR) to produce the global count-enable `CNTN`, and
`U35` derives the direction `UDB`. `U39` (74138, enabled by `CNTN`) decodes the
full 3-bit `PSEL` to `-CNT0..5`, so the selected pointer among P0–P3, PT and PT2
counts (rev A–C used a 74139 that decoded only `PSEL0/1` to `-CNT0..3`, because PT
did not count then — see the rev-D note in §3.1). This is how the PC
self-increments during fetch and how the SP adjusts on push/pop.

### 3.6 Reading a pointer back onto the data bus
To push the PC (or otherwise spill a pointer to memory) the card can put a pointer
byte on `D0–7`: the `DOE` field is decoded by `U31` into `-POEL`/`-POEH` (output
low/high). `U27/U28` (74257 muxes) select the low or high byte of PB (select line
`POEHP`), and `U29` (74244, enabled by `-POE`) drives it onto the data bus.

### 3.7 Reset → PC = $0000
On `-RES`, `U36` (74244) is enabled to force `0x0000` onto the P0 load inputs while
`U37` asserts P0's load strobes (`-LDL0E/-LDH0E`), so the program counter
deterministically comes up at `$0000` (the monitor's reset vector). Other pointers
are not forced — software initializes them.

---

## 4. Worked example — a JSR (push PC, jump)

1. **Push PC high.** Microcode selects P3 (SP) onto the address bus (`PSEL=3`),
   asks the register bank to output P0's high byte (`DOE`=pointer-high... in practice
   the PC is spilled via the chosen path), memory write captures it; `PDEC` adjusts
   SP.
2. **Push PC low** similarly (JSR pushes the high byte first, then the low byte).
3. **Load PC** from the target: `DLD`=load-low/high with `PSEL=0` strobes P0's
   slices from `D0–7`, so the PC now holds the subroutine address and the next
   fetch comes from there.

(The exact microstep sequence lives in `genucode.py`; the point here is that every
one of those actions is just a combination of `PSEL`, `PINC/PDEC`, `DLD`, and
`DOE` decoded on this card.)

---

## 5. Known issues / verify (from the design review)

- **IC power pins:** *fixed* — `card()` now nets every IC's VCC/GND supply pin to
  the power pours (the review found it previously omitted them). This card (44 ICs
  at the time, 53 since rev D) was the most affected; verified all 44 then had both
  rails, and every IC added since is netted the same way by `card()`.
- **Address bus floats for PSEL = 6, 7** (rev B/C: 5, 6, 7): `U33` is always
  enabled; in rev B/C only 0–4 are populated, so codes 5–7 drive an undefined PB
  onto `A0–15`. **Rev D defines PSEL = 5 (PT2)** with real hardware + `-SEL5`
  decode (see the rev-D note in §3.1), leaving only 6, 7 unused. Safe **only if**
  the microcode never emits PSEL > 5 (PT2 = 5 is the max in rev D). Worth a
  constraint note / bring-up check.
- Confirmed OK: the 16-bit carry chain, the load data path (low/high nibble
  mapping), direction control, and that exactly one pointer drives PB for valid
  PSEL.

See [README.md](README.md) and [../../BACKLOG.md](../../BACKLOG.md).
