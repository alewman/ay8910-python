# SPDX-License-Identifier: MIT
"""The AY-3-8914: what GI's 1978 sheet gives it that the AY-3-8910 does not have.

The tables here are typed from GI's Microelectronics catalogue of 1978, page 7-101 ("16
register memory map", in octal, and the note under it), not taken from the variant. The
rest of the part is held against the AY-3-8910, which the die model has judged."""

from __future__ import annotations

import random

import pytest

from ay8910_python import AY8910, AY8914, PSG

#: Address (octal, as GI has it) -> what is there, as the AY-3-8910's register number.
GI_1978 = {
    0o0: 0, 0o1: 2, 0o2: 4,  # channel A, B, C period, fine tune
    0o3: 11,  # envelope period, fine tune
    0o4: 1, 0o5: 3, 0o6: 5,  # channel A, B, C period, coarse tune
    0o7: 12,  # envelope period, coarse tune
    0o10: 7,  # enable
    0o11: 6,  # noise generator clock
    0o12: 13,  # envelope control
    0o13: 8, 0o14: 9, 0o15: 10,  # channel A, B, C
    0o16: 14, 0o17: 15,  # ports A, B
}  # fmt: skip
#: GI's "BITS" column, in the same order.
WIDTHS = (8, 8, 8, 8, 4, 4, 4, 8, 8, 5, 4, 6, 6, 6)


def test_each_address_is_the_register_gi_names() -> None:
    for address, register in GI_1978.items():
        chip = PSG(AY8914)
        chip.write_register(address, 0xFF)
        assert [n for n, kept in enumerate(chip.registers) if kept] == [register]


def test_a_register_reads_back_the_bits_gi_gives_it() -> None:
    chip = PSG(AY8914)
    for address, bits in enumerate(WIDTHS):
        chip.write_register(address, 0xFF)
        chip.select(address)
        assert chip.read() == (1 << bits) - 1


@pytest.mark.parametrize("channel", range(3))
def test_the_two_envelope_bits(channel: int) -> None:  # C1 C0: 11 E, 10 E/2, 01 E/4, 00 fixed
    rows = {0b11: lambda e: e, 0b10: lambda e: e >> 1, 0b01: lambda e: e >> 2, 0b00: lambda e: 13}
    for select, expected in rows.items():
        chip = PSG(AY8914)
        chip.write_register(0o10, 0x3F)
        chip.write_register(0o3, 1)
        chip.write_register(0o13 + channel, select << 4 | 13)
        chip.write_register(0o12, 0x0C)  # rising ramps
        seen = []
        chip.run(8)  # to the middle of a step
        for _ in range(32):
            seen.append(chip.levels()[channel])
            assert sum(chip.levels()) == seen[-1]
            chip.run(16)
        assert seen == [expected(step % 16) for step in range(32)]


@pytest.mark.parametrize("seed", range(4))
def test_without_the_halved_envelopes_it_is_the_ay_3_8910(seed: int) -> None:
    rng = random.Random(seed)
    new, old = PSG(AY8914), PSG(AY8910)
    for _ in range(400):
        address = rng.randrange(14)
        value = rng.randrange(256)
        if address in (0o4, 0o5, 0o6, 0o7):
            value &= 0xF1
        if 0o13 <= address <= 0o15:
            value = value & 0xCF | rng.choice((0x00, 0x30))
        register = GI_1978[address]
        new.write_register(address, value)
        old.write_register(register, value & 0x1F if 8 <= register <= 10 else value)
        clocks = rng.randrange(120)
        new.run(clocks)
        old.run(clocks)
    assert new.take_outputs() == old.take_outputs()


def test_the_ports_are_a_then_b_and_their_directions_bits_6_and_7() -> None:
    chip = PSG(AY8914)
    chip.port_a_in, chip.port_b_in = (lambda: 0x5A), (lambda: 0xC3)
    assert (chip.read_register(0o16), chip.read_register(0o17)) == (0x5A, 0xC3)
    driven = []
    chip.port_a_out = driven.append
    chip.write_register(0o16, 0x12)
    assert driven == []
    chip.write_register(0o10, 0x40)  # "Bit 6: IOA, 0 for input, 1 for output"
    assert driven == [0x12]
