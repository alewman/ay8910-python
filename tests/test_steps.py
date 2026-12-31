# SPDX-License-Identifier: MIT
"""One bus access or one input clock from a random state, the whole state after it compared
with the rules written a second time; and long random runs of the two together.

``Paper`` below is that second statement: the tables and rules of docs/claims.md,
docs/contract.md and docs/rederived.md, in the form of the documents (the register map, the
shape diagrams, the count of expiries) and not of chip.py's. docs/test-sources.md says for each
rule which source it rests on and how strongly it is known. Nothing here was read off the core.
"""

from __future__ import annotations

import random
from itertools import product

import pytest

from ay8910_python import PSG, VARIANTS
from ay8910_python.conformance import KINDS, Event, Manifest, trace_manifest

#: What the documents say of each part: the DAC codes, the input clocks per internal clock,
#: the ports that reach pins, the bits its registers keep (None: every bit).
PARTS = {
    "AY-3-8910": (16, 1, "AB", {}),
    "AY-3-8912": (16, 1, "A", {}),
    "AY-3-8913": (16, 1, "", {}),
    "AY-3-8914": (16, 1, "AB", {"volume A": 6, "volume B": 6, "volume C": 6}),
    "YM2149": (32, 1, "AB", None),
    "Sunsoft 5B": (32, 2, "", None),
}
#: The register map in the AY-3-8910's order, with the bits of each (GI's data sheet).
WIDTHS = {
    "fine A": 8, "coarse A": 4, "fine B": 8, "coarse B": 4, "fine C": 8, "coarse C": 4,
    "noise": 5, "mixer": 8, "volume A": 5, "volume B": 5, "volume C": 5,
    "fine E": 8, "coarse E": 8, "shape": 4, "port A": 8, "port B": 8,
}  # fmt: skip
NAMES = list(WIDTHS)
#: The AY-3-8914's order (GI's 1978 catalogue, page 7-101).
ORDER_8914 = ["fine A", "fine B", "fine C", "fine E", "coarse A", "coarse B", "coarse C",
              "coarse E", "mixer", "noise", "shape", "volume A", "volume B", "volume C",
              "port A", "port B"]  # fmt: skip


def two_ramps(shape: int, steps: int) -> tuple[list[int], list[int]]:
    """GI's and Yamaha's shape diagrams as levels: what is heard once, then what repeats."""
    down, up = list(range(steps))[::-1], list(range(steps))
    low, high = [0], [steps - 1]
    if shape < 8:  # \___ and /___
        return (up if shape >= 4 else down), low
    return {
        8: ([], down), 9: (down, low), 10: ([], down + up), 11: (down, high),
        12: ([], up), 13: (up, high), 14: ([], up + down), 15: (up, low),
    }[shape]  # fmt: skip


def envelope_after(shape: int, steps: int, taken: int) -> int:
    """The level after ``taken`` steps of a shape."""
    once, then = two_ramps(shape, steps)
    return once[taken] if taken < len(once) else then[(taken - len(once)) % len(then)]


