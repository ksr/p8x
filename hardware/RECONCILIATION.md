# Board ↔ emulator ↔ FPGA reconciliation (2026-09-17)

A build-readiness pass over the `hardware/` boards against the current emulator
(the golden model) and the FPGA CPU, ahead of ordering and building the real
machine. **Docs + bus-definitions only** — no CAD was regenerated (the `.sch` is
the source of truth and `.brd` placement is hand work in Fusion).

> **Updates 2026-10-02 to 2026-11-27 — where the items below stand now.** The boards moved to a
> KiCad flow on 2026-09-18 (the Eagle files are frozen in each board's
> `eagle-deprecated/`), and every board is designed and routed there
> ([KICAD-BOARDS.md](KICAD-BOARDS.md)); none has been fabricated yet.
> - **Memory-card ROM decode — resolved in KiCad.** The rev F KiCad board
>   implements the 6 KB decode (`ROM !CE` gains the `A11·A12` term on spare gates;
>   U10 covers `$1800–$7FFF`); see [memory-card/kicad/](memory-card/kicad/README.md).
>   Only the frozen Eagle `.sch` keeps the old 8 KB decode.
> - **Memory-card bus buffer — fixed 2026-11-26** (rev F, no new chips). `-BOE`
>   was `AND(-RD, -MEMW)` alone, so a read of `$FF00–$FFFF` turned the 74245 (U3)
>   on against the I/O, CF and PS/2 cards; it is now `OR(AND(-RD, -MEMW), IOPG)` on
>   U11.4 and U7.4. See [memory-card/kicad/](memory-card/kicad/README.md).
> - **PS/2 card — designed and routed** (rev A, 2026-09-19), as an ATmega1284P
>   behind a latch bridge rather than the pure-TTL receiver listed below.
> - **Second serial port — on the I/O card** (rev B, 2026-09-19): a second 6850 at
>   `$FF08/09`, both channels on one MAX232, two DB9s with RX/TX-swap jumpers.
> - **Second CF drive — on the CF card** (rev B, 2026-09-19) at its own decode,
>   `$FF18–$FF1F`. The firmware and the emulator still select drive 1 with the
>   device bit on `$FF10–$FF17`, so drive 1 on this card needs a port-base change
>   in the CF driver and the emulator first; drive 0 works as is.
> - **Register bank — rev D done (2026-10-11).** The 16-bit ops `PHW`/`PLW`/`LPW`
>   increment the scratch pointer PT, and `MOVW` needs a second one, PT2 (PSEL = 5),
>   so the rev B board (PT as 74377 load-only latches, no PT2) could not run the
>   current software. Rev D makes PT four 74169 counters (`U41–U44`), adds PT2 as
>   four more (`U45–U48`) with its own select buffers (`U51/U52`) and `-SEL5` gate,
>   widens the count decoder `U39` to a 3-bit 74138 (`-CNT0..5`) and adds `U53` for
>   the PT2 load strobes — ~10 chips, regbank card only, no backplane change. 53 ICs
>   total; routes clean (0 unconnected). See the rev-D note in
>   [regbank-card theory §3.1](regbank-card/p8x-regbank-card-theory.md).
> - **Still open:** the IRQ controller card; a TTL MDU (optional; the GL port stays
>   on the FPGA card). At build time the microcode EPROMs and the program ROM are
>   burned from the current images in `rom/`.
>
> The text below is the pass as written on 2026-09-17.

## TL;DR

Most of the built CPU cards (control, register bank, ALU, I/O, CF-IDE) plus the
backplane are **current** — the ISA has grown a lot since they
were laid out, but that growth is **entirely in the microcode ROM**, which is
data burned into the control card's existing EPROMs, not a change to any card's
logic. **Two things need attention before a build:** (1) the **memory card's ROM
decode is stale** — it still maps 8 KB ROM `$0000-$1FFF`, but the 2026-09-14
shrink made it 6 KB ROM with `$1800-$1FFF` a *writable* RAM scratch island, so the
decode must change or the OS breaks (see "Needs a decode change" below); and (2)
the missing **I/O expansion cards** for subsystems that so far live only in the
emulator and/or on the FPGA graphics card.

## What is current (no board change needed)

- **Control / microcode card.** The Tier A ISA growth (143 opcodes now, up from
  88) is microcode: `microcode/genucode.py` → `u0-u3.bin` burned to the card's
  four microcode EPROMs. Those are **28C64 (8 KB) each** and `u0-u3.bin` are 8 KB,
  so the full 256-opcode IR space is already there — 143 opcodes fit with room.
  The address map (`IR | step | cond`) and sequencer are unchanged; a wider ISA is
  just fuller EPROM contents. Reburn from the current `genucode.py`; no rewire, no
  bigger part. (The CPU address space is still 16-bit/64 KB; word ops use it too.)
- **Register bank card.** No architectural change.
- **ALU card.** No change for the ISA growth. One fault found and fixed before any
  build (2026-11-27): RTI's flag restore (DLD = 5) had no decoder output and no bus
  path into the flags, so the TTL build would have left the flags unchanged where
  the emulator and the FPGA restore them. Two chips added (U36 74HCT157, U37
  74HCT00); see the ALU card README. A second fault, fixed the same day: V sat in
  U17 with Z and N and was clocked on LDZN, so every load cleared it and broke the
  signed results of `ADDW`/`SUBW`/`CMPW`; V moved to U26's second half, clocked
  with C on `LDF|LDFL` (no part added).
