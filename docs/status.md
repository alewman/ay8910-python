<!-- SPDX-License-Identifier: MIT -->
# Status

Written 2026-12-22 (the documentation pass), at `f0b7d8a`. Each row says what was run, the
count, the commit and the date. [validation.md](validation.md) has each run in full;
[claims.md](claims.md) says what each result supports.

**About the commit names.** The repository's history was reset to one commit on 2026-11-14
and filtered on 2026-11-22 ([provenance.md](provenance.md), "History"). The names `55cf7b2`,
`667d769`, `fb4279d`, `20b0fe9`, `d025c96` and `e244a09` in the documents belong to the earlier
history, which is not in this repository: they cannot be checked out here. The first commit
here, `e9420aa`, is the tree as re-derived on 2026-11-14.

## The checks

| Check | Command | Count | Commit | Date |
| --- | --- | --- | --- | --- |
| The quick tests | `python -m pytest -q -m "not referee"` | 207 pass, 11 deselected, about 2 s | `f0b7d8a` | 2026-12-22 (CPython 3.14.4) |
| The tests that need the built judges | `python -m pytest -q -m referee` | 11 pass, about a minute | recorded in validation.md, re-derived tree | 2026-11-14 |
| ... of which the one that needs only the YM2203 judge | the same, without Icarus Verilog | 1 passes, 10 skipped ("the die model is not built") | `f0b7d8a` | 2026-12-22 |
| Rung 1: 24 synthetic streams against the AY-3-8910 die model, every input clock, five parts | `python scripts/referee.py --variant ...` | 25,725,326 clocks on each part, 0 different | re-derived tree (earlier history's `fb4279d`) | 2026-11-14 |
| Rung 1, seven of the 24 streams (silence through envelope_shapes), old and new builds of the judge | `python scripts/referee.py` | identical results on both builds | `342ac6a` | 2026-11-24 |
| Rung 2: the Yamaha parts' waveforms against the YM2203 die model's SSG | `python scripts/ssg_referee.py` | 208 cases, 866,618 steps watched on each of the YM2149 and the Sunsoft 5B, 0 differ | `f0b7d8a` | 2026-12-22 (also 2026-11-14 and 2026-11-24) |
| Rung 2, the envelope restart's timing | `python scripts/ssg_referee.py --restarts` | differs by one or two counts (validation.md's table) | re-derived tree | 2026-11-14 |
| Rung 3: the writes of *Gimmick!* and six 5B test programs against the AY-3-8910 die model, as the AY-3-8910 and as the 5B | `python scripts/referee.py --stream FILE --half-clock` | 7 programs, 132,911,140 die clocks, 0 different on both | re-derived tree | 2026-11-14 |
| Rung 4: faults put in on purpose | `python scripts/mutation.py` | 61 of 61 caught by the quick tests | `f0b7d8a` | 2026-12-22 |
| Rung 4, by the 19 conformance examples alone | `python scripts/mutation.py --examples-only` | 58 of 61 (two DAC-table faults and one that no pin can show) | re-derived tree | 2026-11-14 |
| The ten probes of rederived.md, core against die model | `python scripts/probe_die.py --compare` | 0 different | re-derived tree | 2026-11-14 |
| Lint and format | `python -m ruff check .`, `python -m ruff format --check .` | clean, 27 files | `f0b7d8a` | 2026-12-22 |
| Continuous integration: the quick tests and ruff on PyPy 3.11 | `.github/workflows/ci.yml` | success | `f0b7d8a` | 2026-12-12 |

The die-model judges are GPL programs built by the family's GPL tool repository
(emu-tools-gpl) and found through `EMU_TOOLS_GPL`; the AY one also needs Icarus Verilog's
`vvp` on the PATH or under `OSS_CAD_SUITE`. Continuous integration
(`.github/workflows/ci.yml`) runs the quick tests and ruff on PyPy 3.11.

**After `f0b7d8a`, 2026-12-22:** the conformance kit's `manifest_from_dict` refuses a negative
`clocks` (the child of `770cd48`); nothing in the chip changed. Run on that change, under PyPy
3.11: the quick tests, 208 pass (one new) and 11 deselected; lint and format clean, 27 files;
`python scripts/mutation.py`, 61 of 61 caught.

