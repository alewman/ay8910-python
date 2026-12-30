<!-- SPDX-License-Identifier: MIT -->
# ay8910-python

> **Lineage:** **ay8910-python** → ay8910-rust · pinned by famicom-python (the Sunsoft 5B of
> mapper 69), vectrex-python and gamate-python; ay8910-rust is pinned by famicom-rust,
> famicom-rust-fast, vectrex-rust and gamate-rust · fixes start here and flow down by merges ·
> family charter

[![CI](https://github.com/alewman/ay8910-python/actions/workflows/ci.yml/badge.svg)](https://github.com/alewman/ay8910-python/actions/workflows/ci.yml)

General Instrument's AY-3-8910 is the three-voice sound chip of the MSX, the ZX Spectrum 128,
the Amstrad CPC and the Vectrex; Yamaha's YM2149 is its near-twin in the Atari ST, and a
YM2149 sits inside the Sunsoft 5B cartridge chip that plays the music of the Famicom's
*Gimmick!*. This repository is that chip written in plain Python as a reference: three
square-wave tones, a noise generator, an envelope, a mixer and two I/O ports, stepped one
input clock at a time with the chip's own counters, not a formula for pitch. Its output is
compared, clock by clock, with a simulation of the AY-3-8910 built from photographs of its die.

**Choose this repository** to learn how the chip works, to see what it does on a given clock,
or to give a machine written in Python its sound. For a Rust program use
[ay8910-rust](https://github.com/alewman/ay8910-rust). To play chiptunes, use a player: this
core stops at the chip's pins, has no filter or resampler, and is written to be read.

## What works, and what does not

**Works.** Six parts on one engine, the differences held as data: the AY-3-8910, the
AY-3-8912 and 8913 (the same die in fewer pins), the AY-3-8914 (the Intellivision's, with
its own register order and quieter envelope settings), the YM2149 (a 32-step envelope, and a pin
that halves the clock) and the Sunsoft 5B. A host gets the three channels' DAC codes after
every input clock, every register read, and the levels on the two ports. A kit of 30 recorded
examples lets a port in another language check itself against this one.

**Not here.** Everything after the pins: the load the three outputs share, the DC level,
filters, the 5B's amplifier and resampling belong to the machine. The AY-3-8916 and
8917, the AY8930 and the sound half of Yamaha's FM chips are other parts. A write is an
instant between two clocks, not a strobe with a width. It is version 0.1.0.dev0, not on PyPI.

**Not known.** No check here was captured from a real chip. The judge is a simulation of
the AY-3-8910 made by others from die photographs; two rules (which clock an envelope restart
takes hold on, and a read straight after a write) are that simulation's reading of the
circuit and nothing else confirms them. No YM2149 die has been published, so the Yamaha
parts borrow the AY's timing inside a step; the nearest Yamaha die, the YM2203's, agrees on
the waveforms and differs by one or two counts on when an envelope restart takes hold. The
AY-3-8914 is the AY-3-8910's engine on trust, apart from what General Instrument's 1978
sheet says differs: no 8914 has been measured or modelled. The loudness tables are other
people's measurements, not repeated ([docs/claims.md](docs/claims.md)).

## A short example

```console
git clone https://github.com/alewman/ay8910-python
cd ay8910-python
python -m pip install -e '.[dev]'   # Python 3.11 or newer, CPython or PyPy; no dependencies
```

```python
import wave

from ay8910_python import PSG, YM2149

CLOCK = 2_000_000  # the chip's input clock in an Atari ST, in Hz
STEP = 50  # keep one level in 50: 40,000 samples a second

chip = PSG(YM2149)
chip.write_register(7, 0x3E)  # mixer: tone A on, everything else off
chip.write_register(0, 284 & 0xFF)  # tone A's period: 2,000,000 / (16 * 284) = 440 Hz
chip.write_register(1, 284 >> 8)
chip.write_register(8, 15)  # channel A at full volume
chip.run(CLOCK)  # one second, one input clock at a time
codes = chip.take_outputs()  # one (a, b, c) per input clock, each a DAC code 0-31
edges = sum(1 for before, after in zip(codes, codes[1:]) if before[0] != after[0])
assert len(codes) == CLOCK and edges in (879, 880, 881)  # 440 cycles of a square wave

levels = [YM2149.dac[a] for a, _, _ in codes[::STEP]]  # the pin's level, 0.0 to 1.0
with wave.open("a440.wav", "wb") as out:
    out.setparams((1, 1, CLOCK // STEP, 0, "NONE", "not compressed"))  # mono, 8-bit
    out.writeframes(bytes(int(level * 127) for level in levels))
```

It writes `a440.wav`, one second of the A above middle C as the chip's square wave. The host
writes registers and runs clocks; the chip answers with one triple of codes per clock, and
`variant.dac` turns a code into a level. Keeping every fiftieth level is the crudest way down
to a sound card's rate (a real host filters first). A machine that polls the chip each CPU
cycle uses `record=False`, `tick()` and `levels()`: see [docs/contract.md](docs/contract.md).

## How it is tested, and what each test proves

Each test is named with the place its expected answers came from. Every comparison is of the
chip's digital output, the code on each channel at each clock. None is of sound: no recording
of a real chip is compared, and nothing here tests the analogue levels.

| Test | Its answers came from | Passing shows | It cannot show |
| --- | --- | --- | --- |
| The quick tests: 280, the chip's rules one by one and the 30 examples | the two data sheets, and what the die simulation showed at its pins | the code does what the written rules say | that the rules are the chip's |
| 24 made-up register streams, 25,725,326 clocks, on each part but the AY-3-8914 | lvd's Verilog model of deathsoft's schematic of the AY-3-8910 die (DIE), run as a closed box at its pins (its source was read once, in the first build; see Licence and credits) | the codes, and on the AY-3-8910 the port pins and every read, are identical at every input clock | that the model is the chip; the Yamaha rows are the same engine with codes halved, not five results |
| The writes of *Gimmick!* and six of rainwarrior's 5B test programs, 132,911,140 die clocks | the same model | the same, on the writes real programs make | how the programs sound: no recording is compared |
| The Yamaha parts' waveforms, 208 cases, 866,618 steps each | nukeykt's model of the YM2203's die, a different Yamaha chip (DIE, one chip removed) | every period, envelope shape, level, the noise sequence and the mixer give the same runs of (level, length) | when a write takes hold (it differs there); the first and last run of each case are dropped, a head start of three runs is allowed, and a channel with tone and noise together is left out |
| 67 faults put into the code on purpose, one at a time | this repository | the quick tests catch 67 of 67 (the 30 examples alone, 64) | anything about the chip |

Results: 0 differences in every row. The quick tests, the YM2203 comparison and the faults
were rerun on 2026-12-22 at `f0b7d8a` (CPython 3.14.4), and the quick tests and the faults
again that day with the one test added since (PyPy 3.11; docs/status.md). The two die-model
rows take hours and were last run in full on 2026-11-14; since then `src/` has gained only licence header lines
and one comment (`git diff e9420aa f0b7d8a -- src`). [docs/status.md](docs/status.md) has
every command, count and date.

```console
python -m pytest -q -m "not referee"   # the quick tests, about 2 s
python scripts/mutation.py             # the 67 faults, under a minute
python scripts/fetch_references.py     # the data sheets, wiki pages and permissive references
python scripts/ssg_referee.py          # the YM2203 comparison; needs EMU_TOOLS_GPL
python scripts/referee.py              # the AY die comparison: hours; the same, and Icarus Verilog
```

The two die models are GPL programs, so this MIT repository neither holds nor fetches them:
the last two commands run them from the family's GPL tool repository (emu-tools-gpl, not
public on 2026-12-22), and without it those rows cannot be rerun. CI runs the first command.

## Where it sits in the family

This is one of a family of emulators that keeps three versions of each part. The Python one
(this) is the specification, where hardware behaviour is defined and corrected;
[ay8910-rust](https://github.com/alewman/ay8910-rust) transcribes it line by line and must
match it on every input clock; no faster version of this chip has been needed. A bug found in
the Rust version is reported here, fixed here, and carried down by merges. ay8910-rust
transcribes commit `a3bb485`. [famicom-python](https://github.com/alewman/famicom-python)
depends on this core at `a3bb485` for mapper 69's sound; vectrex-python and gamate-python
depend on it at `76cace3` (the same `src/` but for one comment line).

## More to read

- [docs/contract.md](docs/contract.md): the API, and what a Famicom board needs for the 5B.
- [docs/claims.md](docs/claims.md): each behaviour, how strongly it is known, where the
  sources disagree. [docs/validation.md](docs/validation.md): every run.
  [docs/status.md](docs/status.md): counts, commits and dates.
- [docs/conformance.md](docs/conformance.md): the 30 examples and how a port uses them.
- [docs/provenance.md](docs/provenance.md), [docs/rederived.md](docs/rederived.md),
  [NOTICE.md](NOTICE.md): where each part came from. [docs/phase0.md](docs/phase0.md): history.

## Licence and credits

MIT; see [LICENSE](LICENSE). The two judges, lvd and deathsoft's AY-3-8910 model (GPL-3.0) and
nukeykt's YM2203-LLE (GPL-2.0), are fetched and built by their GPL tools in emu-tools-gpl
(since 2026-11-24; nothing of them is fetched into this repository) and run as closed boxes:
driven at their pins, nothing of them copied, and their sources closed since 2026-11-14. The YM2149's measured
DAC table is ayumi's (MIT, Peter Sovietov); its notice is kept beside it and in
[NOTICE.md](NOTICE.md), with the credits for the facts read in MAME's BSD-3-Clause
`ay8910.cpp`. The AY's measured levels are Matthew Westcott's (public domain); the 5B's rules
are rainwarrior's hardware tests as the NESdev wiki records them; the programmer's model is
General Instrument's and Yamaha's data sheets. The judges' sources were read once, when the
core was first built (2026-11-11); the four behaviours that reading informed were re-derived
from the pins and the documents and rewritten on 2026-11-14, and the sources have been closed
since ([docs/rederived.md](docs/rederived.md), [docs/provenance.md](docs/provenance.md),
[docs/phase0.md](docs/phase0.md), "Licence").
