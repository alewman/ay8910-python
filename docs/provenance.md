<!-- SPDX-License-Identifier: MIT -->
# Provenance of ay8910-python

Audit of 2026-11-13 (family provenance audit, wave 1). It judges the repository
against the family charter's "Licences and provenance" section and the rules of
the sound-core restart: nothing copied or transcribed from GPL, LGPL or
unlicensed code; facts about the hardware are not code, but a fact counts only
when it was established on real hardware and stated in prose, or measured on a
closed box whose source was never opened. Code fragments stay closed wherever
they appear.

## How this audit was done

- Read in full: `src/ay8910_python/*.py`, `validation/*`, `docs/*.md`, the
  README, the git history (7 commits, no deleted files), `scripts/fetch_references.py`.
- Not opened: `rtl/ay_model.v` (lvd2, GPL-3.0), `fmopn.c` (YM2203-LLE, GPL-2.0),
  or any other GPL source. Only the licence files and `sch/README.md` of the lvd2
  checkout were read, for the licence and the schematic's origin.
- `pcengine-python/scripts/provenance_check.py --repo ay8910-python --reference R`
  for each R under `reference/src/`:
  - `mame` (BSD-3-Clause): 1 hit, a URL in `scripts/fetch_references.py`. Nothing.
  - `ayumi` (MIT): 1 hit, `DAC_YM_MEASURED` in `variants.py` is ayumi's table
    (stated in the code). See "cite" below.
  - `ym2149_audio` (BSD-3-Clause): no hits.
  - `ay-3-8910_reverse_engineered` (GPL-3.0) and `YM2203-LLE` (GPL-2.0): no
    hits. These two were run because reading them was this repository's
    documented practice (phase0.md, "Licence"); with no hits, the checker showed
    none of their text.

## What "0 different" means here

The core's three DAC codes (on the AY-3-8910 also its sixteen port pins and
every register read) were compared at every input clock with lvd's Verilog model
of deathsoft's transistor-level schematic of the AY-3-8910 die. The model ran
under Icarus Verilog as a black box (`ay_ref`):

- `validation/build_referees.sh` builds it from the pinned checkout. On the way,
  `validation/icarus_port.py` turns each `trireg` net into a wire with a weak
  keeper, in a git-ignored copy. Icarus has no `trireg`.
- `ay_tb.v` (kept outside this repository since 2026-11-22, below) drives the model's pins from an event file and samples
  them after each falling edge.
- `scripts/referee.py` runs each stream through both sides and compares them.

The streams:

