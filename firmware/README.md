# firmware/

`p8xmon.asm` — the P8X ROM monitor, the firmware that runs from the memory-card
EEPROM at reset (origin `$0000`).

## What it provides

- **Interactive monitor commands** over the ACIA: `E` (examine/edit memory),
  `D` (dump, with paging — CR = next block, `.` = exit), `I`/`F`/`B` (CF init /
  format / boot), `G` (go), `?`/`H` (help).
- **BIOS jump table at `$0100`** — a stable call interface (ABI) for P8X/OS and
  other programs, 28 entries from `$0100` to `$0151`: console (`CONIN`,
  `CONOUT`, `CONST`, `PUTS`, `PHEX8`), CompactFlash (`CFINIT`, `CFREAD`,
  `CFWRITE`, `CFSEL`, `CFCURDRV`), the P8XFS file API (`FFIND` through
  `FSDIRBUF`) and the glass TTY (`GCLS`, `GTRESUME`). Programs call fixed
  addresses here so they keep working even if the monitor internals move. The
  full table, with each entry's address, is the jump table itself in
  `p8xmon.asm` and [docs/p8x-monitor.md](../docs/p8x-monitor.md).

## Build

Assembled by [`../assembler/p8xasm.py`](../assembler/) into an 8 KB ROM image, of
which the memory card decodes `$0000–$17FF` (6 KB; shrunk from 8 KB 2026-09-14)
(the monitor + BIOS use 5,033 bytes, ~4.9 KB; the rest is zero-filled; see
[`../rom/README.md`](../rom/README.md)). The burnable image (and its
Intel HEX) is built into [`../rom/`](../rom/) by:

```sh
cd ../emulator && make rom        # -> rom/p8x-prog-rom.{bin,hex}
```

## Reference

- Command reference: [docs/p8x-monitor.md](../docs/p8x-monitor.md)
- Memory map, BIOS ABI, signal names: [GLOSSARY.md](../GLOSSARY.md)