- **I/O card.** `$FF00` switches / `$FF02` LEDs / `$FF04-05` ACIA unchanged. These
  ports are now named in the single-source memory map (`SWITCHES`, `LEDS`).
- **CF-IDE card.** `$FF10-$FF17`, unchanged.
- **Backplane.** Unchanged.
- **LED test card (DEPRECATED).** A CAD-workflow trial (write-only 8-LED latch at
  `$FF0C`), never planned to be built. Moved to `hardware/deprecated/led-card/`;
  `$FF0C` is now free. (Distinct from the `$FF02` LED latch above, which stays.)

## Needs a decode change before building

- **Memory card — STALE, must be revised (found 2026-09-17).** The card's decode
  (`.sch` + `p8x-memory-card-theory.md`) still carries the pre-2026-09-14 **8 KB
  ROM window `$0000-$1FFF`** (`ROM !CE = A13 OR A14 OR A15`). The current map is
  **6 KB ROM `$0000-$17FF`** with **`$1800-$1FFF` a RAM scratch island** (IBUF/
  SBUF `$1D00`/BIOS scratch `$1F00`) — those are *written*, so `$1800-$1FFF` must
  be RAM. As drawn, that scratch lands in unwritable ROM and the OS/BIOS breaks on
  a real board. **Change:** ROM `!CE` gains an `(A11·A12)` deselect term (one AND
  gate) so ROM answers only `$0000-$17FF`; low-RAM U10 widens to `$1800-$7FFF`.
  Docs corrected 2026-09-17; the `.sch` regen is a CAD/Fusion step. (The overnight
  reconciliation missed this — it was an inventory + I/O-port pass, and the doc
  says "Rev E" while carrying an *earlier* Rev E decode.)
  **Resolved:** the KiCad rev F board carries this decode (see the update above).
- **Memory card — I/O-page bus contention (found and fixed 2026-11-26).** The rev F
  data buffer U3 was enabled on every read, including `$FF00-$FFFF`; `-BOE` now
  includes the I/O page (`IOPG`), on spare gates U11.4/U7.4.

## Gaps — subsystems with no TTL board yet

| Subsystem | Window | Lives now in | Action to build |
|-----------|--------|--------------|-----------------|
| **PS/2 keyboard + mouse** | `$FF58-$FF5F` | emulator model + `lib_ps2`; FPGA-fabric option | **Designed and routed in KiCad** — [ps2-card/](ps2-card/README.md) (an ATmega1284P behind a 74HCT374/74HCT244 latch bridge, 5 V, no level shift; bespoke `gen_ps2.py`, 0 unconnected). Not yet fabricated. |
| **MDU (multiply/divide)** | `$FF30-$FF3F` | emulator model + FPGA `mdu_core.v` | No TTL card yet. Only needed for the TTL build if 3D/`lib_g3d` math must run there at speed; otherwise the software muldiv still works. |
| **GL graphics-language port** | `$FF50-$FF54` | emulator model + the Tang Nano 20K graphics card | The **FPGA card *is*** the graphics engine (~19 k LUT4). A discrete-TTL GL walker is out of scope — the graphics card is the intended realisation. |
| **IRQ controller** | (`$FF06` device-IRQ model) | emulator model | No card yet. The emulator raises a maskable IRQ on a `$FF06` write to exercise the interrupt path; on hardware the IRQ must come from a controller card. This is the standing near-term TTL item (see `CLAUDE.md` roadmap, `BACKLOG.md`). |

## Second serial port

The 2nd ACIA (`$FF08-$FF09`, the Kermit / serial-terminal port) is modelled and
now named in the map. On hardware it is a second 6850 (U17) on the io-card rev B,
with its own DB9, designed and routed in KiCad, not yet fabricated.

## Known deltas that are NOT bugs

- **C flag is conventional active-high carry** (rev B): the ALU card inverts the
  active-low 74181 Cn+4 (U25 NAND, net CFLGI) before the C-flag mux; microcode,
  emulator, monitor and RTL all use C=1 = carry out (`CLAUDE.md` hard rule 5). Rev A
  latched the raw pin.
- **V flag is signed overflow** (rev C), derived on the ALU card by the sign-bit
  method (U34/U35) and modelled the same way in the emulator (hard rule 6). It was
  hardwired 0 in rev A. Since 2026-11-27 it is stored in U26's second half (clocked
  with C), so loads keep it, as in the emulator.
- **FPGA runs at 9 MHz** (three fabric phases per microcycle) vs an Fmax of
  ~48 MHz CPU-only and 38.8 MHz with the graphics panel; a clock-up milestone, not
  a board issue.

## Suggested build order

1. **Backplane first** (everything plugs into it; a fab error there blocks all).
2. The core cards as laid out — the memory-card ROM decode (6 KB ROM + the
   `$1800-$1FFF` RAM island; see above) is done in the KiCad rev F board — and
   **reburn the microcode EPROMs** from the current `genucode.py`, before
   bring-up.
3. **PS/2 card** — its KiCad board is generated and routed (0 unconnected); it is
   the one new card with a finished design and a working emulator/`lib_ps2`
   counterpart to test against.
4. **IRQ controller card** — design it next (the last core-machine gap); until
   then interrupt-driven I/O stays polled (`$FF06`/poll convention).

Every I/O address above is single-sourced in `generators/gen_memmap.py`; the
backplane bus signals and the full I/O allocation are in
[backplane/p8x-bus-definition.md](backplane/p8x-bus-definition.md).