- 24 synthetic streams: 25,725,326 clocks, 0 different, on each of the five
  parts (the Yamaha parts' 5-bit codes halved).
- Seven programs (*Gimmick!* and six of rainwarrior's 5B tests), recorded as bus
  writes from famicom-python: 132,911,140 die clocks, 0 different.

The Yamaha parts were also compared on waveforms (runs of level and length, not
clocks) with the SSG block of nukeykt's YM2203-LLE (GPL-2.0), driven by
`ssg_ref.c`: 208 cases, 0 different. They differ, as recorded, on
when inside a step a write takes hold.

So the judges are closed boxes in the comparison. **But the build also read the
AY model's source while writing the engine.** phase0.md says so: "They were
read for the chip's behaviour and are cited by file and line". chip.py cites
`ay_model.v` by line nine times. That breaks charter rule 3: the source of a
GPL program is not opened while writing the code it informs. It is also the
pattern the audit standard names, behaviour "rewritten in Python with line
citations".

## Was anything transcribed?

No evidence of transcription:

- The Verilog is a gate-level model: ripple counters, transparent latches,
  charge-keeping nets (phase0.md). chip.py is a behavioural engine: integer
  counters, one strobe phase and one count phase, an envelope step counter.
- No identifier in chip.py looks like a netlist name.
- The checker found no shared prose, code shape, tables or quoted lines.

What came across is **facts about the circuit, read in GPL code**: where the
strobe and the count fall in the divider's eight, a counter held clear between
its expiry and the count, a write in the clock after the strobe compared at
once, the lowest counter bit having no clear, and the bus keeping charge. Most
of these are also pin behaviour that the closed-box comparison pins down. Some
are also stated by hardware tests in prose (period 0 acts as 1; phase counting;
no halt; the LFSR; envelope reset). Under the middle rule, only those hardware
statements and closed-box measurements count as sources. The code reading does
not.

## Verdicts, piece by piece

| Piece | Where its behaviour came from | Licence of the source | Verdict |
| --- | --- | --- | --- |
| Register map, register numbers, shape bits, the address byte's chip-select (DA7-DA4 = 0), the bus functions, pull-ups (chip.py) | GI data sheet; Yamaha catalog; Sunsoft_5B_audio (NESdev wiki) | manufacturer documents; wiki public domain | **clean** (the `psg_cs` citation dropped 2026-11-14) |
| Register widths, `REGISTER_WIDTH_MASKS` (variants.py) | GI data sheet "Register array"; MAME ay8910.cpp comment "Tested and confirmed on hardware" | manufacturer; BSD-3-Clause (a hardware statement in prose) | **clean** (the `reg6` citation replaced 2026-11-14 by MAME's statement and rederived.md, item 3) |
| Divide by eight; tone, noise and envelope rates (fT = f/16TP, and so on); period 0 acts as 1; a period shortened under the count ends the half-cycle at the next strobe; nothing restarts a tone or the noise | GI data sheet formulas; the wiki's "Period 0", "Phase counting" and "No halt" verifications (rainwarrior, real cartridge) | manufacturer; wiki public domain | **clean** |
| **Strobe and count as two phases of the eight (`STROBE_PHASE` 2, `COUNT_PHASE` 3 after /RESET); the held flip-flop that keeps a counter clear until the count; a period written in the clock after the strobe compared at once** | first read in the GPL model's source (wave 1). **Re-derived 2026-11-14** from closed-box probes of `ay_ref` (rederived.md, item 1: edges on phase 2 of 8; period 0 = 1 and no expiry at the first strobe after /RESET or an expiry; a period written in the clock after a strobe compared at once with the count that strobe saw; the counter counted in that same clock), the data sheet's divide-by-16 and the wiki's period-0 and phase-counting verifications | closed-box measurement; manufacturer; wiki | **clean (re-derived)**: code rewritten (`tick`, `_compare`, `_count`, `_strobe_open`, the open-strobe check in `_write_register`) from rederived.md; every probe and every stream equal at every clock |
| Noise: 17-bit register, taps 16 and 13, a 1 fed while empty, heard inverted (chip.py docstring, `_shift_noise`, `_mix_levels`) | the wiki's "LFSR verification" (hardware); MAME's prose comment "verified on AY-3-8910 and YM2149 chips" (mirrored pair); the whole 131,071-step sequence checked closed-box | wiki public domain; BSD-3-Clause | **clean**: the line citations gave way to these sources 2026-11-14. The zero-fill and the inversion, as start-up behaviour, are seen on the pins closed-box (`noise_sequence`, `resets`; rederived.md, item 1 b) |
| **Envelope restart in the second half of the eight keeps the counter's lowest bit (`_restart_envelope`, `_counters_counted`)** | first read in the GPL model's source (wave 1). **Re-derived 2026-11-14** closed box (rederived.md, item 2): over EP 0-5 and every clock of two step periods, a restart before the count gives `2·EP` counts to the first step; after it `2·EP - 1` when the counter was odd and `2·EP` when even, 240 of 240; period 0 written with the restart expires at the next strobe after the count, so the counter is not held | closed-box measurement of the die model only; no hardware statement | **clean (re-derived), kept as the default** and tagged MEASURED (closed box) only in claims.md. A non-default variant row was not made: no source gives the alternative (rederived.md, "Default or variant"); the author may decide otherwise |
| Envelope shapes, 16 steps on every second expiry, 32 on every expiry, any shape write restarts (chip.py:367-395) | GI Fig. 1 and envelope formula; Yamaha catalog (4)-(6); the wiki's "Envelope phase reset" and "Envelope-Volume equivalence" verifications | manufacturer; wiki | **clean** |
| **Unused register bits read back the internal bus: 0 after an address byte, else the last byte written (`read`, `read_register`; phase0.md decision 7)** | first read in the GPL model's source (wave 1). **Re-derived 2026-11-14** closed box (rederived.md, item 3): every register 0-13 written with four bytes reads them whole with no address byte between and masked to its width after one; the charge stays 20,000 clocks; a deselecting byte and a deselected write change nothing | closed-box measurement; MAME's hardware statement (BSD-3-Clause) for the address-then-read case | **clean (re-derived)**: the measured behaviour kept (it contains MAME's statement; "always 0" would contradict the model with no hardware measurement against it). Code rewritten |
| **A port's read returns its pins in either direction (`_port_pins`)** | first read in the GPL model's source (wave 1). **Re-derived 2026-11-14** (rederived.md, item 4): GI's data sheet, "when in the 'input' mode, all pins will read normally high"; closed-box reads (inputs read the outside, not the latch; outputs read the latch on the pins); MAME's prose that an output port's read must return the outside's data (*Kid Niki*) | manufacturer; closed-box measurement; BSD-3-Clause prose (game observation) | **clean (re-derived)**: code rewritten; the fought output stays phase0.md decision 8 |
| Mixer (chip.py:399-421) | GI data sheet; Yamaha's `2v + 1` from the catalog | manufacturer | **clean** |
| Parts as data: 8912/8913 pinouts, YM2149 /SEL and all-bits read-back, the 5B (variants.py) | GI data sheet; Yamaha catalog; MAME's prose "YM2149: no anomaly"; the wiki | manufacturer; BSD-3-Clause; wiki | **clean** |
| `DAC_AY_MEASURED` | Matthew Westcott's 2001 measurement, public domain by him, quoted in MAME ay8910.cpp | public domain (via BSD-3-Clause) | **clean** (cited) |
| `DAC_AY_LOGARITHMIC`, `DAC_YM_DATASHEET`, `DAC_5B` | GI's "logarithmic steps"; Yamaha Fig. 1; the wiki's 1.5 dB with codes 0 and 1 silent | manufacturer; wiki | **clean**. A line citation into YM2203-LLE's C source replaced 2026-11-14 by a closed-box run of `ssg_ref` (one 32-step ramp shows 31 levels, the lowest 0) |
| `DAC_YM_MEASURED` | ayumi's `YM_dac_table`, a measurement of a real chip | MIT (Peter Sovietov) | **cite**: the MIT notice now sits beside the table (fixed in this audit) |
| conformance.py, the conformance kit and its 19 examples | own; the traces are this core's output, put to the die model closed-box | own | **clean** |
| scripts/ (streams, make_examples, mutation, referee, ssg_referee, export_board_streams, fetch_references) | own tooling | own | **clean** |
| ay_tb.v (validation/ until 2026-11-22) | own testbench; uses only the model's port names (its interface) | own; drives GPL-3.0 code | **clean**. The built `ay_ref` is a GPL-3.0 combined work, never distributed (charter rule 6) |
| ssg_ref.c (validation/ until 2026-11-22) | own harness; uses YM2203-LLE's header, its `fmopn_t` input and output fields and `FMOPN_Clock` (the interface) | own; links GPL-2.0+ code | **clean**. `ssg_ref` is a GPL-2.0+ combined work, never distributed |
| validation/icarus_port.py | own regular expression; the model is copied only into ignored build output | own | **clean** |
| tests/ | own; no GPL citations | own | **clean** |
| docs/claims.md, docs/phase0.md, README | cited the AY model's Verilog once and YM2203-LLE's C source twice, by line; phase0.md "Licence (decided)" described reading the GPL judges while writing | | **clean (fixed 2026-11-14)**: restated as closed-box measurements and hardware statements; the claim taken from YM2203-LLE's source (the YM2203 keeps only the used bits) dropped as unmeasured; phase0.md's account corrected, the reading recorded there and here |

Counts at the wave-1 audit: **clean 15, cite 2, rewrite 4, unclear 0**. After
the re-derivation of 2026-11-14 (below): **clean 20** (four re-derived, the docs
row fixed), **cite 1** (`DAC_YM_MEASURED`, its MIT notice in place), **rewrite 0**.

## The rewrite, and the alternative

The four **rewrite** items are behaviour, not text. What is needed is to
re-derive each from allowed sources:

- the data sheets
- the hardware statements on the NESdev wiki
- facts read off deathsoft's schematic as a drawing of the die (a hardware
  record)
- closed-box runs of `ay_ref`, made by a session that has not read `ay_model.v`

Then replace every `ay_model.v` and `fmopn.c` citation with what was measured or
read in a document. The harness and the 24 streams already exist, so this is
short work, and the engine will most likely come out the same. The envelope
lowest-bit rule is the exception: it may leave the part's default row (a
model-only behaviour, like pokey-python's U19 and U20), or stay as a measured
property of the die model with its tier stated.

The alternative, the author's decision under charter rule 4, is to relicense the
core GPL-3.0 and credit lvd and deathsoft.

## The re-derivation (wave 2, item 3, 2026-11-14)

Done by a session that did not open `ay_model.v`, `fmopn.c` or anything else of
the two GPL judges, nor the flagged ranges of chip.py at 20b0fe9 (lines 13-26,
166-176, 198, 218-221, 233-242, 256-324, 335-360): the file was copied unread to
the git-ignored `trash/`, then printed with those ranges blanked by a script, and
the session worked from that view. The mutants of scripts/mutation.py that quoted
the flagged code were rewritten without being displayed (selected by a script
that compared their text with the unflagged lines).

- **Evidence**: [rederived.md](rederived.md), from `scripts/probe_die.py` (short
  streams put to `ay_ref` at its pins), GI's data sheet, the wiki's hardware
  verifications and MAME's prose (BSD-3-Clause).
- **Code**: the module docstring and `read`, `read_register`'s last line, the
  open-strobe check in `_write_register`, `_port_pins`, `tick`, `run`,
  `_strobe_open`, `_compare`, `_count` and `_restart_envelope` written again
  from rederived.md; the rest of chip.py kept, its citations replaced.
- **Result**: the engine's behaviour did not change. Every probe, the 24
  synthetic streams on all five parts, the seven board streams and the 208 Yamaha
  waveform cases are equal ([validation.md](validation.md), "Re-derivation of
  2026-11-14").
- **What remains the model's alone**: the envelope's second-half restart and the
  charge on the internal bus (claims.md, "Open").

## History

Every commit from 55cf7b2 (the first) carries the engine with its `ay_model.v`
line citations. No code from elsewhere was added and later removed. The
d025c96 change to the DAC ladders re-sourced two formulas from the data sheets.
The remote (github.com/alewman/ay8910-python) is public. When this section was first
written it was private and that history had not been distributed. The old commits
show an engine written with the GPL model open (nothing in it is transcribed), so it
was left open whether to publish them. (Settled: the author reset the history to a
single commit of the re-derived tree, `e244a09`, and made the repository public; the
2026-11-22 filter below rewrote that commit as `e9420aa`. The old history is the local
branch `old-history`, never pushed; see the 2026-11-25 pass.)

On 2026-11-22 (the family's history clean-up, wave G) `validation/ay_tb.v` and
`validation/ssg_ref.c` left this repository and were removed from every commit with
`git filter-repo`; every other change kept its commit. Each is built together with a GPL
model (lvd's `ay_model.v`, GPL-3.0-or-later; YM2203-LLE, GPL-2.0-or-later), so by the
family's rule of 2026-11-19 they are GPL tools. They are kept with the family's other GPL
tools (emu-tools-gpl, `tools/ay8910-python`), and `validation/build_referees.sh` finds
them at their fixed paths there, `$EMU_TOOLS_GPL/tools/ay8910-python/ay_tb.v` and
`ssg_ref.c` (one variable per tool repository, emu-tools `docs/contract.md` section 5, since
2026-11-24; the old `AY8910_GPL_TOOLS` is retired). Commit hashes cited from before that date refer to the
old history, which is kept privately.

## Closed-box sources removed (2026-11-24)

The author's rule of 2026-11-24: an MIT repository does not download or keep the source of
anything the family's `sources.md` marks closed box only. The two judges' tools in
emu-tools-gpl now fetch and build them: `ay-die-model` 0.1.0 (lvd2's model,
https://github.com/lvd2/ay-3-8910_reverse_engineered @ `cf8d14db0aec5ae86ed4f4e6e67bf14c40a42d77`,
with the trireg-keeper change as its patch) and `ym2203-lle` 0.1.0
(https://github.com/nukeykt/YM2203-LLE @ `817387fd89affd0db5331034d6ae04d919e25a5e`). So both
pins left `scripts/fetch_references.py`; `validation/build_referees.sh` calls the tools'
`build.sh` and compiles nothing; `scripts/referee.py` and `scripts/ssg_referee.py` run
`$EMU_TOOLS_GPL/tools/ay-die-model/build/ay_ref` and `.../ym2203-lle/build/ssg_ref`;
`validation/icarus_port.py`'s step is retired (kept as the record). The fetched trees and the
old build outputs moved aside unopened, outside the repository.

Gated before and after: `ssg_ref` is byte-identical (sha1 `7145b594`) and
`scripts/ssg_referee.py` prints identical verdicts (208 cases per die, 0 differ); seven of
`scripts/referee.py`'s streams (silence through envelope_shapes) give identical results on
both `ay_ref` builds (the full run takes hours under vvp and was not repeated); the tests
and `fetch_references.py --verify` pass. Values stay OBSERVED (cf8d14d via ay-die-model 0.1.0;
817387f via ym2203-lle 0.1.0).

## Missing headers (family-wide, owed)

No source file carries an SPDX header (charter rule 2). Not fixed here. (Settled
2026-11-19, 809986f: every code, test, script and CI file reads
`SPDX-License-Identifier: MIT`; see the 2026-11-25 pass below.)

## Citation fix made in this audit

- `src/ay8910_python/variants.py`: ayumi's MIT copyright and permission notice
  added beside `DAC_YM_MEASURED`. Ruff clean; the 207 fast tests pass.

## Sources

| Source | Licence or terms | Family use |
| --- | --- | --- |
| lvd2/ay-3-8910_reverse_engineered `rtl/ay_model.v` (lvd's Verilog of the die) | GPL-3.0 | **closed box only**. Off limits as text, and the single most useful AY reference: gate for gate from the die |
| deathsoft's AY-3-8910 schematic (`sch/`, from drsvanhay.de die photographs), (c) 2019 deathsoft, inside the same GPL-3.0 repository | GPL-3.0 (as a drawing) | **facts only**: a record of the die; read facts off the drawing, copy nothing of it |
| nukeykt/YM2203-LLE (`fmopn.c`), the YM2203 from its die | GPL-2.0-or-later | **closed box only** |
| MAME `ay8910.cpp`/`.h` (Couriersud and others) | BSD-3-Clause | **code OK (with notice)**. Its hardware statements in prose are usable facts |
| dnotq/ym2149_audio (Matthew Hagerty, VHDL) | BSD-3-Clause | **code OK (with notice)**; read, not used |
| true-grue/ayumi (Peter Sovietov) | MIT | **code OK (with notice)**: the YM2149 DAC table, notice kept |
| Matthew Westcott's AY voltages (comp.sys.sinclair, 2001) | public domain | **code OK** (facts, cited) |
| General Instrument AY-3-8910/8912/8913 data sheet | manufacturer document | **facts only** |
| Yamaha YM2149 catalog LSI-2121492 | manufacturer document | **facts only** |
| NESdev wiki: Sunsoft 5B audio, Sunsoft FME-7, NSFe | public domain (wiki disclaimer) | **facts only** (rainwarrior's hardware results) |
| NESdev forum threads 17741 and 17745 (rainwarrior) | forum posts | **facts only**. The forum bans AI-written posts; reading is unaffected. Never post there as the model |
| bbbradsmith/nes-audio-tests (rainwarrior's 5B test ROMs) | its readme: "may be freely redistributed and modified for any purpose"; credit appreciated (sources.md, checked by famicom-python) | **run only** (closed box), never committed |
| *Gimmick!* (Sunsoft) | commercial ROM | **run only**, from the player's set via the environment, never committed |
| Icarus Verilog, oss-cad-suite | GPL / ISC (tools) | **tool**; running it does not touch our licence |

## Re-audit of 2026-11-25 (the pass families.md names as owed)

**Method.** The audit of 2026-11-14 above, repeated on the repository as it now stands
(`main` at 342ac6a plus this pass) by the method of emulator-lineage
`docs/provenance-audit-2026-11.md`: every outside source the code and docs cite or fetch,
checked against emulator-lineage `docs/sources.md`; the git history of `main` and of every
local branch (messages, added and deleted paths, GPL licence text, file-and-line citations of
GPL code); the LICENSE file, SPDX headers and notices. No GPL source was opened, and nothing
in `reference/` or `trash/` was read beyond file names and the `license:` lines of MAME's two
files. Judged from this repository's own code, docs and history.

**Sources cited or fetched, against sources.md.**

| Source | How this repository uses it | sources.md | Verdict |
| --- | --- | --- | --- |
| lvd2/ay-3-8910_reverse_engineered (lvd's Verilog of deathsoft's schematic) | the AY judge, run as a closed box through emu-tools-gpl `ay-die-model`; not fetched here since 2026-11-24 | GPL-3.0+, closed box only (row present) | **clean**: matches |
| deathsoft's schematic (inside the same repository) | read as a drawing of the die in the 2026-11-14 re-derivation's allowed list; the re-derivation used probes and documents | not listed separately | **clean**; row added to sources.md (facts only, as a drawing) |
| nukeykt/YM2203-LLE | the SSG judge, closed box through emu-tools-gpl `ym2203-lle` | GPL-2.0+, closed box only (row present) | **clean**: matches |
| MAME `sound/ay8910.cpp`, `.h` at `518bb5e` | fetched to the git-ignored `reference/src/mame/`; hardware statements in its prose cited as facts; Westcott's voltages quoted from it | the MAME row says per-file check; these two files' `license:` lines read `BSD-3-Clause` (checked 2026-11-25) | **cite**: credited in NOTICE.md (new); row added to sources.md |
| ayumi (Peter Sovietov) at `07c08b4` | `DAC_YM_MEASURED` is its table | not listed | **cite**: MIT notice beside the table and in NOTICE.md; a second header line in `variants.py` names it; row added to sources.md |
| dnotq/ym2149_audio (Matthew Hagerty) at `ce6654e` | fetched as a detector; read, nothing taken | not listed | **clean**; row added to sources.md (BSD-3-Clause, code OK with notice) |
| Matthew Westcott's voltages (2001) | `DAC_AY_MEASURED` | not listed | **clean** (public domain, credited in NOTICE.md); row added |
| GI data sheet, Yamaha YM2149 catalog | facts | not listed | **clean**; row added (manufacturer documents, facts only) |
| NESdev wiki pages, forum threads 17741 and 17745 | facts (rainwarrior's hardware verifications) | NESdev wiki: CC BY-SA, facts only | **clean**. The tables above call the wiki "public domain"; sources.md records CC BY-SA. Facts only either way, and nothing of its text is copied |
| nes-audio-tests (rainwarrior) at `99ef107` | the 5B programs behind the board streams; fetched, never committed | row present (free to redistribute; credit appreciated) | **clean**; credited in NOTICE.md |
| *Gimmick!* | streams recorded from it in famicom-python, local only (`validation/streams/`, git-ignored) | commercial ROMs: never shipped | **clean** |
| Icarus Verilog | runs the AY judge (inside the GPL tool now) | a tool | **clean** |

**History.** `main` is five commits (e9420aa, the single-commit reset of 2026-11-14 as
rewritten by the 2026-11-22 filter, then 809986f, a3bb485, e12c44a, 342ac6a). No commit adds
or deletes a third-party file, a GPL licence text, or anything under `reference/`; the two
GPL harness files are in no commit (filtered 2026-11-22). The only file-and-line citations of
GPL code in the history are the two table cells of this document that recorded the removed
citations (`docs/provenance.md` since e9420aa); this pass restates them without the line
numbers. The account of reading the AY model while first writing the engine stays, in
phase0.md and above, as the record. Not on GitHub: the local branch `old-history` (10
commits, 2026-11-11 to 2026-11-14, no common ancestor with `main`) is the pre-reset history
the reset commit calls "kept privately": the engine as first written with the AY model's
source open and its line citations. It must never be pushed (see findings).

**Licence files and headers.** LICENSE (MIT) present. Every code, test, script and CI file
carries `SPDX-License-Identifier: MIT` within its first five lines (0 missing, checked
2026-11-25). `variants.py` holds ayumi's table (MIT, the same licence), so its SPDX line stays
`MIT` and its second line now names the source and where the notice is kept (methodology,
"Licence files and headers"). NOTICE.md added (ayumi's notice; the credits).

**Verdicts at this pass:** clean 20, cite 1 (`DAC_YM_MEASURED`, notice in place and now in
NOTICE.md), rewrite 0, unclear 0, as on 2026-11-14; the two judges' harnesses left the
repository (GPL tools) and the closed-box pins left `fetch_references.py`, both clean.

**Findings for the author (no code changed):**

1. `old-history` (local branch) holds the engine written with the GPL model's source open.
   A `git push --all` or `--mirror` from this checkout would publish it. Proposed: bundle it
   into the private backup beside the other pre-rewrite bundles (wave F's shape) and delete the
   branch, or keep it and never push with `--all`.
2. `trash/` (git-ignored, inside the checkout) holds `chip.py.20b0fe9` and
   `chip.py.moved-aside`, the flagged pre-re-derivation module the 2026-11-14 session copied
   aside unread. Proposed: move them to the same backup, out of the working tree.
3. `reference/src/` (git-ignored) still holds the permissive checkouts (MAME's two files,
   ayumi, ym2149_audio, nes-audio-tests); no closed-box tree is in it (checked by name).
   Nothing to do.

## Note of 2026-12-22 (the documentation pass)

Documents only; no source, test or script changed, and no outside source was opened. Nothing
above was shortened. What changed on this page: the SPDX line at its head, a machine path
replaced by "the private backup", and the author's given name replaced by "the author" in
five places (the repository's author is `alewman`). The verdicts, credits and the account of
the reading and the re-derivation are as they were.

What was observed on 2026-12-22, for whoever reads the findings of the 2026-11-25 pass:

- The checkout this pass worked from has no local branch `old-history` (`git for-each-ref`
  lists `main` and the remote's `main` only). Where it went was not recorded in this
  repository; finding 1 is closed here only in that sense.
- `trash/` (git-ignored) holds `chip.py.moved-aside` and no `chip.py.20b0fe9`. It was not
  opened. Finding 2 stands for the file that is left.
- The README's licence paragraph was reworded on this date without removing a credit: it now
  also names Matthew Westcott, rainwarrior and the two data sheets, which NOTICE.md already
  credited, and says outright that it was the two judges' sources that were read when the core
  was first built ([phase0.md](phase0.md), "Licence", is the account).
- emu-tools-gpl, which builds the two judges, is not public on this date
  (`gh repo view alewman/emu-tools-gpl --json visibility`), so a reader outside the family
  cannot rerun the die comparisons. The README says so.

## The AY-3-8914 (2026-12-30)

Written from General Instrument's *Microelectronics* catalogue of 1978, pages 7-100 to 7-105 (a
manufacturer's sheet, read for facts), and checked against MAME's ay8910.cpp (BSD-3-Clause) as
intellivision-python's docs/psg.md records it: the register map and the read masks, facts only, no code.
No GPL source was opened.