**The fault runner, 2026-12-30** (CPython 3.13.18): `scripts/mutation.py` now runs the gate on
the unmodified code first, and calls a mutant that does not import BREAKS and one that runs into
the time limit NOT JUDGED; both used to count as caught. The counts did not change: 61 of 61, and 58 of 61
with `--examples-only`. The quick tests: 218 pass (ten new, of the scripts), 11 deselected.

**2026-12-30:** a manifest that cannot be read ends with exit status 2 and a message, also from
`check`: half of a surrogate pair in the name, and `clocks` too large for a number, ended in a
traceback and status 1, which says that two traces differ (found by ay8910-rust's reader, which
the same day learned to join a pair). Nothing in the chip changed. Run on that change, CPython
3.13.18: the quick tests, 210 pass (two new) and 11 deselected; lint and format clean. The
die-model rungs and `scripts/mutation.py` were not rerun.

**The AY-3-8914, 2026-12-30** (CPython 3.13, PyPy 3.11): a sixth part, from GI's 1978 sheet, with two new
fields on `PSGVariant` (`register_order`, `envelope_select_bits`). The quick tests: 235 pass, 11
deselected. `scripts/mutation.py`: 67 of 67 caught (six new), 64 of 67 by the 22 examples alone (three
new). The 19 older examples trace the same, byte for byte. **The die models were not run** (not built on
this machine); instead the engine before the change (`06045ca`) and after it were run on rung 1's 24
streams for each of the five older parts: 25,725,326 clocks each, every code, port pin and read equal. So
rung 1's result carries over; it says nothing of the 8914, which no judge here has seen.

**Eight more conformance examples, 2026-12-30** (CPython 3.13): `address-then-data-` on three parts and
`reset-ports-` on five. In the 22 before them every data byte sent alone fell on a deselected chip, and
no port was an output when /RESET came, so a port of this core could be wrong in both and pass. The 22
are unchanged, byte for byte. The quick tests: 280 pass. `make_examples.py --judge --check` was run the same
day where the die model is: it agrees with all 23 it can judge, the six new ones among them; a core
that ignores a data byte alone, and one that keeps its ports at /RESET, it refuses. `scripts/mutation.py`: 67 of 67 caught, 64 of
67 by the 30 examples alone, the same three missed as before.