class Paper:
    """The chip by the documents. The envelope is the number of steps taken since the shape
    was written; a level is looked up in the diagram, never carried."""

    def __init__(self, part: str) -> None:
        self.part = part
        self.codes, self.divide, self.bonded, wide = PARTS[part]
        self.width = dict.fromkeys(WIDTHS, 8) if wide is None else {**WIDTHS, **wide}
        self.order = ORDER_8914 if part == "AY-3-8914" else NAMES
        self.r = dict.fromkeys(NAMES, 0)
        self.latch, self.chosen, self.bus = 0, False, 0
        self.clock = self.waited = self.turn = 0
        #: Each counter: [count, waiting for the next count, expiries since /RESET].
        self.counter = {name: [0, True, 0] for name in "ABCNE"}
        self.noise = 0
        self.steps = 0  # of the envelope, since the shape was written

    # -- the bus --

    def select(self, byte: int) -> None:
        self.chosen = byte < 16
        if self.chosen:
            self.latch = byte
        self.bus = 0

    def write(self, byte: int) -> None:
        if not self.chosen:
            return
        self.bus = byte
        name = self.order[self.latch]
        self.r[name] = byte % (1 << self.width[name])
        if name == "shape":
            counter = self.counter["E"]
            if self.turn in (0, 1, 2, 3):  # this turn's count is still to come
                counter[0], counter[1] = 0, True
            else:
                counter[0], counter[1] = counter[0] % 2, False
            counter[2] = self.steps = 0
        elif self.turn == 3 and name.split()[0] in ("fine", "coarse", "noise"):
            self.strobe()  # the strobe of the clock before is still open

    def read(self) -> int:
        if not self.chosen:
            return 255
        return self.look(self.latch)

    def look(self, address: int) -> int:
        name = self.order[address]
        if name.startswith("port"):
            return self.pins(name[-1])
        size = 1 << self.width[name]
        return self.r[name] + self.bus // size * size

    # -- the ports --

    outside = (0xFF, 0xFF)

    def drives(self, port: str) -> int:
        output = self.r["mixer"] // (64 if port == "A" else 128) % 2
        return self.r[f"port {port}"] if output else 255

    def pins(self, port: str) -> int:
        levels = self.outside["AB".index(port)] if port in self.bonded else 255
        return sum(bit for bit in (1, 2, 4, 8, 16, 32, 64, 128)
                   if levels & bit and self.drives(port) & bit)  # fmt: skip

    # -- time --

    def period(self, name: str) -> int:
        if name == "N":
            return self.r["noise"] % 32
        size = 256 if name == "E" else 16
        return self.r[f"coarse {name}"] % size * 256 + self.r[f"fine {name}"]

    def strobe(self) -> None:
        for name, counter in self.counter.items():
            count, waiting, _ = counter
            if waiting or count < self.period(name):
                continue
            counter[0], counter[1] = 0, True
            counter[2] += 1
            second = counter[2] % 2 == 0
            if name == "N" and second:
                bits = f"{self.noise:017b}"  # bit 16 first; bits 16 and 13 are fed back
                new = "1" if bits == "0" * 17 else str(int(bits[0] != bits[3]))
                self.noise = int(bits[1:] + new, 2)
            if name == "E" and (second or self.codes == 32):
                self.steps += 1

    def tick(self) -> None:
        self.clock += 1
        self.waited += 1
        if self.waited < self.divide:
            return
        self.waited = 0
        if self.turn == 2:
            self.strobe()
        if self.turn == 3:
            for counter in self.counter.values():
                counter[0], counter[1] = counter[0] + 1, False
        self.turn = (self.turn + 1) % 8

    # -- the outputs --

    def envelope(self) -> int:
        return envelope_after(self.r["shape"] % 16, self.codes, self.steps)

    def tone(self, name: str) -> int:
        return 1 - self.counter[name][2] % 2  # high out of /RESET, turned by each expiry

    def levels(self) -> tuple[int, ...]:
        out = []
        for channel, name in enumerate("ABC"):
            tone_off = self.r["mixer"] // 2**channel % 2
            noise_off = self.r["mixer"] // 2 ** (channel + 3) % 2
            heard = (self.tone(name) or tone_off) and (self.noise < 0x10000 or noise_off)
            volume = self.r[f"volume {name}"]
            fixed = volume % 16 * (self.codes // 16) + self.codes // 32
            if self.part == "AY-3-8914":
                share = (None, 4, 2, 1)[volume // 16]
            else:
                share = 1 if volume // 16 % 2 else None
            code = fixed if share is None else self.envelope() // share
            out.append(code if heard else 0)
        return tuple(out)


def state(chip: PSG) -> dict[str, object]:
    """Everything the chip holds that a later clock or access can see."""
    held = vars(chip).copy()
    for name in ("variant", "record", "outputs", "_envelope_top", "_envelope_select",
                 "port_a_in", "port_b_in", "port_a_out", "port_b_out"):  # fmt: skip
        del held[name]
    held.pop("envelope_step"), held.pop("envelope_rising"), held.pop("envelope_holding")
    return {name: list(v) if isinstance(v, list) else v for name, v in held.items()}


def written(paper: Paper) -> dict[str, object]:
    """The same from the second statement."""
    counters = [paper.counter[name] for name in "ABCNE"]
    return {
        "registers": list(paper.r.values()),
        "address": paper.latch, "selected": paper.chosen, "bus": paper.bus,
        "clock_divider": paper.divide, "_divider_count": paper.waited, "phase": paper.turn,
        "tone_period": [paper.period(name) for name in "ABC"],
        "tone_count": [c[0] for c in counters[:3]], "tone_held": [c[1] for c in counters[:3]],
        "tone_output": [paper.tone(name) for name in "ABC"],
        "noise_period": paper.period("N"), "noise_count": counters[3][0],
        "noise_held": counters[3][1], "noise_half": counters[3][2] % 2,
        "noise_register": paper.noise,
        "envelope_period": paper.period("E"), "envelope_count": counters[4][0],
        "envelope_held": counters[4][1],
        "envelope_half": counters[4][2] % 2 if paper.codes == 16 else 0,
        "envelope_level": paper.envelope(),
        "clock": paper.clock, "_levels": paper.levels(),
        "_driven": [paper.drives("A"), paper.drives("B")],
    }  # fmt: skip


def pair(part: str) -> tuple[PSG, Paper]:
    """The core and the second statement, on one pair of outside pins."""
    chip, paper = PSG(VARIANTS[part], record=False), Paper(part)
    chip.port_a_in, chip.port_b_in = (lambda: paper.outside[0]), (lambda: paper.outside[1])
    return chip, paper


def scatter(chip: PSG, paper: Paper, rng: random.Random) -> None:
    """Puts both into one random state that the chip can be in: the periods and the level
    follow from the registers and the steps, a counter that waits stands at 0."""
    for name in NAMES:
        kept = rng.getrandbits(8) if rng.random() < 0.7 else rng.randrange(4)
        paper.r[name] = kept % (1 << paper.width[name])
    paper.latch, paper.chosen, paper.bus = rng.randrange(16), rng.random() < 0.8, rng.randrange(256)
    if paper.part == "YM2149":
        paper.divide = rng.choice((1, 2))
    paper.clock, paper.turn = rng.randrange(1 << 30), rng.randrange(8)
    paper.waited = rng.randrange(paper.divide)
    for name, counter in paper.counter.items():
        near = paper.period(name) + rng.choice((-2, -1, 0, 1, 2))
        count = rng.choice((near, rng.getrandbits(16), rng.randrange(8)))
        waiting = rng.random() < 0.2
        counter[:] = [0 if waiting else max(count, 0), waiting, rng.randrange(4)]
    paper.noise = rng.choice((0, 0x10000, 0x2000, 0x12000, rng.getrandbits(17)))
    paper.steps = rng.choice((0, paper.codes - 1, 2 * paper.codes - 1, rng.randrange(200)))
    if paper.codes == 32:
        paper.counter["E"][2] = paper.steps
    want = written(paper)
    for name, value in want.items():
        setattr(chip, name, value)
    # Where the envelope stands, in the core's own terms: the ramp, its place, the hold.
    shape, ramp = paper.r["shape"] % 16, paper.steps // paper.codes
    chip.envelope_holding = ramp > 0 and shape not in (8, 10, 12, 14)
    chip.envelope_step = 0 if chip.envelope_holding else paper.steps % paper.codes
    turned = shape in (10, 14) and ramp % 2 == 1
    chip.envelope_rising = (shape % 8 >= 4) != turned


parts = pytest.mark.parametrize("part", PARTS)


@parts
def test_a_write_of_every_register_from_any_state(part: str) -> None:
    rng = random.Random(f"write {part}")
    chip, paper = pair(part)
    told: list[tuple[str, int]] = []
    chip.port_a_out = lambda value: told.append(("A", value))
    chip.port_b_out = lambda value: told.append(("B", value))
    for address, turn, _ in product(range(16), range(8), range(12)):
        scatter(chip, paper, rng)
        paper.turn = chip.phase = turn
        chip.selected = paper.chosen = True
        chip.address = paper.latch = address
        before = {port: paper.drives(port) for port in paper.bonded}
        value = rng.choice((0, 0xFF, rng.randrange(256), rng.randrange(256)))
        told.clear()
        chip.write(value)
        paper.write(value)
        where = f"{part}: {value:#04x} to {address} in phase {turn}"
        assert state(chip) == written(paper), where
        # The board is told of a change on a port that has pins, and of nothing else.
        after = {port: paper.drives(port) for port in paper.bonded}
        assert told == [(p, v) for p, v in after.items() if v != before[p]], where


@parts
def test_one_clock_from_any_state(part: str) -> None:
    rng = random.Random(f"clock {part}")
    chip, paper = pair(part)
    for turn, _ in product(range(8), range(250)):
        scatter(chip, paper, rng)
        paper.turn = chip.phase = turn
        if rng.random() < 0.5:  # the clock on which a halved chip moves
            paper.waited = chip._divider_count = paper.divide - 1
        chip.tick()
        paper.tick()
        assert state(chip) == written(paper), f"{part}: phase {turn}"


@parts
def test_the_address_byte_and_the_reads_from_any_state(part: str) -> None:
    rng = random.Random(f"bus {part}")
    chip, paper = pair(part)
    for byte in range(256):
        scatter(chip, paper, rng)
        paper.outside = (rng.randrange(256), rng.randrange(256))
        for address in range(16):  # with whatever the bus last carried
            assert chip.read_register(address) == paper.look(address), f"{part}: R{address}"
        assert chip.read() == paper.read()
        assert state(chip) == written(paper), "a read changes nothing"
        chip.select(byte)
        paper.select(byte)
        assert state(chip) == written(paper), f"{part}: address byte {byte:#04x}"
        assert chip.read() == paper.read()
        value = rng.randrange(256)  # and a data byte, which a deselected chip ignores
        chip.write(value)
        paper.write(value)
        assert (state(chip), chip.read()) == (written(paper), paper.read())


@parts
def test_reset_from_any_state(part: str) -> None:
    rng = random.Random(f"reset {part}")
    chip, _ = pair(part)
    told: list[tuple[str, int]] = []
    chip.port_a_out = lambda value: told.append(("A", value))
    chip.port_b_out = lambda value: told.append(("B", value))
    for _ in range(40):
        before = Paper(part)
        scatter(chip, before, rng)
        told.clear()
        chip.reset()
        found, want = state(chip), written(Paper(part))
        # /SEL is a pin, which /RESET does not move; reset() puts the divider back (a choice).
        del found["clock_divider"], want["clock_divider"]
        assert found == want
        # Both ports are inputs again, and the board is told of one that was not at $FF.
        assert told == [(p, 0xFF) for p in before.bonded if before.drives(p) != 0xFF]


@parts
def test_a_long_run_of_random_accesses(part: str) -> None:
    """From /RESET, so every state is one the chip came to by itself."""
    rng = random.Random(f"run {part}")
    chip, paper = pair(part)
    chip.record = True
    for _ in range(1500):
        address = rng.randrange(16)
        name = paper.order[address]
        value = rng.randrange(256)
        if name.startswith("coarse"):  # short periods, so that much happens
            value = value & 0xF0 if rng.random() < 0.9 else rng.randrange(2)
        elif name.startswith(("fine", "noise")):
            value = rng.randrange(6)
        elif name.startswith("volume") and rng.random() < 0.5:
            value |= 0x30
        chip.write_register(address, value)
        paper.select(address)
        paper.write(value)
        assert state(chip) == written(paper)
        clocks = rng.choice((0, 1, 2, 3, 5, 8, 13, 60, 200))
        chip.run(clocks)
        want = []
        for _ in range(clocks):
            paper.tick()
            want.append(paper.levels())
        assert chip.take_outputs() == want
        assert state(chip) == written(paper)


@parts
def test_the_kits_trace_of_every_kind_of_event(part: str) -> None:
    """The trace the kit writes of a random manifest, line for line (docs/conformance.md)."""
    rng = random.Random(f"kit {part}")
    has_sel = VARIANTS[part].has_sel_pin
    kinds = [kind for kind in KINDS if kind != "divider" or has_sel]
    events, now = [], 0
    for _ in range(1500):
        now += rng.choice((0, 0, 1, 2, 7, 40))
        kind = rng.choice(kinds) if rng.random() < 0.9 else "write"
        if kind == "reset" and rng.random() < 0.8:
            kind = "data"
        a = {"divider": rng.choice((1, 2)), "select": rng.randrange(18)}.get(kind)
        if a is None:
            a = rng.randrange(16) if kind in ("write", "read") else rng.randrange(256)
        events.append(Event(now, kind, a, rng.choice((rng.randrange(256), rng.randrange(4)))))
        if kind == "reset" and has_sel:  # the pin set again: what reset() does to it is a choice
            events.append(Event(now, "divider", rng.choice((1, 2))))
    paper = Paper(part)
    outside, ports = [255, 255], [255, 255]
    lines = ["# ay8910-trace 1", f"# kit {part}", "L 0 {} {} {}".format(*paper.levels())]
    lines.append("P 0 255 255")
    last, ran = paper.levels(), 0

    def run_to(clock: int) -> None:
        nonlocal last, ran
        while ran < clock:
            paper.tick()
            ran += 1
            if paper.levels() != last:
                last = paper.levels()
                lines.append("L {} {} {} {}".format(ran, *last))

    for event in events:
        run_to(event.t)
        if event.kind in ("write", "read", "select"):
            paper.select(event.a)
        if event.kind in ("write", "data"):
            paper.write(event.b)
        elif event.kind in ("read", "read_data"):
            lines.append(f"R {ran} {paper.read()}")
        elif event.kind == "reset":
            paper = Paper(part)
        elif event.kind == "divider":
            paper.divide = event.a
        elif event.kind.startswith("pins"):
            outside["ab".index(event.kind[-1])] = event.a
        paper.outside = (outside[0], outside[1])
        drives = [paper.drives(p) if p in paper.bonded else 255 for p in "AB"]
        if drives != ports:
            ports = drives
            lines.append("P {} {} {}".format(ran, *ports))
    run_to(now + 50)
    lines.append(f"# end {ran} clocks {len(events)} events")
    manifest = Manifest("kit", part, tuple(events), now + 50)
    assert list(trace_manifest(manifest)) == lines
