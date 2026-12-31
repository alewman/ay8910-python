<!-- SPDX-License-Identifier: MIT -->
# Where the expected values of the step tests come from

`tests/test_steps.py` puts the chip into a random state, makes one bus access or runs one input
clock, and compares the whole state after it with the rules written a second time (its class
`Paper`). No value was read off this core. The other test files name their sources in place.

| Kind | Meaning |
| --- | --- |
| M | a manufacturer's document |
| H | a measurement of a real chip or cartridge, as its author reports it |
| S | only what the pins of the AY-3-8910 die simulation show ([rederived.md](rederived.md)): no document and no real chip confirms it |
| D | decided in this repository |

**Page**: `read` means that the place itself was read when the row was written. `OPEN` means that
only this repository's own restatement of it was read, and the page has still to be put beside it.

| Rule in `Paper` | Kind | Source | Page |
| --- | --- | --- | --- |
| The register map; the address byte's high four bits | M | GI's data sheet, "Register array" | OPEN |
| The bits of each register, and 0 read in the others after an address byte | H | MAME ay8910.cpp (BSD-3-Clause, the pin of `scripts/fetch_references.py`), the comment and masks of its read function: "Tested and confirmed on hardware" | read |
| The YM2149 returns every bit | H | the same comment: "no anomaly" | read |
| The AY-3-8914's order and its two envelope bits | M | GI's 1978 catalogue, pages 7-100 to 7-105 | OPEN |
| The last data byte in the missing bits when no address byte came between | S | rederived.md, item 3 | OPEN |
| $FF from a deselected chip | D | contract.md | - |
| A port's direction bits; an input reads its pins, pulled up | M | GI's data sheet, page 5-19 | OPEN |
| An output's pins are its latch AND the outside | D | phase0.md, decision 8 | - |
| The divide by eight; the 12-, 5- and 16-bit periods | M | GI's data sheet, page 5-21 | OPEN |
| Counters count up and expire at count >= period; period 0 is period 1 for the tones and the noise | H | the NESdev wiki, Sunsoft 5B audio; MAME's "careful studies of the chip output" says the same | wiki OPEN, MAME read |
| Period 0 is period 1 for the envelope too | H | the NESdev wiki, "Period 0 verification". MAME says half of period 1 for the envelope ([claims.md](claims.md), "Where the judges disagree") | OPEN |
| Which clocks of the eight compare and count; a period written in the clock after the comparison | S | rederived.md, item 1 | OPEN |
| The noise's taps | H | the wiki, "LFSR verification" | OPEN |
| The noise empty after /RESET, a 1 taken in, heard inverted; a step on every second expiry | S | claims.md | OPEN |
| The sixteen shapes | M | GI's Fig. 1; the drawing in MAME's header comment is the same | OPEN, MAME read |
| 32 envelope steps, a volume `v` as code `2v + 1` | M | Yamaha's catalogue, Fig. 1 | OPEN |
| A write to the shape starts it again | H | the wiki, "Envelope phase reset verification" | OPEN |
| The period counter after that write, in each half of the eight | S | rederived.md, item 2 | OPEN |
| The mixer | M | GI's data sheet | OPEN |
| The 5B at half the clock | H | the wiki, "Sound" | OPEN |
| Which of its two clocks a halved chip moves on; the Yamaha parts' timing inside a step | D | the AY's, on trust (claims.md) | - |

| Test | What it varies |
| --- | --- |
| `test_a_write_of_every_register_from_any_state` | every part, address and phase; what the board is told of its ports |
| `test_one_clock_from_any_state` | every part and phase; counts at, above and below their periods |
| `test_the_address_byte_and_the_reads_from_any_state` | all 256 address bytes; every register read with a random byte on the bus |
| `test_reset_from_any_state` | the whole state, /SEL's divider kept: /RESET does not move another pin (M, Yamaha's catalogue, the pin list: OPEN). What the board is told of its ports |
| `test_a_long_run_of_random_accesses` | from /RESET, every clock's codes, the whole state at every access |
| `test_the_kits_trace_of_every_kind_of_event` | the conformance kit's trace of a random manifest, against the one `Paper` gives ([conformance.md](conformance.md) has the format: D) |