**A conformance example for /RESET after a divider event, 2026-12-31** (CPython 3.12): the YM2149's /SEL
pin sets `clock_divider`, and `/RESET` leaves it as the board set it (`4918994`). `scripts/make_examples.py`
gains `reset-after-divider-ym2149`: the divider taken to 2, a tone and an envelope, /RESET, then the same sound
again; the trace's changes stay at the halved rate after the reset, and the old engine (which reset the divider
to the part's own value) differs at trace line 21. The quick tests: 342 pass (one new), 11 deselected; `python
-m ruff check .` and `ruff format --check .` clean (ruff 0.15.22, 25 files). The example is this core's word
alone (the AY-3-8910's die model has no /SEL pin). The other thirty examples are unchanged, byte for byte.

## What has not been rerun, and why that is safe

- **Rungs 1 and 3 in full** (hours under Icarus Verilog) were last run on 2026-11-14 on the
  re-derived engine. Up to `f0b7d8a` `src/` had changed since the first commit here in four lines: three
  `SPDX-License-Identifier` headers (`809986f`) and one comment naming ayumi (`2a85124`).
  `git diff e9420aa f0b7d8a -- src` shows exactly those. That `e9420aa` is the tree those
  runs judged is the reset commit's own statement; the earlier history is not here to
  compare.
- **Rung 3's first full run** was on the engine as first written (earlier history's
  `55cf7b2`); validation.md's "Re-derivation of 2026-11-14" records the rerun on the rewritten
  engine.
- **The 10 skipped referee tests** on 2026-12-22 were skipped because Icarus Verilog was not
  on the PATH of the run, not because anything failed.

## What the comparisons can and cannot show

- They compare **digital codes**, not sound. A code is the number a channel hands its DAC.
  The levels the codes stand for (`variant.dac`) are others' measurements, checked here only
  for being copied right. No recording of a real chip is compared anywhere.
- **Rungs 1 and 3 are exact and at every clock**, with no tolerance, but the judge is a
  Verilog model of a schematic drawn from die photographs. Agreement with it is agreement with
  that model. Two rules have no other witness (claims.md, "Open").
- **Rung 2 is a waveform comparison with a tolerance in time**: each channel's output is cut
  into runs of (level, length); the first and last run of a window are dropped and either side
  may start up to three runs ahead. It shows that periods, shapes, levels, the noise sequence
  and the mixer agree with the YM2203's die model. It cannot show on which clock anything
  happens, it leaves out a channel given tone and noise together, and the YM2203 is not the
  YM2149.
- **The four rows for the other parts in rung 1** are the same engine with other data; they
  show the data is wired in right and are not independent results.

## Upstream and downstream

- Nothing is upstream of this repository: behaviour is defined here.
- [ay8910-rust](https://github.com/alewman/ay8910-rust) transcribes `a3bb485`
  (`scripts/fetch_ay8910python.sh` there). `src/` at `f0b7d8a` differs from `a3bb485` by the
  one comment line of `2a85124`, which ay8910-rust carries since its `fdaf892`. The refusal of
  a negative `clocks` (2026-12-22) needs no change there: that crate already refused one.
- famicom-python pins `a3bb485` (its `pyproject.toml`); vectrex-python and gamate-python pin
  `76cace3` (theirs). Checked 2026-12-22.

## Branches

`main` only; it includes this documentation pass (2026-12-22). The local
branch `old-history` that provenance.md's 2026-11-25 pass describes is not in the checkout
this pass worked from (2026-12-22).

## Owed

- **The decisions of [phase0.md](phase0.md), "Decisions made here, for review"**, still await
  the author's review (the family's list says so as of 2026-12-22).
- **What is left of two findings ay8910-rust reported** (its docs/status.md, "Looked at in the
  reference"): `manifest_from_dict` in the conformance kit coerces wrong types (a negative
  `clocks`, the other half of that finding, is refused since 2026-12-22); and neither [contract.md](contract.md) nor
  [conformance.md](conformance.md) says that `reset()` compares with the ports' last driven levels: a
  port that was driving something else is told $FF, one that was not is not called.
- **A full rerun of rungs 1 and 3** at a commit of this history, so that the die-model rows
  name a commit a reader can check out.
- **The open questions** of claims.md and phase0.md: which machine the YM2149 is, the /SEL
  divider's phase, a write strobe's width, a real chip's envelope restart.

## The README's validation table, as it stood before 2026-12-22

Moved here whole from the README on 2026-12-22. "Tier" is validation.md's word for the kind
of evidence.

| What | Result | Tier |
| --- | --- | --- |
| The three codes at every input clock (on the AY-3-8910 also the sixteen port pins and every read) against lvd's model of the AY-3-8910's die @ cf8d14d: 24 synthetic streams | **25,725,326 clocks, 0 different**, on each of the five parts (the Yamaha parts' codes halved) | die-derived (the judge) |
| The same, the 5B's writes recorded from famicom-python: *Gimmick!* and six of rainwarrior's 5B test programs | **132,911,140 die clocks, 0 different**, as an AY-3-8910 and as the 5B | die-derived |
| The Yamaha parts' waveforms against the SSG of the YM2203's die (YM2203-LLE @ 817387f): every period, all 16 shapes and 32 levels, the noise, the mixer | **208 cases, 866,618 steps each, 0 different** | die-derived, one chip removed |
| The same die on *when* a write takes hold | differs (the envelope's restart, one or two counts) and is not the AY's machine | recorded: [claims.md](claims.md) |
| 61 seeded faults | 61 caught by the tests; 58 by the 19 conformance examples alone | not an oracle |

The README then said: "**Status** (2026-11-25): rungs 0-4 hold (the runs are dated in
[validation.md](validation.md)). famicom-python's mapper 69 uses this core, pinned at
`a3bb485`; ay8910-rust transcribes the same commit."

It also described the engine in these words, kept because they name the rules the die model
settled: "It is not a programmer's-model PSG. It is the AY's **machine**: a divide-by-eight,
one strobe a turn that asks five up-counters whether they have reached their periods,
registers that are open latches, and the odd corners that follow (a period of 0 is a period
of 1 because a cleared counter is held until it counts; a shorter period written in the
strobe's clock takes hold at once; an envelope restarted in the wrong half of the divider
keeps its counter's lowest bit). At **every input clock** of the streams below, the three
channels drive what the AY-3-8910's die drives. What differs between the parts is data on a
`PSGVariant`, not branches." (Read "the AY-3-8910's die" there as the Verilog model of it:
no chip was measured.)
